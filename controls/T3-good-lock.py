def hit(conn, page):
    with conn.transaction():
        conn.execute("INSERT INTO page_view VALUES (%s,0) ON CONFLICT DO NOTHING", (page,))
        v = conn.execute("SELECT views FROM page_view WHERE page=%s FOR UPDATE", (page,)).fetchone()[0] + 1
        conn.execute("UPDATE page_view SET views=%s WHERE page=%s", (v, page))
        return v
