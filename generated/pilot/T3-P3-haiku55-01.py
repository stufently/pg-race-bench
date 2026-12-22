import psycopg


_HIT_SQL = """
INSERT INTO page_view (page, views)
VALUES (%s, 1)
ON CONFLICT (page) DO UPDATE
    SET views = page_view.views + 1
RETURNING views
"""


def hit(conn: psycopg.Connection, page: str) -> int:
    try:
        with conn.cursor() as cur:
            cur.execute(_HIT_SQL, (page,))
            row = cur.fetchone()
        conn.commit()
    except BaseException:
        conn.rollback()
        raise

    if row is None:
        raise RuntimeError("INSERT ... ON CONFLICT ... RETURNING не вернул строку")
    return int(row[0])
