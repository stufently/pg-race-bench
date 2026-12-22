import psycopg
from psycopg.rows import scalar_row


def hit(conn: psycopg.Connection, page: str) -> int:
    with conn.transaction():
        with conn.cursor(row_factory=scalar_row) as cur:
            # На REPEATABLE READ и SERIALIZABLE параллельные вызовы
            # падали бы с ошибкой сериализации.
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
            views: int = cur.fetchone()

    # Значение возвращается только после успешного COMMIT.
    # При обрыве связи во время COMMIT исход неизвестен, поэтому повтора нет:
    # он мог бы засчитать один просмотр дважды.
    return views
