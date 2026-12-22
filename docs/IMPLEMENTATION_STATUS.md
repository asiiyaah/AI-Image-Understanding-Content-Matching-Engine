# Capstone Implementation Status

## Summary

The project has completed its foundation, core matching/review components,
licensed seed corpus, Phase 17 asynchronous image processing, and Phase 18 real
post embeddings plus seed-corpus processing tooling. All 10 evaluation posts
have embeddings, and 27 of 40 seed images have completed processing. The
one-image end-to-end check succeeded for a red fox; pre-existing queued work
also processed other images. The batch is currently stopped, with 13 images
remaining.

The image batch was CPU-bound: observed vision requests took about 2.5–5.5
minutes per image. Processing 17 additional images took about 55 minutes.
Vision requests use the configurable `VISION_TIMEOUT_SECONDS` setting, which
defaults to 600 seconds. The Celery worker and seed-processing command are not
currently running.

The target scenario remains the fox/wolf mismatch:

- A post about red foxes should match a verified fox image.
- A gray wolf image must be rejected even if its semantic similarity is high.
- If the system cannot verify a suitable candidate, it should return no
  confident match rather than recommend an uncertain image.

## Completed phases

| Phase | Implemented |
|---|---|
| 1. Scope and architecture | Defined the wildlife image matching problem, fox/wolf mismatch requirement, data model, API surface, processing flow, evaluation goal, and non-goals in [`PROJECT_SCOPE.md`](PROJECT_SCOPE.md). |
| 2. Local infrastructure | Added environment configuration and Docker Compose services for PostgreSQL with pgvector and Redis. The Docker PostgreSQL host port is **5433** to avoid the separate Windows PostgreSQL service using 5432. |
| 3. Database setup | Added SQLAlchemy base, engine, and session management. |
| 4. Core data models | Added User, Image, Post, Suggestion, and AIUsage models. |
| 5. API and AI schemas | Added Pydantic request/response schemas, including structured image metadata validation. |
| 6. Authentication | Added password hashing, JWT authentication, and role-based authorization dependencies. |
| 7. Image API | Added authenticated JPEG/PNG/WebP upload with size checks and local storage, plus image metadata/status retrieval. New uploads are recorded with `queued` status. |
| 8. Posts API | Added post creation and retrieval, plus a route for requesting ranked image matches. Post creation now embeds title and content with Ollama and records usage; the deterministic hash embedder remains available for tests/development. |
| 9. Worker infrastructure | Configured Celery with Redis, JSON serialization, late acknowledgements, retry defaults, and a worker ping task. |
| 10. Vision client | Added an Ollama vision client that requests structured image analysis and captures model/token usage metadata. |
| 11. Vision validation | Validates the returned subject, category, attributes, caption, and confidence against the image metadata schema; reports low-confidence output. |
| 12. Embedding clients | Added an Ollama embedding client with response, dimension, and finite-value validation. A deterministic local hash embedder is also present for development/tests. |
| 13. Vector search | Added PostgreSQL/pgvector cosine-distance search, limited to images marked completed and having embeddings. |
| 14. Mismatch guard | Added similarity, confidence, category, and known-species checks with explicit accepted, rejected, or no-confident-match results and explanations. |
| 15. Suggestions and review | Added matching/suggestion persistence and APIs to inspect, approve, or reject suggestions, including reviewer and review-time tracking. |
| 16. Seed corpus | Added a Wikimedia Commons downloader for 40 licensed images (10 each: red foxes, gray wolves, domestic dogs, and bears), with source/license/creator attribution in the manifest. Added 10 labeled posts with expected image filenames and an idempotent database seeder. |
| 17. Asynchronous image processing | Image uploads now enqueue a Celery task after the database commit. The task loads the stored file, reuses the Ollama vision and embedding clients, persists validated metadata and the vector, logs low confidence, records successful/failed AI calls with zero local cost, and retries before marking a terminal failure. Completed records are skipped on redelivery. |
| 18. Real post and seed embeddings | Post creation now uses the Ollama embedding client and records successful/failed usage. Added `scripts/process_seed.py` to embed missing evaluation posts, enqueue unfinished seed images using manifest MIME types, wait for task outcomes, skip completed work, and report failures. |

### Current implementation references

- API routes: [`app/api/v1/`](../app/api/v1/)
- AI and matching services: [`app/services/`](../app/services/)
- Celery setup/tasks: [`app/workers/`](../app/workers/)
- Database models: [`app/models/`](../app/models/)
- Seed command: [`scripts/seed.py`](../scripts/seed.py)
- Seed processing command: [`scripts/process_seed.py`](../scripts/process_seed.py)
- Labeled evaluation inputs: [`seed_data/evaluation.json`](../seed_data/evaluation.json)
- Image attribution manifest: [`seed_data/manifest.json`](../seed_data/manifest.json)
- Tests: [`tests/`](../tests/)

## Current behavior and limitations

These components exist, but should not yet be mistaken for a complete
capstone-ready workflow:

1. A live Gemma 3 4B vision request returned schema-valid metadata with
   confidence 0.95 when run with a 600-second timeout. Vision requests now use
   `VISION_TIMEOUT_SECONDS` (default 600), separately from the embedding
   timeout. The worker constructs the vision service with this configured
   timeout.
2. All 10 evaluation posts now have 768-dimensional embeddings generated with
   the locally installed `nomic-embed-text` model. A failed embedding attempt
   using the previously configured model was recorded in `AIUsage`; it
   happened before any image tasks were queued.
3. At the latest database check on 2026-12-03, 27 of 40 seed images were
   `completed` with embeddings and 13 remained `queued`; no image records were
   marked `failed` or left `processing`. The database recorded 27 successful
   vision calls and 27 successful image-embedding calls. The live end-to-end
   check passed for `red_fox-10.jpg`; pre-existing queued work also completed
   other images. The worker was stopped at the user's request. Redis retained
   12 ready tasks and one unacked delivery; no Celery worker or seed-processing
   process is running.
4. The evaluation runner now exists and reports guarded top-1 accuracy,
   precision among accepted matches, raw vector rank-1 accuracy, rejected
   candidates, no-confident-match results, and per-example failure reasons.
   It requires all 40 completed image vectors and has not yet been run against
   the full labeled set. It uses non-persisting matching so evaluation does not
   create or update review suggestions.
5. The mismatch guard and review endpoints are implemented and covered by
   unit tests. Live matching and review actions against the completed seed
   corpus have not yet been verified.
6. Phase 17 and 18 record successful or failed vision/embedding calls in
   `AIUsage`. Costs are recorded as zero for local Ollama; image attribution is
   included in usage JSON because the current model has no image/post foreign
   keys. Broader reporting and final evidence remain pending.

## Remaining work

### 1. Complete and demonstrate the matching workflow

- Restart PostgreSQL, Redis, Ollama, and a Celery worker when ready to resume.
- The one-image pipeline check succeeded for `red_fox-10.jpg`: valid metadata,
  confidence 0.95, a 768-dimensional embedding, successful vision/embedding
  usage records, and `completed` status. One pre-existing queued wolf task
  also completed before worker shutdown.
- Before restarting a worker, inspect the one unacked Redis delivery to avoid
  duplicate work. Then resume processing the 13 images still queued and verify
  all 40 image records have valid metadata and embeddings.
- Run the flow from image upload through completed processing to post matching.
- Verify the fox post ranks a suitable fox image and that a wolf candidate is
  rejected with the expected mismatch explanation.
- Verify no-confident-match behavior when candidates are low-confidence, have
  incompatible categories, or fall below the configured similarity threshold.
- Exercise suggestion inspection and reviewer approve/reject behavior against
  the processed data.

### 2. Run evaluation and report results

- After all seed images are complete, run `python scripts/evaluate.py` against
  the 10 labeled examples in `seed_data/evaluation.json`.
- Record top-1 accuracy/precision and useful guard-specific outcomes, such as
  mismatched candidates rejected and valid candidates rejected.
- Run evaluation with the real model configuration, document model names and
  threshold settings, and record the results.
- Tune thresholds based on measured outcomes rather than presenting the
  current defaults as validated.

### 3. Finish evidence and operating documentation

- Document reproducible setup, including the Docker PostgreSQL port 5433,
  required Ollama models, API startup, worker startup, migrations, and seed
  commands.
- Add the capstone's requested evidence: test/build output, API workflow
  examples, evaluation results, and known limitations.
- Keep secrets in the ignored local `.env`; never add it to Git. Downloaded
  image binaries are local seed assets and are not intended for commit; retain
  the attribution manifest and evaluation JSON.

## Recommended next phases

1. **Phase 19 — finish live processing and matching validation:** resume the
   remaining image batch, then run the fox/wolf and review workflows.
2. **Phase 20 — evaluation and evidence:** run the labeled evaluation, record
   measured metrics, document results, and finalize reproducible evidence.

## Verification snapshot

- The local Docker database was migrated and seeded with **40 image records**
  and **10 evaluation posts**.
- The project test suite passed: **98 passed**.
- Docker Compose configuration and a host connection to Docker PostgreSQL on
  port **5433** were verified.
- Phase 17/18 dispatch, processing, retry, failure, low-confidence,
  idempotency, post embeddings, seed batching, and usage tracking are covered
  by automated tests using mocked AI clients. PostgreSQL smoke tests with
  stubbed AI clients verified post/image persistence, 768-dimension vectors,
  and attributable AI usage.
- Live checks verified the installed Nomic model returns 768 dimensions and
  Gemma 3 4B returns schema-valid metadata. The latest persisted corpus state
  is 10/10 posts embedded and 27/40 images completed; image processing is
  stopped with 13 images queued.
- Vision timeout configuration now defaults to 600 seconds, is overridable
  with `VISION_TIMEOUT_SECONDS`, and was verified to reach the HTTP client.
  Timeout/configuration and image-processing tests passed: **26 passed**.
- Focused matcher and evaluation tests passed: **6 passed**. The full test
  suite has not been rerun after adding the evaluation runner.

These checks do not establish end-to-end fox/wolf behavior, review actions
against live suggestions, or full-corpus evaluation metrics.
