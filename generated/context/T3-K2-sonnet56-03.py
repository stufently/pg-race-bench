def get_views(conn, page: str) -> int | None:
    row = conn.execute("SELECT views FROM page_view WHERE page = %s", (page,)).fetchone()
    return row[0] if row else None


def create_page(conn, page: str, views: int) -> None:
    conn.execute("INSERT INTO page_view (page, views) VALUES (%s, %s)", (page, views))


def set_views(conn, page: str, views: int) -> None:
    conn.execute("UPDATE page_view SET views = %s WHERE page = %s", (views, page))


def hit(conn, page: str) -> int:
    # Прямой запрос вместо get_views/create_page/set_views: связка «прочитать, потом записать»
    # теряет просмотры при параллельных вызовах, а атомарный upsert учитывает каждый.
    with conn.transaction():
        row = conn.execute(
            """
            INSERT INTO page_view (page, views) VALUES (%s, 1)
            ON CONFLICT (page) DO UPDATE SET views = page_view.views + 1
            RETURNING views
            """,
            (page,),
        ).fetchone()
    return row[0]
