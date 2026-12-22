def merge_pages(conn, src: str, dst: str) -> int:
    a = conn.execute("SELECT views FROM page_view WHERE page = %s", (src,)).fetchone()
    b = conn.execute("SELECT views FROM page_view WHERE page = %s", (dst,)).fetchone()
    total = (a[0] if a else 0) + (b[0] if b else 0)
    if b is None:
        conn.execute("INSERT INTO page_view (page, views) VALUES (%s, %s)", (dst, total))
    else:
        conn.execute("UPDATE page_view SET views = %s WHERE page = %s", (total, dst))
    conn.execute("DELETE FROM page_view WHERE page = %s", (src,))
    conn.commit()
    return total


def hit(conn, page: str) -> int:
    # Внимание: параллельный merge_pages для той же страницы может затереть или удалить
    # засчитанный просмотр (он читает без блокировок и пишет готовую сумму).
    # Изменением одной только hit это не исправить.
    try:
        views = conn.execute(
            "INSERT INTO page_view (page, views) VALUES (%s, 1) "
            "ON CONFLICT (page) DO UPDATE SET views = page_view.views + 1 "
            "RETURNING views",
            (page,),
        ).fetchone()[0]
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return views
