import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Если функция вернула значение, просмотр зафиксирован в БД. При ошибке
    транзакция откатывается и исключение передаётся вызывающему коду.
    Исключение: при обрыве соединения во время COMMIT исход неизвестен,
    поэтому слепой повтор вызова может посчитать просмотр дважды.
    """
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # На READ COMMITTED конкурентные вызовы ждут блокировку строки
        # и не получают ошибок сериализации, какими бы ни были настройки
        # соединения по умолчанию.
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
            # Возможно, только если триггер или правило отменили запись.
            raise RuntimeError(f"Просмотр страницы {page!r} не был записан")

    return row[0]
