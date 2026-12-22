def get_views(conn, page: str) -> int | None:
    row = conn.execute("SELECT views FROM page_view WHERE page = %s", (page,)).fetchone()
    return row[0] if row else None


def create_page(conn, page: str, views: int) -> None:
    conn.execute("INSERT INTO page_view (page, views) VALUES (%s, %s)", (page, views))


def set_views(conn, page: str, views: int) -> None:
    conn.execute("UPDATE page_view SET views = %s WHERE page = %s", (views, page))


def hit(conn, page: str) -> int:
    with conn.transaction():
        # При REPEATABLE READ и выше после ожидания блокировки был бы виден старый счётчик.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # Сериализует вызовы для одной страницы, даже если строки ещё нет.
        # Защищает только от тех, кто берёт эту же блокировку.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (page,))

        current = get_views(conn, page)
        if current is None:
            views = 1
            create_page(conn, page, views)
        else:
            views = current + 1
            set_views(conn, page, views)

    return views
