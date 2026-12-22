import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При REPEATABLE READ и SERIALIZABLE параллельные вызовы
        # завершались бы ошибкой сериализации
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur.execute(
            """
            INSERT INTO page_view AS pv (page, views)
            VALUES (%s, 1)
            ON CONFLICT (page) DO UPDATE SET views = pv.views + 1
            RETURNING views
            """,
            (page,),
        )
        (views,) = cur.fetchone()
    return views
