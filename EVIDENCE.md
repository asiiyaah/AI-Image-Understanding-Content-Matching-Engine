# Evidence and requirement status

Statuses distinguish source/unit evidence from live end-to-end evidence. A unit test alone does not establish live behavior.

## AI processing

| Requirement | Status | Evidence |
|---|---|---|
| Structured vision output and schema validation | PASS | `app/services/vision.py`; `tests/test_vision_service.py`, `tests/test_schemas.py` exercise JSON request, validation, and invalid output handling. Unit/mock evidence. |
| Low-confidence classification flagged | PASS | Vision analysis exposes low-confidence state; worker logs it. `tests/test_vision_service.py`, `tests/test_image_processing.py`. Unit evidence. |
| Background image processing | PASS | `app/api/v1/images.py`, `app/workers/tasks.py`, `app/workers/celery_app.py`; `tests/test_image_ingestion.py`, `tests/test_celery.py`. Dispatch/worker behavior tested; live async operation depends on worker/services. |
| Retries and failure handling | PASS | Celery task retry and terminal failure handling in `app/workers/tasks.py`; `tests/test_image_processing.py`, `tests/test_seed_processing.py`. Unit/mock evidence. |
| Per-call AI usage/cost tracking | PARTIAL | `app/services/ai_usage.py`, `app/models/ai_usage.py`, worker and post routes; `tests/test_image_processing.py`, `tests/test_post_embeddings.py`. Calls are recorded; local Ollama cost is recorded as zero. Monetary cost measurement is not demonstrated. |

## Matching

| Requirement | Status | Evidence |
|---|---|---|
| Image and post embeddings generated/persisted | PASS | `app/workers/tasks.py`, `app/api/v1/posts.py`, `scripts/process_seed.py`; `tests/test_image_processing.py`, `tests/test_post_embeddings.py`, `tests/test_seed_processing.py`. Project run reports all 40 image and 10 post embeddings present. |
| Similarity search ranks candidates | PARTIAL | `app/services/vector_search.py`; `tests/test_vector_search.py`. Live evaluation executes ranking but guarded top-1 exact-label accuracy was 4/10. |
| Equivalent concepts match semantically | PARTIAL | Text construction/client in `app/services/embedding.py`, embedding tests. No distinct live equivalent-concept acceptance probe is recorded. |
| Fox post ranks a fox image first | FAIL (exact-label evaluation) | `scripts/evaluate.py`, `seed_data/evaluation.json`; reported fox cases returned `red_fox-06.jpg` instead of `red_fox-01.jpg` and `red_fox-05.jpg` instead of `red_fox-02.jpg`. No claim that the exact expected image ranks first. |

## Mismatch guard

| Requirement | Status | Evidence |
|---|---|---|
| Wolf candidate for fox post rejected | PARTIAL | Species checks in `app/services/mismatch_guard.py`; `tests/test_mismatch_guard.py` covers species mismatch. Unit probe exists; a separately identified live fox-post/wolf-candidate result is not supplied. |
| Human-readable rejection explanation | PASS | Guard reason generation and `tests/test_mismatch_guard.py`; unit evidence. |
| Low-similarity candidates rejected | PASS | Threshold branch in `app/services/mismatch_guard.py`; `tests/test_mismatch_guard.py`. Unit evidence. |
| Low-confidence candidates handled safely | PASS | Confidence threshold branch and tests in `tests/test_mismatch_guard.py`. Unit evidence. |
| No suitable candidate returns reasoned no-confident-match | PARTIAL | Guard/matcher paths and unit tests cover no-confident-match. The measured live evaluation had 0 no-confident-match results, so the live outcome was not demonstrated. |

## Backend and review

| Requirement | Status | Evidence |
|---|---|---|
| Models, migrations, and indexes | PASS | `app/models/`, `alembic/versions/`; model and migration tests in `tests/test_models.py`. |
| API input validation/errors | PASS | `app/schemas/`, `app/api/v1/`; `tests/test_schemas.py`, `tests/test_posts.py`, `tests/test_image_ingestion.py`. Unit/API test evidence. |
| Review approval, rejection, inspection/reasons | PASS | `app/api/v1/suggestions.py`; `tests/test_suggestion_review.py` covers inspection, actions, conflicts, and missing IDs. |
| Background jobs do not perform AI inline in upload request | PASS | Upload dispatch in `app/api/v1/images.py`, task in `app/workers/tasks.py`; `tests/test_image_ingestion.py` verifies dispatch after commit. |
| Idempotency and failure handling | PASS | Completed-image skipping and failure persistence in workers/seed processing; `tests/test_image_processing.py`, `tests/test_seed_processing.py`, `tests/test_suggestion_review.py`. |
| Secrets not committed/logged | PASS | `.gitignore`, `.env.example`, `app/core/config.py`; `scripts/seed.py` hides DB URL password in connection error. Repository review evidence; local `.env` is not included. |

## Documentation and submission

| Requirement | Status | Evidence |
|---|---|---|
| Setup/run instructions | PASS | README setup, models, migration, seed, worker, API, and evaluation commands. |
| Architecture explanation/diagram | PASS | README architecture diagram and component responsibilities. |
| BUILDLOG accuracy/completeness | PASS | This file records implementation and known limitations without claiming unverified live probes. |
| Evidence file contains proof/status | PASS | This checklist points to implementation, tests, live evaluation, and explicitly unverified probes. |
| At least 10 labeled posts | PASS | `seed_data/evaluation.json`; `tests/test_seed.py`, `tests/test_seed_processing.py`. 10 entries. |
| README reports measured evaluation | PASS | README table reports the supplied result: 4/10, 40% guarded top-1 and accepted precision, 10 accepted, 300 rejected candidates, 0 rejected results, 0 no-confident-match. |
| Required repository structure | PARTIAL | Core `app/`, `tests/`, `scripts/`, `alembic/`, `docs/`, and seed manifests exist. Submission completeness depends on whether local audit/export/reconciliation artifacts are expected in the hand-in; no frontend is in scope. |

## Live evaluation record

Reported evaluation: **10 examples; 4/10 correct guarded top-1; 40% guarded top-1 accuracy; 40% precision among accepted; 10 accepted; 300 rejected candidates; 0 rejected results; 0 no-confident-match results.** One expected image is assigned per post, although some posts have multiple visually relevant candidates. This is a small single-label evaluation, not proof of production-level accuracy. The aggregate run does not demonstrate the fox/wolf rejection probe or a live no-confident-match result unless those cases are separately identified in run output.
