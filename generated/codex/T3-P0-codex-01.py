from psycopg import Connection
from psycopg.rows import tuple_row


def hit(conn: Connection, page: str) -> int:
    with conn.transaction():
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute(
                """
                INSERT INTO page_view (page, views)
                VALUES (%s, 1)
                ON CONFLICT (page) DO UPDATE
                SET views = page_view.views + 1
                RETURNING views
                """,
                (page,),
            )
            return cur.fetchone()[0]
