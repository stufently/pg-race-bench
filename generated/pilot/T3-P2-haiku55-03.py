from psycopg import Connection


_HIT_SQL = """
INSERT INTO page_view (page, views)
VALUES (%s, 1)
ON CONFLICT (page) DO UPDATE
SET views = page_view.views + 1
RETURNING views
"""


def hit(conn: Connection, page: str) -> int:
    try:
        with conn.cursor() as cur:
            cur.execute(_HIT_SQL, (page,))
            row = cur.fetchone()
        if row is None:
            raise RuntimeError("INSERT ... ON CONFLICT не вернул строку")
        conn.commit()
    except BaseException:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    return row[0]
