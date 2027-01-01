--======================== test_attempt ========================
-- Флаг «завершена» не согласован с наличием времени окончания
SELECT id, flag_is_finished, datetime_started, datetime_ended
FROM test_attempt
WHERE (flag_is_finished IS TRUE  AND datetime_ended IS NULL)
   OR (flag_is_finished IS FALSE AND datetime_ended IS NOT NULL);

-- Попытка началась раньше, чем ученику выдали тест
SELECT ta.id, ta.datetime_started AS attempt_start, tcul.datetime_started AS assigned_start
FROM test_attempt ta
JOIN test_class_user_link tcul ON tcul.id = ta.test_class_user_link_id
WHERE ta.datetime_started IS NOT NULL
  AND tcul.datetime_started IS NOT NULL
  AND ta.datetime_started < tcul.datetime_started;

-- Попытка началась позже, чем истёк срок выдачи
SELECT ta.id, ta.datetime_started, tcul.datetime_ended
FROM test_attempt ta
JOIN test_class_user_link tcul ON tcul.id = ta.test_class_user_link_id
WHERE ta.datetime_started IS NOT NULL
  AND tcul.datetime_ended   IS NOT NULL
  AND ta.datetime_started > tcul.datetime_ended;

-- Даты в будущем
SELECT id, datetime_started, datetime_ended
FROM test_attempt
WHERE datetime_started > NOW()
   OR datetime_ended   > NOW();


--======================== task_attempt ========================
-- Ответ вне временного окна родительской попытки
SELECT ta.id AS task_attempt_id, ta.datetime_started AS answer_start,
       t.id  AS test_attempt_id, t.datetime_started, t.datetime_ended
FROM task_attempt ta
JOIN test_attempt t ON t.id = ta.test_attempt_id
WHERE ta.datetime_started IS NOT NULL
  AND (   (t.datetime_started IS NOT NULL AND ta.datetime_started < t.datetime_started)
       OR (t.datetime_ended   IS NOT NULL AND ta.datetime_started > t.datetime_ended) );

-- Задача не входит в тест, к которому относится попытка
SELECT ta.id, ta.task_id, ta.test_attempt_id, tcul.test_id
FROM task_attempt ta
JOIN test_attempt t ON t.id = ta.test_attempt_id
JOIN test_class_user_link tcul ON tcul.id = t.test_class_user_link_id
LEFT JOIN test_task_link ttl
       ON ttl.test_id = tcul.test_id AND ttl.task_id = ta.task_id
WHERE ttl.id IS NULL;

-- Дубликат одной и той же задачи в одной попытке
SELECT test_attempt_id, task_id, COUNT(*) AS cnt
FROM task_attempt
GROUP BY test_attempt_id, task_id
HAVING COUNT(*) > 1;

-- Отрицательное или абсурдно большое время
SELECT id, task_id, time_spent
FROM task_attempt
WHERE time_spent < 0 OR time_spent > 24 * 3600;

-- Ответы с пробелами/регистром/длиной не как ожидается
SELECT id, answer
FROM task_attempt
WHERE answer IS NOT NULL
  AND (   answer <> btrim(answer)              -- пробелы по краям
       OR answer !~ '^[A-Za-zА-Яа-я0-9]$' );   -- не одна буква/цифра

--======================== test_class_user_link ======================== 
-- Окончание раньше старта
SELECT id, datetime_started, datetime_ended
FROM test_class_user_link
WHERE datetime_ended IS NOT NULL AND datetime_ended < datetime_started;

-- Время в будущем
SELECT id, datetime_started, datetime_ended
FROM test_class_user_link
WHERE datetime_started > NOW() OR datetime_ended > NOW();

--======================== Пользователи, роли, классы ========================
-- Неизвестная роль
SELECT id, email, role
FROM users
WHERE lower(role) NOT IN ('student','teacher','ученик','учитель','преподаватель');

-- Владелец класса — не преподаватель
SELECT c.id, c.name, u.id AS owner_id, u.role
FROM classes c
JOIN users u ON u.id = c.owner_id
WHERE lower(u.role) NOT IN ('teacher','учитель','преподаватель');

-- В class_user_link входит не ученик
SELECT cul.id, cul.class_id, cul.user_id, u.role
FROM class_user_link cul
JOIN users u ON u.id = cul.user_id
WHERE lower(u.role) NOT IN ('student','ученик');

-- Ученик без класса
SELECT u.id, u.email
FROM users u
LEFT JOIN class_user_link cul ON cul.user_id = u.id
WHERE lower(u.role) IN ('student','ученик') AND cul.id IS NULL;

-- Преподаватель без классов
SELECT u.id, u.email
FROM users u
LEFT JOIN classes c ON c.owner_id = u.id
WHERE lower(u.role) IN ('teacher','учитель','преподаватель') AND c.id IS NULL;

-- Формат email
SELECT id, email FROM users
WHERE email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$';

-- Пароль не установлен 
SELECT COUNT(*) AS no_password FROM users WHERE password_hash IS NULL;

-- Пустые ФИО
SELECT id, email FROM users
WHERE btrim(first_name) = '' OR btrim(last_name) = '';

--======================== Тесты, задачи, связи ========================
-- Тест без задач
SELECT t.id, t.title
FROM tests t
LEFT JOIN test_task_link ttl ON ttl.test_id = t.id
WHERE ttl.id IS NULL;

-- Задача не входит ни в один тест
SELECT tk.id, tk.text
FROM tasks tk
LEFT JOIN test_task_link ttl ON ttl.task_id = tk.id
WHERE ttl.id IS NULL;

-- Пустые тексты/ответы/названия
SELECT id, text, correct_answer FROM tasks
WHERE btrim(text) = '' OR btrim(correct_answer) = '';

SELECT id, title FROM tests WHERE btrim(title) = '';

-- Одинаковый order_number в одном тесте
SELECT test_id, order_number, COUNT(*)
FROM test_task_link
GROUP BY test_id, order_number
HAVING COUNT(*) > 1;

-- Отрицательный или нулевой порядок
SELECT id, test_id, order_number
FROM test_task_link
WHERE order_number <= 0;

-- Задача встречается в одном тесте более одного раза
SELECT test_id, task_id, COUNT(*)
FROM test_task_link
GROUP BY test_id, task_id
HAVING COUNT(*) > 1;

--======================== Общая целостность и дубли ========================
-- Сводка по строкам всех таблиц
SELECT 'users'                   AS tbl, COUNT(*) FROM users
UNION ALL SELECT 'classes',             COUNT(*) FROM classes
UNION ALL SELECT 'class_user_link',     COUNT(*) FROM class_user_link
UNION ALL SELECT 'tests',               COUNT(*) FROM tests
UNION ALL SELECT 'tasks',               COUNT(*) FROM tasks
UNION ALL SELECT 'test_task_link',      COUNT(*) FROM test_task_link
UNION ALL SELECT 'test_class_user_link',COUNT(*) FROM test_class_user_link
UNION ALL SELECT 'test_attempt',        COUNT(*) FROM test_attempt
UNION ALL SELECT 'task_attempt',        COUNT(*) FROM task_attempt
UNION ALL SELECT 'report_access_log',   COUNT(*) FROM report_access_log
ORDER BY tbl;

-- Дубли email 
SELECT email, COUNT(*) FROM users GROUP BY email HAVING COUNT(*) > 1;

-- Дубли пар «класс–ученик»
SELECT class_id, user_id, COUNT(*) FROM class_user_link
GROUP BY class_id, user_id HAVING COUNT(*) > 1;

--======================== Другие проверки ========================
-- Попытка помечена завершённой, но в ней нет ни одного task_attempt
SELECT ta.id
FROM test_attempt ta
LEFT JOIN task_attempt x ON x.test_attempt_id = ta.id
WHERE ta.flag_is_finished IS TRUE
  AND x.id IS NULL;

-- task_attempt с ответом, но с time_spent = 0 (информационно)
SELECT id, task_id, answer, time_spent
FROM task_attempt
WHERE answer IS NOT NULL AND btrim(answer) <> '' AND COALESCE(time_spent, 0) = 0;

--======================== Краткая сводка ========================
SELECT 'test_attempt: start>end'                           AS check_name,
       COUNT(*) AS bad
FROM test_attempt
WHERE datetime_started IS NOT NULL AND datetime_ended IS NOT NULL
  AND datetime_started > datetime_ended
UNION ALL
SELECT 'test_attempt: no_start_but_end', COUNT(*)
FROM test_attempt
WHERE datetime_started IS NULL AND datetime_ended IS NOT NULL
UNION ALL
SELECT 'test_attempt: finished_no_end', COUNT(*)
FROM test_attempt
WHERE flag_is_finished IS TRUE AND datetime_ended IS NULL
UNION ALL
SELECT 'test_attempt: not_finished_with_end', COUNT(*)
FROM test_attempt
WHERE flag_is_finished IS FALSE AND datetime_ended IS NOT NULL
UNION ALL
SELECT 'test_class_user_link: end<start', COUNT(*)
FROM test_class_user_link
WHERE datetime_ended IS NOT NULL AND datetime_ended < datetime_started
UNION ALL
SELECT 'task_attempt: negative_time_spent', COUNT(*)
FROM task_attempt
WHERE time_spent < 0
UNION ALL
SELECT 'task_attempt: task_not_in_test', COUNT(*)
FROM task_attempt ta
JOIN test_attempt t ON t.id = ta.test_attempt_id
JOIN test_class_user_link tcul ON tcul.id = t.test_class_user_link_id
LEFT JOIN test_task_link ttl
       ON ttl.test_id = tcul.test_id AND ttl.task_id = ta.task_id
WHERE ttl.id IS NULL
UNION ALL
SELECT 'users: bad_role', COUNT(*)
FROM users
WHERE lower(role) NOT IN ('student','teacher','ученик','учитель','преподаватель')
UNION ALL
SELECT 'users: no_password', COUNT(*)
FROM users
WHERE password_hash IS NULL
UNION ALL
SELECT 'classes: owner_not_teacher', COUNT(*)
FROM classes c
JOIN users u ON u.id = c.owner_id
WHERE lower(u.role) NOT IN ('teacher','учитель','преподаватель')
UNION ALL
SELECT 'tests: no_tasks', COUNT(*)
FROM tests t
LEFT JOIN test_task_link ttl ON ttl.test_id = t.id
WHERE ttl.id IS NULL
UNION ALL
SELECT 'tasks: orphan', COUNT(*)
FROM tasks tk
LEFT JOIN test_task_link ttl ON ttl.task_id = tk.id
WHERE ttl.id IS NULL
ORDER BY bad DESC, check_name;