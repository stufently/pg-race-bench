import psycopg


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Один атомарный оператор INSERT ... ON CONFLICT DO UPDATE создаёт строку
    со значением 1, если её нет, иначе увеличивает счётчик. Конкурентные
    вызовы сериализуются блокировкой строки, поэтому просмотры не теряются.
    """
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO page_view (page, views)
                VALUES (%s, 1)
                ON CONFLICT (page)
                DO UPDATE SET views = page_view.views + 1
                RETURNING views
                """,
                (page,),
            )
            row = cur.fetchone()
        conn.commit()
    except BaseException:
        conn.rollback()
        raise

    if row is None:
        raise RuntimeError("upsert did not return a row")
    return row[0]
