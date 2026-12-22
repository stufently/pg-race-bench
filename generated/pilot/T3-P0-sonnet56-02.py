import psycopg
from psycopg import errors


def hit(conn: psycopg.Connection, page: str) -> int:
    query = """
        INSERT INTO page_view AS p (page, views)
        VALUES (%s, 1)
        ON CONFLICT (page) DO UPDATE SET views = p.views + 1
        RETURNING views
    """
    while True:
        try:
            with conn.transaction():
                (views,) = conn.execute(query, (page,)).fetchone()
            return views
        except errors.SerializationFailure:
            # Возможна при REPEATABLE READ / SERIALIZABLE: транзакция
            # откатилась целиком, поэтому повтор не посчитает просмотр дважды.
            continue
