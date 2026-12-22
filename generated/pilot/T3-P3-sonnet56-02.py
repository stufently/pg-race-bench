import psycopg
from psycopg.rows import scalar_row


def hit(conn: psycopg.Connection, page: str) -> int:
    """Засчитывает один просмотр страницы и возвращает новое значение счётчика.

    Возврат означает, что транзакция закоммичена. При исключении вызов нельзя
    повторять вслепую: если соединение оборвалось во время COMMIT, просмотр
    мог уже быть засчитан.
    """
    with conn.transaction(), conn.cursor(row_factory=scalar_row) as cur:
        # При более строгом уровне изоляции (default_transaction_isolation,
        # conn.isolation_level) конкурентные вызовы падали бы
        # с SerializationFailure.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # Атомарный upsert: нет ни гонки вставки, ни lost update.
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
        views: int = cur.fetchone()

    return views
