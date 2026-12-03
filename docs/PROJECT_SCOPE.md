# AI Image Understanding & Content Matching Engine

## 1. Problem

Content teams create written posts and maintain image libraries, but selecting a factually appropriate image is often manual. A semantically similar image can still depict the wrong subject.

This system understands image content, matches images to written blog posts, and rejects mismatched recommendations with an explanation.

## 2. Goal

Build a backend service that:

1. Understands uploaded images.
2. Generates structured metadata describing each image.
3. Creates semantic representations of images and written posts.
4. Ranks images according to semantic relevance.
5. Rejects unsuitable recommendations using a mismatch guard.
6. Provides an explanation when a recommendation is rejected.
7. Allows a human reviewer to approve or reject suggestions.

## 3. Required Mismatch Example

Post:

> "The behavior of red foxes"

Candidate image:

> A gray wolf in the forest.

Expected result:

**REJECTED**

Reason:

> Animal category mismatch: expected fox, detected wolf.

If no candidate satisfies the configured similarity and confidence thresholds:

**NO CONFIDENT MATCH**

The system must prefer rejection over an unreliable recommendation.

## 4. Core Data

### Image

- id
- filename
- storage reference
- processing status
- detected subject
- category
- attributes
- caption
- confidence
- embedding
- processing cost

### Post

- id
- title
- content
- embedding

### Suggestion

- id
- post id
- image id
- similarity score
- guard decision
- rejection reason
- review status

### User

- id
- email
- password hash
- role

## 5. Matching Strategy

The system will use two signals:

### Semantic similarity

The image caption and post content are converted into embeddings and compared using cosine similarity.

### Mismatch guard

The final decision combines:

- semantic similarity
- detected image category
- post-relevant category
- model confidence
- configured thresholds

A high similarity score alone is not sufficient for acceptance.

## 6. API Surface

### Images

`POST /api/v1/images`

Upload an image for processing.

`GET /api/v1/images/{id}`

Retrieve image metadata and processing status.

### Posts

`POST /api/v1/posts`

Create a written post.

`GET /api/v1/posts/{id}/images`

Return ranked image suggestions for the post.

### Suggestions

`GET /api/v1/suggestions/{id}`

Inspect a recommendation and its reasoning.

`POST /api/v1/suggestions/{id}/approve`

Approve a recommendation.

`POST /api/v1/suggestions/{id}/reject`

Reject a recommendation.

### Authentication

Protected management and review endpoints will require authentication.

## 7. Processing Flow

```text
Image Upload
     |
     v
API
     |
     v
Database
     |
     v
Background Job
     |
     +--> Vision Model
     |       |
     |       v
     |   Structured Metadata
     |
     +--> Embedding
             |
             v
        Vector Storage


Post
 |
 v
Embedding
 |
 v
Similarity Ranking
 |
 v
Mismatch Guard
 |
 +--> Accepted suggestion
 |
 +--> Rejected with explanation
 |
 v
Human Review
```

## 8. Background Processing

Vision and embedding generation will run asynchronously so that slow AI operations do not block API requests.

Jobs will support:

- retries
- processing status
- failure tracking
- per-call cost tracking

## 9. Human Review

The system exposes API endpoints for reviewers to:

- inspect suggested image/post pairs
- see similarity and guard results
- approve suggestions
- reject suggestions

A full frontend is outside the initial scope.

## 10. Evaluation

A labeled evaluation set contains written posts and their expected correct images.

The system will report top-1 precision:

```text
correct first recommendation
----------------------------
total evaluated posts
```

The evaluation will be used to tune the similarity and mismatch thresholds rather than choosing them arbitrarily.

## 11. Non-Goals

This project will not:

- build a different content-management product
- build a public social network
- require a full frontend
- generate new images as part of the core system

The system focuses specifically on **understanding an image library, matching suitable images to written content, and safely rejecting mismatches**.