import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    query = """
        INSERT INTO page_view AS p (page, views)
        VALUES (%s, 1)
        ON CONFLICT (page) DO UPDATE
        SET views = p.views + 1
        RETURNING p.views
    """
    while True:
        try:
            with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
                cur.execute(query, (page,))
                (views,) = cur.fetchone()
            return views
        except psycopg.errors.SerializationFailure:
            # Возможна при REPEATABLE READ / SERIALIZABLE; транзакция уже откатана.
            continue
