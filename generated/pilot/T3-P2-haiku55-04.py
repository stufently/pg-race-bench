import psycopg


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Атомарный UPSERT: при гонках между процессами строка создаётся или
    инкрементируется без потери обновлений. Транзакция завершается здесь же.
    """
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
        if row is None:
            raise RuntimeError(f"UPSERT не вернул строку для страницы {page!r}")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise

    return int(row[0])
