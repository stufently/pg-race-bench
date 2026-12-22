import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Если функция вернула значение, транзакция зафиксирована. При ошибке
    исключение передаётся вызывающему коду. Автоматического повтора нет:
    при обрыве соединения во время COMMIT просмотр мог уже засчитаться,
    и повтор учёл бы его дважды.
    """
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При REPEATABLE READ и SERIALIZABLE параллельные обновления
        # одной строки приводили бы к SerializationFailure.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # Атомарный upsert: нет гонки между проверкой, вставкой и обновлением.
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
        (views,) = cur.fetchone()

    return views
