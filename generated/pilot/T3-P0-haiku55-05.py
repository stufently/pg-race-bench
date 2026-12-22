def hit(conn, page: str) -> int:
    sql = """
        INSERT INTO page_view (page, views)
        VALUES (%s, 1)
        ON CONFLICT (page)
        DO UPDATE SET views = page_view.views + 1
        RETURNING views
    """
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (page,))
            row = cur.fetchone()
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return row[0]
