
-- 1. Пользователи ----------------------------------------------------
CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    role          VARCHAR(20) NOT NULL,               -- 'student'/'teacher' (допускаем и ru-варианты)
    first_name    VARCHAR(100) NOT NULL,
    middle_name   VARCHAR(100),
    last_name     VARCHAR(100) NOT NULL,
    email         VARCHAR(255) NOT NULL,
    phone_number  VARCHAR(20),
    hobbies       TEXT,
    password_hash VARCHAR(255)                         -- заполним после импорта
);

CREATE UNIQUE INDEX idx_users_email       ON users (email);
CREATE INDEX        idx_users_role        ON users (role);
CREATE INDEX        idx_users_last_first  ON users (last_name, first_name);

-- 2. Классы -----------------------------------------------------------
CREATE TABLE classes (
    id       SERIAL PRIMARY KEY,
    name     VARCHAR(100) NOT NULL,
    grade    INTEGER NOT NULL,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT
);

CREATE INDEX idx_classes_owner_id ON classes (owner_id);
CREATE INDEX idx_classes_grade    ON classes (grade);

-- 3. Класс ↔ ученик ---------------------------------------------------
CREATE TABLE class_user_link (
    id       SERIAL PRIMARY KEY,
    class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    user_id  INTEGER NOT NULL REFERENCES users(id)   ON DELETE CASCADE
);

CREATE UNIQUE INDEX idx_class_user_link_pair ON class_user_link (class_id, user_id);
CREATE INDEX        idx_class_user_link_user ON class_user_link (user_id);

-- 4. Тесты ------------------------------------------------------------
CREATE TABLE tests (
    id    SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL
);

CREATE INDEX idx_tests_title ON tests (title);

-- 5. Задачи -----------------------------------------------------------
CREATE TABLE tasks (
    id             SERIAL PRIMARY KEY,
    text           TEXT NOT NULL,
    correct_answer VARCHAR(10) NOT NULL
);

CREATE INDEX idx_tasks_correct_answer ON tasks (correct_answer);

-- 6. Тест ↔ задача ----------------------------------------------------
CREATE TABLE test_task_link (
    id           SERIAL PRIMARY KEY,
    test_id      INTEGER NOT NULL REFERENCES tests(id) ON DELETE CASCADE,
    task_id      INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    order_number INTEGER NOT NULL
);

CREATE UNIQUE INDEX idx_test_task_link_pair  ON test_task_link (test_id, task_id);
CREATE INDEX        idx_test_task_link_order ON test_task_link (test_id, order_number);
CREATE INDEX        idx_test_task_link_task  ON test_task_link (task_id);

-- 7. Выдача теста ученику --------------------------------------------
CREATE TABLE test_class_user_link (
    id                  SERIAL PRIMARY KEY,
    test_id             INTEGER NOT NULL REFERENCES tests(id) ON DELETE CASCADE,
    class_user_link_id  INTEGER NOT NULL REFERENCES class_user_link(id) ON DELETE CASCADE,
    datetime_started    TIMESTAMP NOT NULL,
    datetime_ended      TIMESTAMP
);

CREATE INDEX idx_tcul_test         ON test_class_user_link (test_id);
CREATE INDEX idx_tcul_link         ON test_class_user_link (class_user_link_id);
CREATE INDEX idx_tcul_started      ON test_class_user_link (datetime_started);
CREATE INDEX idx_tcul_test_link    ON test_class_user_link (test_id, class_user_link_id);

-- 8. Попытка прохождения теста ---------------------------------------
-- Примечание: datetime_started допускает NULL — в исходных данных
-- встречаются попытки без времени старта (обрабатываются в приложении).
CREATE TABLE test_attempt (
    id                       SERIAL PRIMARY KEY,
    test_class_user_link_id  INTEGER NOT NULL REFERENCES test_class_user_link(id) ON DELETE CASCADE,
    flag_is_finished         BOOLEAN DEFAULT FALSE,
    datetime_started         TIMESTAMP,
    datetime_ended           TIMESTAMP
);

CREATE INDEX idx_test_attempt_link     ON test_attempt (test_class_user_link_id);
CREATE INDEX idx_test_attempt_finished ON test_attempt (flag_is_finished);
CREATE INDEX idx_test_attempt_started  ON test_attempt (datetime_started);

-- 9. Попытка решения задачи ------------------------------------------
-- Примечание: datetime_started допускает NULL — см. выше.
CREATE TABLE task_attempt (
    id               SERIAL PRIMARY KEY,
    task_id          INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    test_attempt_id  INTEGER NOT NULL REFERENCES test_attempt(id) ON DELETE CASCADE,
    answer           VARCHAR(10),
    datetime_started TIMESTAMP,
    time_spent       INTEGER DEFAULT 0
);

CREATE INDEX idx_task_attempt_attempt       ON task_attempt (test_attempt_id);
CREATE INDEX idx_task_attempt_task          ON task_attempt (task_id);
-- Композитный индекс (быстрый подсчёт ответов по попытке):
CREATE INDEX idx_task_attempt_attempt_task  ON task_attempt (test_attempt_id, task_id);
CREATE INDEX idx_task_attempt_answer        ON task_attempt (answer);

-- 10. журнал обращений к отчётам ------------------------------
CREATE TABLE report_access_log (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    report_type VARCHAR(50) NOT NULL,
    student_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    accessed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    parameters  JSONB
);

CREATE INDEX idx_report_access_user    ON report_access_log (user_id);
CREATE INDEX idx_report_access_student ON report_access_log (student_id);
CREATE INDEX idx_report_access_time    ON report_access_log (accessed_at DESC);