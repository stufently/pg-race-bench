import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При REPEATABLE READ и SERIALIZABLE параллельные вызовы падали бы
        # с ошибкой сериализации, поэтому уровень изоляции задан явно.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # Атомарный upsert: без гонки вставки и потерянных обновлений.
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
            raise RuntimeError(f"Просмотр страницы {page!r} не засчитан")
    # Сюда попадаем только после успешного COMMIT.
    # Автоповтора нет намеренно: при обрыве связи во время COMMIT исход
    # неизвестен, и повтор мог бы засчитать просмотр дважды.
    return row[0]
