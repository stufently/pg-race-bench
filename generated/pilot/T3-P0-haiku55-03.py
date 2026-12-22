from psycopg import Connection


def hit(conn: Connection, page: str) -> int:
    try:
        with conn.cursor() as cur:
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
            row = cur.fetchone()
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return int(row[0])
