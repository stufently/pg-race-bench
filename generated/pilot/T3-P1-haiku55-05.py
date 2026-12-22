import psycopg


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Строка создаётся со значением 1, если её нет, иначе счётчик увеличивается.
    Операция атомарна, поэтому параллельные вызовы не теряют просмотры.
    Транзакция завершается внутри функции: commit при успехе, rollback при ошибке.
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
            raise RuntimeError("INSERT ... RETURNING не вернул строку")

        views = int(row[0])
        conn.commit()
    except BaseException:
        try:
            conn.rollback()
        except Exception:
            # Исходное исключение важнее ошибки при откате.
            pass
        raise

    return views
