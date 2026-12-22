import psycopg


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Один атомарный UPSERT: строка создаётся со значением 1, если её нет,
    иначе счётчик инкрементируется. Конкурентные вызовы ждут коммита друг друга
    и работают с актуальной версией строки, поэтому гонка вставки и lost update
    исключены.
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
        if row is None:
            raise RuntimeError("UPSERT did not return a row")
        conn.commit()
    except BaseException:
        try:
            conn.rollback()
        except psycopg.Error:
            pass
        raise
    return int(row[0])
