import psycopg
from psycopg.rows import scalar_row


def hit(conn: psycopg.Connection, page: str) -> int:
    with conn.transaction():
        with conn.cursor(row_factory=scalar_row) as cur:
            # При REPEATABLE READ и SERIALIZABLE параллельные обновления
            # одной строки приводили бы к ошибкам сериализации.
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            # Атомарный upsert: без гонок при создании и увеличении счётчика.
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
    # Значение возвращается только после успешного COMMIT. Повтора при обрыве
    # связи нет намеренно: COMMIT мог пройти, и просмотр засчитался бы дважды.
    return views
