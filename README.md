# Database_school

Веб-приложение для анализа успеваемости учеников онлайн-школы: реляционная
база **PostgreSQL 18**, аналитика на **Flask**, разграничение прав доступа,
подробный отчёт по каждому ученику и двухфакторная аутентификация.

---

## Содержание

- [Возможности](#возможности)
- [Use case](#use-case)
- [BPMN-схема](#bpmn-схема)
- [Технологии](#технологии)
- [Структура проекта](#структура-проекта)
- [Схема базы данных](#схема-базы-данных)
- [ER-диаграмма](#er-диаграмма)
- [Функциональные требования](#функциональные-требования)
- [Маршруты приложения](#маршруты-приложения)
- [Установка и запуск](#установка-и-запуск)
- [Проверка корректности данных и чистка](#проверка-корректности-данных-и-чистка)
- [Отчёт по ученику](#отчёт-по-ученику)
- [Регистрация обращений](#регистрация-обращений)
- [Смена пароля](#смена-пароля)
- [Двухфакторная аутентификация](#двухфакторная-аутентификация)

---

## Возможности

- Авторизация по email и паролю.
- Смена пароля в настройках.
- Двухфакторная аутентификация на основе TOTP (RFC 6238) с резервными кодами.
- Определение роли пользователя: преподаватель / ученик.
- Преподаватель видит только учеников назначенных ему классов.
- Регистрация каждого обращения к отчёту об успеваемости.
- Подробный отчёт по ученику: профиль, классы и преподаватели, выданные
  тесты, все попытки, задачи, ответы, время, последние действия.

---

### Use case

```mermaid
flowchart LR
    student(["Ученик"])
    teacher(["Преподаватель"])

    UC1("Войти по email/паролю")
    UC2("Ввести 2FA-код")
    UC3("Сменить пароль")
    UC4("Открыть свой отчёт")
    UC5("Открыть отчёт ученика своего класса")
    UC6("Включить / выключить 2FA")
    UC7("Управлять резервными кодами")

    student --> UC1
    teacher --> UC1
    UC1 -.-> UC2
    student --> UC4
    teacher --> UC5
    student --> UC3
    teacher --> UC3
    student --> UC6
    teacher --> UC6
    student --> UC7
    teacher --> UC7
```
---

### BPMN-схема
![BPMN: вход и просмотр отчёта](docs/diagrams/bpmn_login_report.svg)

---

## Технологии

- Python 3.10+
- PostgreSQL 18 (pgAdmin 4)
- Flask, Flask-SQLAlchemy, Flask-Login
- SQLAlchemy, psycopg2-binary
- Werkzeug (хеширование паролей)
- pyotp (TOTP), qrcode[pil] (генерация QR-кода)
- Bootstrap 5 (CDN)

---

## Структура проекта

```
Database_school/
├── app.py                    # Flask-приложение (маршруты, авторизация, 2FA)
├── config.py                 # настройки подключения к PostgreSQL
├── models.py                 # SQLAlchemy-модели
├── reports.py                # расчёты статистики по ученику
├── seed_passwords.py         # установка временных паролей
├── schema.sql                # DDL: таблицы и индексы
├── post_load.sql             # сброс SERIAL-последовательностей
├── verify.sql                # проверочные запросы
├── data_checks.sql           # диагностика данных
├── cleaning.sql              # чистка данных
├── requirements.txt          # зависимости Python
├── data/                     # исходные CSV
├── static/
│   └── css/
│       └── style.css
└── templates/
    ├── base.html
    ├── login.html
    ├── teacher_dashboard.html
    ├── student_report.html
    ├── error.html
    ├── settings.html
    ├── setup_2fa.html
    ├── show_backup_codes.html
    └── two_factor.html
```

---

## Схема базы данных

| Таблица | Назначение |
|---|---|
| `users` | Пользователи: ученики и преподаватели. Поля: `role`, ФИО, `email`, `password_hash`, `totp_secret`, `totp_enabled` |
| `classes` | Классы (`owner_id` - преподаватель-владелец) |
| `class_user_link` | Связь "класс - ученик" |
| `tests` | Тесты |
| `tasks` | Задачи (`text`, `correct_answer`) |
| `test_task_link` | Связь "тест - задача" с порядковым номером |
| `test_class_user_link` | Выдача теста ученику с окном доступа |
| `test_attempt` | Попытки прохождения теста |
| `task_attempt` | Попытки решения конкретных задач |
| `report_access_log` | Журнал обращений к отчётам |
| `totp_backup_codes` | Хеши резервных кодов 2FA (`user_id`, `code_hash`, `used_at`) |

### Индексы

- уникальные: `users(email)`, `class_user_link(class_id, user_id)`,
  `test_task_link(test_id, task_id)`;
- по всем внешним ключам;
- составной `task_attempt(test_attempt_id, task_id)`;
- `test_task_link(test_id, order_number)` - упорядоченный вывод задач теста;
- `report_access_log(accessed_at DESC)` - быстрый просмотр последних обращений;
- `totp_backup_codes(user_id)` и частичный
  `totp_backup_codes(user_id) WHERE used_at IS NULL` - выборка активных
  резервных кодов.

### ER-диаграмма

```mermaid
erDiagram
    USERS {
        int id PK
        varchar role
        varchar first_name
        varchar middle_name
        varchar last_name
        varchar email UK
        varchar phone_number
        text hobbies
        varchar password_hash
        varchar totp_secret
        boolean totp_enabled
    }
    CLASSES {
        int id PK
        varchar name
        int grade
        int owner_id FK
    }
    CLASS_USER_LINK {
        int id PK
        int class_id FK
        int user_id FK
    }
    TESTS {
        int id PK
        varchar title
    }
    TASKS {
        int id PK
        text text
        varchar correct_answer
    }
    TEST_TASK_LINK {
        int id PK
        int test_id FK
        int task_id FK
        int order_number
    }
    TEST_CLASS_USER_LINK {
        int id PK
        int test_id FK
        int class_user_link_id FK
        timestamp datetime_started
        timestamp datetime_ended
    }
    TEST_ATTEMPT {
        int id PK
        int test_class_user_link_id FK
        boolean flag_is_finished
        timestamp datetime_started
        timestamp datetime_ended
    }
    TASK_ATTEMPT {
        int id PK
        int task_id FK
        int test_attempt_id FK
        varchar answer
        timestamp datetime_started
        int time_spent
    }
    REPORT_ACCESS_LOG {
        int id PK
        int user_id FK
        varchar report_type
        int student_id FK
        timestamp accessed_at
        jsonb parameters
    }
    TOTP_BACKUP_CODES {
        int id PK
        int user_id FK
        varchar code_hash
        timestamp used_at
    }

    USERS ||--o{ CLASSES : "владеет"
    USERS ||--o{ CLASS_USER_LINK : "ученик"
    CLASSES ||--o{ CLASS_USER_LINK : "включает"
    CLASS_USER_LINK ||--o{ TEST_CLASS_USER_LINK : "выдача"
    TESTS ||--o{ TEST_CLASS_USER_LINK : "выдаётся"
    TESTS ||--o{ TEST_TASK_LINK : "содержит"
    TASKS ||--o{ TEST_TASK_LINK : "входит в"
    TEST_CLASS_USER_LINK ||--o{ TEST_ATTEMPT : "попытки"
    TEST_ATTEMPT ||--o{ TASK_ATTEMPT : "ответы"
    TASKS ||--o{ TASK_ATTEMPT : "решается"
    USERS ||--o{ REPORT_ACCESS_LOG : "открывает"
    USERS ||--o{ TOTP_BACKUP_CODES : "резервные коды"
```

---

## Функциональные требования

| ID | Требование | Реализация |
|---|---|---|
| FR-01 | Авторизация пользователя | `/login`, хеши Werkzeug; при включённой 2FA - второй шаг `/2fa` |
| FR-02 | Определение роли | `users.role` (`student`/`teacher` и русские варианты) |
| FR-03 | Доступ только к своим классам | Проверка `classes.owner_id` при открытии отчёта |
| FR-04 | Отчет об успеваемости ученика | Вычисляется в `reports.py` |
| FR-05 | Регистрация обращений к отчётам | Запись в `report_access_log` при каждом открытии отчёта |

---

## Маршруты приложения

| Метод | Маршрут | Назначение |
|---|---|---|
| GET/POST | `/login` | Вход по email и паролю |
| GET/POST | `/2fa` | Второй фактор (TOTP или резервный код) |
| GET | `/logout` | Выход |
| GET | `/dashboard` | Панель преподавателя или редирект ученика на свой отчёт |
| GET | `/report/student/<id>` | Отчёт по ученику (с проверкой прав и логированием) |
| GET | `/settings` | Настройки пользователя |
| GET/POST | `/setup-2fa` | Включение 2FA (QR-код, подтверждение кодом) |
| GET | `/setup-2fa/backup-codes` | Однократный показ резервных кодов |
| POST | `/disable-2fa` | Отключение 2FA (с подтверждением пароля) |
| POST | `/regenerate-backup-codes` | Перегенерация резервных кодов (с паролем) |
| POST | `/change-password` | Смена пароля (текущий + новый + подтверждение) |

---

## Установка и запуск

### 1. Подготовка базы данных

1. В pgAdmin 4 создайте базу `school_db`.
2. В **Query Tool** выполните `schema.sql`.
3. Загрузите CSV в порядке:

   ```
   users → classes → class_user_link → tests → tasks →
   test_task_link → test_class_user_link → test_attempt → task_attempt
   ```

   Для таблиц с датами формата `DD.MM.YYYY` (`test_class_user_link`,
   `test_attempt`, `task_attempt`):

   ```sql
   SET datestyle TO 'ISO, DMY';
   COPY test_class_user_link (id, test_id, class_user_link_id, datetime_started, datetime_ended)
   FROM 'ВАШ ПУТЬ К ФАЙЛУ'
   WITH (FORMAT csv, HEADER true, DELIMITER ',', ENCODING 'UTF8', NULL '');
   ```

4. Выполните `post_load.sql` - сброс SERIAL-последовательностей.
5. Примените миграцию для 2FA (см. раздел
   [Двухфакторная аутентификация](#двухфакторная-аутентификация)):
   добавьте поля `totp_secret`, `totp_enabled` в `users` и таблицу
   `totp_backup_codes`.

### 2. Python-окружение

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Настройка подключения

В `config.py` укажите пароль пользователя `postgres` (замените на свой):

```python
DB_PASSWORD = "postgres"
```

### 4. Пароли пользователей

```powershell
python seed_passwords.py
```

Скрипт установит временный пароль `password123` всем пользователям
с пустым `password_hash`.

После первого входа пароль можно сменить в разделе **Настройки** → **Смена пароля**.

### 5. Запуск

```powershell
python app.py
```

Откройте `http://127.0.0.1:5000`, войдите по email из таблицы `users`
и паролю `password123`.

---

## Проверка корректности данных и чистка

Перед использованием отчётов выполнена проверка и чистка данных.
Скрипты - в `data_checks.sql` и `cleaning.sql`.

### Что было вычищено

Удалено **24 строки** из `test_attempt` с некорректным временем
(`cleaning.sql`):

- `datetime_started > datetime_ended` (старт позже окончания);
- `datetime_started IS NULL AND datetime_ended IS NOT NULL`
  (нет старта, но есть окончание).

Удаление `test_attempt` каскадно удалило связанные `task_attempt`
(`ON DELETE CASCADE`). Перед удалением сделана резервная копия
(`test_attempt_backup`, `task_attempt_backup`).

### Регулярные проверки (`data_checks.sql`)

Каждый запрос возвращает строки-аномалии; пустой результат - данные чистые.

**Временные аномалии:**

- `test_attempt`: флаг завершения не согласован с временем окончания;
  попытка началась раньше выдачи теста или позже истечения срока;
  даты в будущем.
- `task_attempt`: ответ вне временного окна родительской попытки;
  задача не входит в тест, к которому относится попытка;
  дубликат задачи в одной попытке; отрицательное или абсурдно большое
  time_spent; ответы с пробелами/регистром/длиной не как ожидается.
- `test_class_user_link`: окончание раньше старта; время в будущем.

**Пользователи, роли, классы:**

- неизвестная роль;
- владелец класса - не преподаватель;
- в `class_user_link` входит не ученик;
- ученик без класса; преподаватель без классов;
- некорректный формат email;
- пароль не установлен;
- пустые ФИО.

**Тесты, задачи, связи:**

- тест без задач; задача не входит ни в один тест;
- пустые тексты/ответы/названия;
- одинаковый `order_number` в одном тесте;
- отрицательный или нулевой порядок;
- задача встречается в одном тесте более одного раза.

**Общая целостность и дубли:**

- сводка по строкам всех таблиц;
- дубли email;
- дубли пар "класс–ученик".

**Другие проверки:**

- попытка помечена завершённой, но в ней нет ни одного `task_attempt`;
- `task_attempt` с ответом, но с `time_spent = 0` (информационно).

**Краткая сводка** - один запрос, возвращающий количество проблемных
строк по каждой категории. Полезна после любой массовой правки.

---

## Отчёт по ученику

Страница `/report/student/<id>` показывает:

- профиль (ФИО, email, телефон, хобби);
- классы и преподавателей;
- выданные тесты и все попытки;
- сводные карточки: количество выдач, попыток, завершённых попыток,
  общее время, средний процент выполнения, средний процент
  правильных ответов, количество ответов/верных/ошибок;
- процент выполнения и правильности по каждой попытке;
- суммарное и среднее время;
- детализацию по каждой задаче (ответ, правильный ответ,
  верно/ошибка/нет ответа);
- статистику ошибок по задачам;
- последние попытки.

**Права доступа:** ученик - только свой отчёт; преподаватель - только
ученики классов, где `classes.owner_id = id преподавателя`. При попытке
открыть чужой отчёт возвращается `403`.

---

## Регистрация обращений

Каждое открытие `/report/student/<id>` создаёт запись в
`report_access_log`: пользователь, тип отчёта, id ученика, время,
параметры (роль, путь, IP). Запись создаётся и для ученика, смотрящего
свой отчёт, и для преподавателя.

---

## Смена пароля

Доступна в разделе **Настройки** любому авторизованному пользователю.

### Правила

- Обязателен ввод текущего пароля.
- Новый пароль — не менее 8 символов.
- Новый пароль и подтверждение должны совпадать.
- Новый пароль не должен совпадать с текущим.

### Как это работает

Маршрут `POST /change-password`:

1. Проверяет текущий пароль через `current_user.check_password(...)`.
2. Проверяет длину и совпадение нового пароля с подтверждением.
3. Обновляет `users.password_hash` через `current_user.set_password(...)`
   (хеш Werkzeug, у каждого пользователя своя соль).
4. Показывает flash-сообщение и возвращает на `/settings`.

Пользователь выходит из системы после смены пароля.

---

## Двухфакторная аутентификация

Поддерживается 2FA на основе TOTP (RFC 6238).

### Как это работает

1. Пользователь входит по email и паролю.
2. Если у пользователя включена 2FA, создаётся "отложенная" сессия и
   происходит редирект на `/2fa`.
3. На `/2fa` нужно ввести 6-значный код из приложения-аутентификатора
   или один из резервных кодов.
4. После успешной проверки выполняется вход.

### Включение и отключение

- Включение - в разделе **Настройки** → **Включить 2FA**.
  Показывается QR-код и секрет для ручного ввода. После подтверждения
  кодом 2FA включается, и один раз показываются 8 резервных кодов.
- Резервные коды хранятся как хеши в `totp_backup_codes`; каждый код
  действует до первого использования (`used_at`).
- Отключение 2FA и перегенерация резервных кодов требуют подтверждения
  паролем.

### Миграция БД

```sql
ALTER TABLE users ADD COLUMN totp_secret  VARCHAR(32);
ALTER TABLE users ADD COLUMN totp_enabled BOOLEAN DEFAULT FALSE;

CREATE TABLE totp_backup_codes (
    id        SERIAL PRIMARY KEY,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash VARCHAR(255) NOT NULL,
    used_at   TIMESTAMP
);

CREATE INDEX idx_totp_backup_user   ON totp_backup_codes (user_id);
CREATE INDEX idx_totp_backup_active ON totp_backup_codes (user_id) WHERE used_at IS NULL;
```

---
