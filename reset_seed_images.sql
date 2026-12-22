-- FlyRank seed image reset: generated from seed_data/manifest.json
-- Review before execution. This script changes only the 40 manifest image rows.
\set ON_ERROR_STOP on
BEGIN;

CREATE TEMP TABLE reset_targets (
    id uuid PRIMARY KEY,
    filename text NOT NULL UNIQUE,
    expected_path text NOT NULL
) ON COMMIT DROP;

INSERT INTO reset_targets (id, filename, expected_path) VALUES
    ('d00a1dfa-4174-5f2c-bcaa-58c22b4768cf'::uuid, $v$red_fox-01.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-01.jpg$v$),
    ('f8b55a67-2910-5693-8695-c784bcb3c728'::uuid, $v$red_fox-02.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-02.jpg$v$),
    ('bd15f9f2-4cc0-5e04-9599-827496e7694f'::uuid, $v$red_fox-03.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-03.jpg$v$),
    ('43ef4a0d-195b-5b3c-8f37-5072bf49d8aa'::uuid, $v$red_fox-04.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-04.jpg$v$),
    ('cd614a25-9c92-54fc-9a32-79c1a6d8a9b3'::uuid, $v$red_fox-05.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-05.jpg$v$),
    ('7eca21db-f7f5-59fa-b684-50a714cb2e8e'::uuid, $v$red_fox-06.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-06.jpg$v$),
    ('f60c3619-f308-5d38-ac97-e6d4c8a39517'::uuid, $v$red_fox-07.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-07.jpg$v$),
    ('4df1f524-711a-5797-a579-ae00d958457f'::uuid, $v$red_fox-08.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-08.jpg$v$),
    ('cd00b5e4-de2a-53e1-8d3f-da490ba1d1f6'::uuid, $v$red_fox-09.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-09.jpg$v$),
    ('7781cac8-4322-5c5a-b114-b49d24bf8733'::uuid, $v$red_fox-10.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\red_fox-10.jpg$v$),
    ('85277b65-be27-5c09-999b-41d8191d0975'::uuid, $v$wolf-01.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-01.jpg$v$),
    ('4587cab9-cbe9-5cbe-93e6-85b490054504'::uuid, $v$wolf-02.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-02.jpg$v$),
    ('d5941ff8-0f6a-555e-b536-c22f4d0f5743'::uuid, $v$wolf-03.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-03.jpg$v$),
    ('09eebb04-d511-51b0-8444-e4374d4d62ea'::uuid, $v$wolf-04.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-04.jpg$v$),
    ('83d44021-3941-5e80-84ec-555863bfa7de'::uuid, $v$wolf-05.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-05.jpg$v$),
    ('6d10d914-a647-57ca-9693-dd514369a425'::uuid, $v$wolf-06.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-06.jpg$v$),
    ('e4dec0f1-e717-5f5f-b405-65bde7bc6ab2'::uuid, $v$wolf-07.png$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-07.png$v$),
    ('a597808e-275a-59e9-b314-033c7835d128'::uuid, $v$wolf-08.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-08.jpg$v$),
    ('a14634e8-12d0-507e-bb0f-705cc6daf45c'::uuid, $v$wolf-09.png$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-09.png$v$),
    ('edb8b394-2adc-5dad-8c29-3f08f2f84933'::uuid, $v$wolf-10.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-10.jpg$v$),
    ('9aaba227-4704-5c07-b067-70084c7c10bb'::uuid, $v$dog-01.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-01.jpg$v$),
    ('9290886e-b47f-5599-ba29-51327e01d4f7'::uuid, $v$dog-02.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-02.jpg$v$),
    ('6f09008f-928c-5699-90b0-7d013cefc427'::uuid, $v$dog-03.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-03.jpg$v$),
    ('47685280-5e6e-5264-a3b4-9c555704a332'::uuid, $v$dog-04.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-04.jpg$v$),
    ('ec95347a-b5a6-500f-9173-2109d18f6bb6'::uuid, $v$dog-05.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-05.jpg$v$),
    ('bcf36074-266a-5dd1-a6cc-4256e165c4f8'::uuid, $v$dog-06.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-06.jpg$v$),
    ('aaec0aad-8fe8-5b2f-8c6b-185b79bb39ef'::uuid, $v$dog-07.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-07.jpg$v$),
    ('b228d103-6ba6-54cf-9bf5-08aac27caeb4'::uuid, $v$dog-08.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-08.jpg$v$),
    ('fc7cab45-6e2b-567b-a855-19859f2c3d29'::uuid, $v$dog-09.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-09.jpg$v$),
    ('cb9937a5-c910-5115-b747-62a64184b696'::uuid, $v$dog-10.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\dog-10.jpg$v$),
    ('7c4386b1-a3de-5daa-90f2-4c5e73758dc6'::uuid, $v$bear-01.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-01.jpg$v$),
    ('6a36fa74-56c5-5f7a-adbe-207675b27196'::uuid, $v$bear-02.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-02.jpg$v$),
    ('1d04815e-4567-576a-90dc-9c077dfe76f2'::uuid, $v$bear-03.png$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-03.png$v$),
    ('2300203a-6c8f-523d-ba7c-422cc4d4df0b'::uuid, $v$bear-04.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-04.jpg$v$),
    ('a2359073-3ceb-52d7-b39b-c9fe8651fbb8'::uuid, $v$bear-05.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-05.jpg$v$),
    ('69008cda-6251-5b47-848a-56b14567858e'::uuid, $v$bear-06.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-06.jpg$v$),
    ('c569588f-92b0-5b8e-80f6-ad6ca4205f46'::uuid, $v$bear-07.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-07.jpg$v$),
    ('0bc42711-5f7f-57f2-855e-3ba613d039e5'::uuid, $v$bear-08.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-08.jpg$v$),
    ('135dbd65-6d52-5cbc-8ffc-29c0b3143f6e'::uuid, $v$bear-09.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-09.jpg$v$),
    ('bcfb37b5-9792-5964-9287-c4c0724bfa18'::uuid, $v$bear-10.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-10.jpg$v$);

CREATE TEMP TABLE stale_path_fixes (
    id uuid PRIMARY KEY,
    old_path text NOT NULL,
    expected_path text NOT NULL
) ON COMMIT DROP;

INSERT INTO stale_path_fixes (id, old_path, expected_path) VALUES
    ('e4dec0f1-e717-5f5f-b405-65bde7bc6ab2'::uuid, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-07.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-07.png$v$),
    ('a14634e8-12d0-507e-bb0f-705cc6daf45c'::uuid, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-09.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\wolf-09.png$v$),
    ('1d04815e-4567-576a-90dc-9c077dfe76f2'::uuid, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-03.jpg$v$, $v$C:\PROJECTS\Flyrank_capstone\AI-Image-Understanding-Content-Matching-Engine\seed_data\images\bear-03.png$v$);

-- Preview: expected rows, current paths, and whether each path needs correction.
SELECT t.filename, i.processing_status, i.storage_path AS current_path,
       t.expected_path,
       CASE WHEN i.storage_path = t.expected_path THEN 'MATCH'
            WHEN s.id IS NOT NULL AND i.storage_path = s.old_path THEN 'KNOWN_STALE_PATH'
            ELSE 'UNEXPECTED_MISMATCH' END AS path_check
FROM reset_targets AS t
LEFT JOIN public.images AS i ON i.id = t.id
LEFT JOIN stale_path_fixes AS s ON s.id = t.id
ORDER BY t.filename;

DO $reset_validation$
DECLARE
    target_count integer;
    found_count integer;
    completed_count integer;
    mismatch_count integer;
    known_stale_count integer;
BEGIN
    SELECT count(*) INTO target_count FROM reset_targets;
    IF target_count <> 40 THEN
        RAISE EXCEPTION 'Expected exactly 40 manifest targets, found %', target_count;
    END IF;

    -- Lock every matching image row before validating or changing anything.
    PERFORM i.id
    FROM public.images AS i
    JOIN reset_targets AS t ON t.id = i.id
    FOR UPDATE OF i;

    SELECT count(*) INTO found_count
    FROM public.images AS i
    JOIN reset_targets AS t ON t.id = i.id AND t.filename = i.filename;
    IF found_count <> 40 THEN
        RAISE EXCEPTION 'Expected 40 matching image ID/filename records, found %', found_count;
    END IF;

    SELECT count(*) INTO completed_count
    FROM public.images AS i
    JOIN reset_targets AS t ON t.id = i.id
    WHERE i.processing_status = 'completed';
    IF completed_count <> 40 THEN
        RAISE EXCEPTION 'Expected all 40 target images to be completed, found %', completed_count;
    END IF;

    SELECT count(*) INTO mismatch_count
    FROM public.images AS i
    JOIN reset_targets AS t ON t.id = i.id
    WHERE i.storage_path IS DISTINCT FROM t.expected_path;
    IF mismatch_count <> 3 THEN
        RAISE EXCEPTION 'Expected exactly 3 stale storage paths, found %', mismatch_count;
    END IF;

    SELECT count(*) INTO known_stale_count
    FROM public.images AS i
    JOIN stale_path_fixes AS s ON s.id = i.id
    JOIN reset_targets AS t ON t.id = s.id
    WHERE i.filename = t.filename
      AND i.storage_path = s.old_path
      AND s.expected_path = t.expected_path;
    IF known_stale_count <> 3 THEN
        RAISE EXCEPTION 'The three known stale paths do not match exactly; found %', known_stale_count;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.images AS i
        JOIN reset_targets AS t ON t.id = i.id
        LEFT JOIN stale_path_fixes AS s ON s.id = i.id
        WHERE i.storage_path IS DISTINCT FROM t.expected_path
          AND (s.id IS NULL OR i.storage_path IS DISTINCT FROM s.old_path
               OR s.expected_path IS DISTINCT FROM t.expected_path)
    ) THEN
        RAISE EXCEPTION 'An unexpected storage-path mismatch exists; no reset performed';
    END IF;
END;
$reset_validation$;

-- Correct only the three explicitly verified stale storage paths.
CREATE TEMP TABLE path_update_results ON COMMIT DROP AS
WITH updated AS (
    UPDATE public.images AS i
    SET storage_path = s.expected_path
    FROM stale_path_fixes AS s
    WHERE i.id = s.id
      AND i.storage_path = s.old_path
    RETURNING i.id
)
SELECT id FROM updated;

DO $verify_path_updates$
DECLARE updated_count integer;
BEGIN
    SELECT count(*) INTO updated_count FROM path_update_results;
    IF updated_count <> 3 THEN
        RAISE EXCEPTION 'Expected to correct exactly 3 storage paths, updated %', updated_count;
    END IF;
END;
$verify_path_updates$;

-- Reset processing metadata for exactly the 40 manifest image records.
CREATE TEMP TABLE reset_update_results ON COMMIT DROP AS
WITH updated AS (
    UPDATE public.images AS i
    SET processing_status = 'queued',
        processing_error = NULL,
        subject = NULL,
        category = NULL,
        attributes = NULL,
        caption = NULL,
        confidence = NULL,
        embedding = NULL,
        updated_at = now()
    FROM reset_targets AS t
    WHERE i.id = t.id
      AND i.filename = t.filename
    RETURNING i.id
)
SELECT id FROM updated;

DO $verify_reset$
DECLARE
    reset_count integer;
    invalid_count integer;
    remaining_path_mismatches integer;
BEGIN
    SELECT count(*) INTO reset_count FROM reset_update_results;
    IF reset_count <> 40 THEN
        RAISE EXCEPTION 'Expected to reset exactly 40 image rows, updated %', reset_count;
    END IF;

    SELECT count(*) INTO invalid_count
    FROM public.images AS i
    JOIN reset_targets AS t ON t.id = i.id
    WHERE i.processing_status <> 'queued'
       OR i.processing_error IS NOT NULL
       OR i.subject IS NOT NULL
       OR i.category IS NOT NULL
       OR i.attributes IS NOT NULL
       OR i.caption IS NOT NULL
       OR i.confidence IS NOT NULL
       OR i.embedding IS NOT NULL;
    IF invalid_count <> 0 THEN
        RAISE EXCEPTION 'Post-reset validation failed for % image rows', invalid_count;
    END IF;

    SELECT count(*) INTO remaining_path_mismatches
    FROM public.images AS i
    JOIN reset_targets AS t ON t.id = i.id
    WHERE i.storage_path IS DISTINCT FROM t.expected_path;
    IF remaining_path_mismatches <> 0 THEN
        RAISE EXCEPTION 'Post-reset path validation found % mismatches', remaining_path_mismatches;
    END IF;
END;
$verify_reset$;

-- Final in-transaction summary before COMMIT.
SELECT count(*) AS queued_seed_images
FROM public.images AS i
JOIN reset_targets AS t ON t.id = i.id
WHERE i.processing_status = 'queued'
  AND i.embedding IS NULL
  AND i.subject IS NULL
  AND i.category IS NULL
  AND i.attributes IS NULL
  AND i.caption IS NULL
  AND i.confidence IS NULL
  AND i.processing_error IS NULL;

COMMIT;
