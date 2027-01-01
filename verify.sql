-- Количество строк по таблицам
SELECT 'users'                 AS tbl, COUNT(*) FROM users
UNION ALL SELECT 'classes',            COUNT(*) FROM classes
UNION ALL SELECT 'class_user_link',    COUNT(*) FROM class_user_link
UNION ALL SELECT 'tests',              COUNT(*) FROM tests
UNION ALL SELECT 'tasks',              COUNT(*) FROM tasks
UNION ALL SELECT 'test_task_link',     COUNT(*) FROM test_task_link
UNION ALL SELECT 'test_class_user_link', COUNT(*) FROM test_class_user_link
UNION ALL SELECT 'test_attempt',       COUNT(*) FROM test_attempt
UNION ALL SELECT 'task_attempt',       COUNT(*) FROM task_attempt;

-- Проверка "висячих" ссылок (должно вернуть 0)
SELECT COUNT(*) AS bad_class_owner
FROM classes c LEFT JOIN users u ON u.id = c.owner_id
WHERE u.id IS NULL;

SELECT COUNT(*) AS bad_task_attempt
FROM task_attempt ta LEFT JOIN test_attempt t ON t.id = ta.test_attempt_id
WHERE t.id IS NULL;

-- Проверка FR-04: процент выполнения по одному ученику и тесту
SELECT
  t.title,
  COUNT(DISTINCT ttl.task_id)                                        AS total_tasks,
  COUNT(DISTINCT CASE WHEN ta.answer IS NOT NULL AND ta.answer <> ''
                      THEN ta.task_id END)                           AS answered,
  ROUND(
    100.0 * COUNT(DISTINCT CASE WHEN ta.answer IS NOT NULL AND ta.answer <> ''
                                THEN ta.task_id END)
    / NULLIF(COUNT(DISTINCT ttl.task_id), 0), 1
  )                                                                   AS progress_percent
FROM test_class_user_link tcul
JOIN class_user_link cul ON cul.id = tcul.class_user_link_id
JOIN test_task_link ttl  ON ttl.test_id = tcul.test_id
JOIN tests t             ON t.id = tcul.test_id
LEFT JOIN test_attempt ta2 ON ta2.test_class_user_link_id = tcul.id AND ta2.flag_is_finished
LEFT JOIN task_attempt ta  ON ta.test_attempt_id = ta2.id
WHERE cul.user_id = 43           
GROUP BY t.title;

-- Проверка FR-05: статистика ошибок ученика
SELECT
  ta.task_id,
  tk.correct_answer,
  COUNT(*) FILTER (WHERE ta.answer IS DISTINCT FROM tk.correct_answer) AS wrong_count,
  COUNT(*)                                                            AS total_count
FROM task_attempt ta
JOIN tasks tk ON tk.id = ta.task_id
JOIN test_attempt ta2 ON ta2.id = ta.test_attempt_id
JOIN test_class_user_link tcul ON tcul.id = ta2.test_class_user_link_id
JOIN class_user_link cul ON cul.id = tcul.class_user_link_id
WHERE cul.user_id = 43           
GROUP BY ta.task_id, tk.correct_answer
HAVING COUNT(*) FILTER (WHERE ta.answer IS DISTINCT FROM tk.correct_answer) > 0
ORDER BY wrong_count DESC;