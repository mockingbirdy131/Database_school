"""
Заполняет users.password_hash хешем временного пароля.
Запускать один раз после импорта всех CSV.
Требуется: pip install psycopg2-binary werkzeug
"""
import sys
import psycopg2
from werkzeug.security import generate_password_hash

# --- НАСТРОЙКИ ПОДКЛЮЧЕНИЯ ---
DB_NAME = "school_db"
DB_USER = "postgres"
DB_PASSWORD = "postgres"   
DB_HOST = "localhost"
DB_PORT = "5432"

DEFAULT_PASSWORD = "password123"         # временный пароль для всех


def main():
    try:
        conn = psycopg2.connect(
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            host=DB_HOST,
            port=DB_PORT,
        )
    except Exception as e:
        print("Не удалось подключиться к БД:", e)
        sys.exit(1)

    conn.autocommit = True
    with conn.cursor() as cur:
        # 1. Проверим, что таблица users не пустая
        cur.execute("SELECT COUNT(*) FROM users")
        total = cur.fetchone()[0]
        print(f"Всего пользователей в users: {total}")
        if total == 0:
            print("Таблица users пуста — сначала загрузите user.csv.")
            conn.close()
            sys.exit(1)

        # 2. Найдём пользователей без пароля
        cur.execute("SELECT id, email FROM users WHERE password_hash IS NULL")
        rows = cur.fetchall()
        print(f"Пользователей без пароля: {len(rows)}")

        if not rows:
            print("У всех пользователей уже установлен пароль. Ничего делать не нужно.")
            conn.close()
            return

        # 3. Проставим хеш каждому (у каждого своя соль)
        for uid, email in rows:
            h = generate_password_hash(DEFAULT_PASSWORD)
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (h, uid),
            )

        # 4. Проверим результат
        cur.execute("SELECT COUNT(*) FROM users WHERE password_hash IS NULL")
        left = cur.fetchone()[0]
        print(f"Готово. Осталось без пароля: {left}")
        print(f"Временный пароль для входа: {DEFAULT_PASSWORD}")

    conn.close()


if __name__ == "__main__":
    main()