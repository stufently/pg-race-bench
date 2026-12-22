import psycopg
from psycopg.rows import tuple_row


def hit(conn: psycopg.Connection, page: str) -> int:
    # Один атомарный upsert: нет ни гонки вставки, ни lost update.
    # READ COMMITTED исключает ошибки сериализации при конкуренции за строку,
    # даже если по умолчанию для соединения задан более строгий уровень.
    # Ошибки не повторяются: при обрыве связи во время COMMIT исход неизвестен,
    # и повтор мог бы засчитать просмотр дважды.
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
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
            # Возможно, если триггер или политика подавили запись.
            raise RuntimeError(f"просмотр страницы {page!r} не засчитан")

    # Значение возвращается только после успешного COMMIT.
    return row[0]
