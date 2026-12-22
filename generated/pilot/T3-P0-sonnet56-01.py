import psycopg
from psycopg import errors
from psycopg.rows import scalar_row


def hit(conn: psycopg.Connection, page: str) -> int:
    query = """
        INSERT INTO page_view AS pv (page, views)
        VALUES (%s, 1)
        ON CONFLICT (page) DO UPDATE SET views = pv.views + 1
        RETURNING views
    """
    while True:
        try:
            with conn.transaction(), conn.cursor(row_factory=scalar_row) as cur:
                views = cur.execute(query, (page,)).fetchone()
            return views
        except errors.SerializationFailure:
            # Возможно при REPEATABLE READ и SERIALIZABLE: транзакция откатена, повторяем.
            continue
