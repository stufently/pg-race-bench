import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При REPEATABLE READ и SERIALIZABLE параллельные вызовы падали бы
        # с ошибкой сериализации, поэтому уровень изоляции задаётся явно.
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
        (views,) = cur.fetchone()

    # Значение возвращается только после успешного COMMIT. Повторов нет:
    # при обрыве связи во время COMMIT повтор мог бы засчитать просмотр дважды.
    return views
