# AI Image Understanding & Content Matching Engine

An AI-powered backend that describes images, matches them to written posts with semantic similarity, and applies a mismatch guard before presenting suggestions for human review.

## Objectives

Content teams may have many images and posts but still need to choose suitable images manually. Similarity alone can rank a related but factually mismatched image. This project demonstrates a backend pipeline that extracts image metadata, embeds image descriptions and post text, ranks images, checks category/species compatibility and confidence, and records review decisions.

## Architecture and responsibilities

```text
Image upload -> FastAPI -> PostgreSQL record -> Celery/Redis worker
                                            |-> Ollama vision -> validated facets
                                            |-> Ollama embeddings -> pgvector
Post create -> Ollama embedding -> PostgreSQL
Post match -> cosine vector search -> mismatch guard -> suggestion -> review API
```

- `app/api/v1/`: image, post, auth, and suggestion/review routes.
- `app/services/vision.py`: structured vision requests and Pydantic validation.
- `app/services/embedding.py`: image/post embedding text and Ollama embedding client.
- `app/services/vector_search.py`: cosine-distance ranking over completed images.
- `app/services/mismatch_guard.py`: category/species, confidence, and similarity decisions with reasons.
- `app/workers/`: Celery task setup and asynchronous image processing/retry handling.
- `app/models/`, `alembic/`: persistence models and migrations.
- `scripts/`: corpus seeding, seed processing, and evaluation.

## Technology stack

Python, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL with pgvector, Redis, Celery, Ollama (vision and embedding models), and pytest.

## Setup and configuration

Create an environment and install dependencies:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

On macOS/Linux, activate with `source .venv/bin/activate` and copy `.env.example` to `.env` with `cp`.

Set `DATABASE_URL`, `REDIS_URL`, and a non-empty `JWT_SECRET_KEY` in `.env`. Defaults/configuration include `OLLAMA_BASE_URL`, `VISION_MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION`, `SIMILARITY_THRESHOLD`, `CONFIDENCE_THRESHOLD`, and `UPLOAD_DIR`. The supplied Compose PostgreSQL service is exposed on host port 5433; align `DATABASE_URL` with that port. Keep `.env` private.

## Database, models, seed corpus, and processing

Start PostgreSQL and Redis, install the required local models, then migrate and seed:

```powershell
docker compose up -d
ollama pull gemma3:4b
ollama pull nomic-embed-text
alembic upgrade head
python scripts/seed.py
```

The seed corpus has 40 licensed Wikimedia images (10 each: red fox, gray wolf, dog, bear), with source/license/creator details in `seed_data/manifest.json`. The labeled set is `seed_data/evaluation.json` (10 posts). `python scripts/seed.py --download-only` downloads without database inserts. `--refresh` searches for a new corpus and should not be used when preserving the current pinned dataset.

Start a Celery worker in a separate terminal, then process seed posts/images:

```powershell
celery -A app.workers.celery_app.celery_app worker --loglevel=info
python scripts/process_seed.py
```

The processing script embeds missing evaluation posts, queues unfinished seed images, skips completed images, waits for outcomes, and reports failures. Image uploads enqueue work after the API stores the image record.

## Run the API

```powershell
uvicorn app.main:app --reload
```

Health endpoint: `GET http://localhost:8000/health`. Interactive API documentation is available at `/docs`.

## Evaluation and tests

With the database populated and all seed images completed with embeddings and all evaluation posts embedded, run:

```powershell
python -m scripts.evaluate
```

Run automated tests with:

```powershell
pytest
```

Tests include mocked unit coverage for schemas, vision/embedding clients, vector search, guard behavior, background processing, review routes, and evaluation calculations. They are not equivalent to live end-to-end proof for every acceptance probe.

## Measured evaluation result

The measured run over the 10 labeled examples reported:

| Measure | Result |
|---|---:|
| Evaluation examples | 10 |
| Correct guarded top-1 matches | 4/10 |
| Guarded top-1 accuracy | 40% |
| Precision among accepted matches | 40% |
| Accepted matches | 10 |
| Rejected candidates | 300 |
| Rejected results | 0 |
| No-confident-match results | 0 |

The evaluation uses one expected image per post. Some posts have multiple visually relevant candidates, so exact-label top-1 scoring can count a relevant alternative as incorrect. These results show limitations in this small evaluation set and do not establish production-level retrieval accuracy. The run does not demonstrate a rejected-result or no-confident-match outcome. Do not interpret the candidate rejection count as 300 rejected posts: it counts candidates across the evaluated searches.

## Scope and limitations

The project is a backend capstone demonstration; a full frontend is outside scope. Matching quality is limited by the 10-example single-label evaluation, metadata errors/uncertainty, embedding ranking, and a guard focused primarily on species/category compatibility rather than complete activity/environment agreement. AI usage calls are recorded; local Ollama calls have zero monetary cost in the current usage records, so this is not monetary cost measurement.
