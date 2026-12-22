import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Если функция вернула значение, просмотр зафиксирован. Ошибки пробрасываются
    вызывающему коду. При обрыве соединения во время COMMIT исход неизвестен,
    поэтому повтор вызова может засчитать просмотр дважды.
    """
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При READ COMMITTED конкурентные upsert одной строки ждут друг друга
        # и не падают с ошибкой сериализации, какими бы ни были настройки по умолчанию.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur.execute(
            """
            INSERT INTO page_view AS pv (page, views)
            VALUES (%s, 1)
            ON CONFLICT (page) DO UPDATE
                SET views = pv.views + 1
            RETURNING pv.views
            """,
            (page,),
        )
        row = cur.fetchone()
        if row is None:
            # Возможно, например, если триггер или правило отменили запись.
            raise RuntimeError(f"Просмотр страницы {page!r} не был записан")

    return row[0]
