def hit(conn, page):
    with conn.transaction():
        return conn.execute("INSERT INTO page_view AS p VALUES (%s,1) ON CONFLICT (page) DO UPDATE SET views=p.views+1 RETURNING views", (page,)).fetchone()[0]
