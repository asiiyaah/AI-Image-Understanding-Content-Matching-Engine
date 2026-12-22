# Build Log

This log summarizes the project work reflected in the repository. It does not assign dates or claim live verification where only tests or code are available.

## AI assistance disclosure

AI tools were used selectively to review implementation approaches, help troubleshoot issues, examine test and evaluation evidence, and refine project documentation. Suggestions were reviewed and validated before use rather than accepted blindly. Project implementation, technical decisions, code integration, and validation were carried out by the project author.

## Initial scope and architecture

- Defined a backend image-to-post matching service focused on image understanding, semantic retrieval, mismatch rejection, and human review.
- Established FastAPI, PostgreSQL/pgvector, SQLAlchemy/Alembic, Redis/Celery, Ollama, Pydantic, and pytest as the implementation stack.
- Added project scope and README architecture flow. A full frontend remained outside scope.

## Data model and API foundation

- Added image, post, suggestion, user, and AI-usage models plus Alembic migrations and indexes.
- Added authenticated image upload/status, post, suggestion inspection, approval/rejection, and health routes with request/response schemas.
- Added upload size/type validation and local file storage.

## Image understanding and asynchronous processing

- Added an Ollama vision client requesting structured JSON metadata: subject, category, activity, environment, interactions, attributes, caption, and confidence.
- Added Pydantic schema validation, normalization, malformed-output handling, and low-confidence flagging.
- Added Celery/Redis processing so uploaded images are analyzed and embedded asynchronously. Tasks persist results, record failures, retry transient processing, and skip completed records on redelivery.
- Added per-call AI usage records. Local Ollama calls are recorded at zero monetary cost; the project does not claim dollar-cost measurement.

## Embeddings and retrieval

- Added image-description and post-text embedding construction, the Ollama embedding client, response/dimension/finite-value validation, and pgvector cosine search over completed embedded images.
- Added post embedding persistence and seed tooling for missing post embeddings and unfinished image jobs.
- Added a deterministic hash embedder for development/tests; it is not evidence of production semantic quality.

## Mismatch guard and review

- Added category/species compatibility, model-confidence, and similarity checks with accepted, rejected, and no-confident-match decisions and human-readable reasons.
- Added suggestion persistence and review endpoints for inspection, approval, and rejection, including reviewer/time and conflict handling.
- Unit tests cover guard cases and review behavior. A separately identified live fox-post/wolf-candidate probe and live no-confident-match result are not established by the aggregate evaluation output.

## Seed corpus and evaluation

- Added a Wikimedia Commons seed manifest/downloader for 40 licensed images, 10 per animal group, and 10 labeled evaluation posts.
- Added `scripts/evaluate.py` to report raw vector rank-1, guarded top-1, precision among accepted matches, rejection counts, and per-example outcomes. Evaluation calls matching without persisting suggestions.
- Measured result supplied for the current run: 10 examples; 4/10 correct guarded top-1; 40% guarded top-1 accuracy; 40% precision among accepted; 10 accepted matches; 300 rejected candidates; 0 rejected results; 0 no-confident-match results.
- The evaluation has one expected image per post even where multiple images may be visually relevant. The score is not production-level retrieval evidence and is not presented as a pass.

## Tests and documentation

- Added pytest coverage across schemas, vision and embedding clients, processing/retry paths, vector search, mismatch guard, API behavior, review, seed processing, and evaluation calculations.
- Updated README with setup, environment, migration, seed/processing, API, test, evaluation instructions, actual measured results, and limitations.
- Completed `EVIDENCE.md` with statuses and source/test references, separating unit-test evidence from live evaluation evidence.

## Known limitations and trade-offs

- Retrieval quality is limited: exact-label guarded top-1 is 4/10 on the current 10-post set.
- Single-image labels do not capture multiple valid matches; this makes exact-label accuracy incomplete as a relevance measure.
- The mismatch guard primarily enforces subject/category compatibility, confidence, and similarity; it does not guarantee activity/environment alignment.
- Existing image metadata has documented inaccuracies and uncertain claims. Metadata must remain image-grounded and should not be altered to force evaluation agreement.
- Confidence values are usage signals, not independently calibrated correctness probabilities. Local-call usage records do not measure monetary API cost.
- Some live acceptance probes, including a separately identified fox/wolf rejection and no-confident-match run, remain unverified outside unit tests.
