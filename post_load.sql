-- =========================================================
-- post_load.sql — сброс SERIAL-последовательностей
-- Выполнить один раз после загрузки всех CSV.
-- Данные в таблицах не меняются — обновляются только счётчики.
-- =========================================================

SELECT setval(pg_get_serial_sequence('users',                 'id'), COALESCE(MAX(id), 1), true) FROM users;
SELECT setval(pg_get_serial_sequence('classes',               'id'), COALESCE(MAX(id), 1), true) FROM classes;
SELECT setval(pg_get_serial_sequence('class_user_link',       'id'), COALESCE(MAX(id), 1), true) FROM class_user_link;
SELECT setval(pg_get_serial_sequence('tests',                 'id'), COALESCE(MAX(id), 1), true) FROM tests;
SELECT setval(pg_get_serial_sequence('tasks',                 'id'), COALESCE(MAX(id), 1), true) FROM tasks;
SELECT setval(pg_get_serial_sequence('test_task_link',        'id'), COALESCE(MAX(id), 1), true) FROM test_task_link;
SELECT setval(pg_get_serial_sequence('test_class_user_link',  'id'), COALESCE(MAX(id), 1), true) FROM test_class_user_link;
SELECT setval(pg_get_serial_sequence('test_attempt',          'id'), COALESCE(MAX(id), 1), true) FROM test_attempt;
SELECT setval(pg_get_serial_sequence('task_attempt',          'id'), COALESCE(MAX(id), 1), true) FROM task_attempt;
SELECT setval(pg_get_serial_sequence('report_access_log',     'id'), COALESCE(MAX(id), 1), true) FROM report_access_log;