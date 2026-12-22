def hit(conn, page):
    with conn.transaction():
        r = conn.execute("SELECT views FROM page_view WHERE page=%s", (page,)).fetchone()
        if r is None:
            conn.execute("INSERT INTO page_view VALUES (%s,1)", (page,)); return 1
        conn.execute("UPDATE page_view SET views=%s WHERE page=%s", (r[0] + 1, page))
        return r[0] + 1
