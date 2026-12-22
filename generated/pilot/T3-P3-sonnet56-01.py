import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    При исключении вызывающий код не должен слепо повторять вызов: если связь
    оборвалась во время COMMIT, просмотр мог уже сохраниться.
    """
    # Блок transaction() делает COMMIT при успехе и ROLLBACK при исключении.
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При REPEATABLE READ и SERIALIZABLE конкурентные вызовы получали бы
        # ошибки сериализации, поэтому уровень изоляции задаётся явно.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Один атомарный оператор исключает и гонку вставки, и lost update:
        # при конфликте строка блокируется и увеличивается её актуальная версия.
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
