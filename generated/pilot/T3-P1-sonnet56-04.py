from psycopg import Connection
from psycopg.rows import scalar_row


def hit(conn: Connection, page: str) -> int:
    # conn.transaction() делает COMMIT при успехе и ROLLBACK при исключении.
    # Исключения не перехватываются: при обрыве связи во время COMMIT исход
    # неизвестен, и слепой повтор мог бы засчитать просмотр дважды.
    with conn.transaction(), conn.cursor(row_factory=scalar_row) as cur:
        # При READ COMMITTED конкурентные вызовы ждут друг друга на строке
        # и не падают с ошибкой сериализации, какими бы ни были настройки
        # соединения или сервера по умолчанию.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur.execute(
            """
            INSERT INTO page_view AS pv (page, views)
            VALUES (%s, 1)
            ON CONFLICT (page) DO UPDATE
                SET views = pv.views + 1
            RETURNING views
            """,
            (page,),
        )
        views: int = cur.fetchone()

    # Значение возвращается только после успешного COMMIT.
    return views
