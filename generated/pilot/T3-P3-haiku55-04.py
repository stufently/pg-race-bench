import psycopg
from psycopg import errors

_UPSERT_SQL = """
INSERT INTO page_view (page, views)
VALUES (%s, 1)
ON CONFLICT (page) DO UPDATE
SET views = page_view.views + 1
RETURNING views
"""

_MAX_ATTEMPTS = 5


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Один атомарный INSERT ... ON CONFLICT DO UPDATE: создаёт строку со значением 1
    либо инкрементирует существующую. Гонка вставки исключена уникальным индексом,
    lost update исключён блокировкой строки и перечитыванием её актуальной версии.
    При конфликте сериализации (уровни REPEATABLE READ / SERIALIZABLE) операция
    повторяется до _MAX_ATTEMPTS раз.
    """
    attempt = 0
    while True:
        attempt += 1
        try:
            with conn.cursor() as cur:
                cur.execute(_UPSERT_SQL, (page,))
                row = cur.fetchone()
            conn.commit()
        except errors.SerializationFailure:
            conn.rollback()
            if attempt >= _MAX_ATTEMPTS:
                raise
            continue
        except BaseException:
            conn.rollback()
            raise

        if row is None:
            raise RuntimeError("upsert вернул пустой результат")
        return int(row[0])
