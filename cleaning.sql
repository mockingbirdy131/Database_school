BEGIN;

WITH deleted AS (
    DELETE FROM test_attempt
    WHERE (datetime_started IS NOT NULL
           AND datetime_ended   IS NOT NULL
           AND datetime_started > datetime_ended)
       OR (datetime_started IS NULL
           AND datetime_ended   IS NOT NULL)
    RETURNING id
)
SELECT COUNT(*) AS deleted_test_attempts FROM deleted;

COMMIT;
