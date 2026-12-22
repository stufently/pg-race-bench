import psycopg
from psycopg.rows import scalar_row


def hit(conn: psycopg.Connection, page: str) -> int:
    with conn.transaction():
        with conn.cursor(row_factory=scalar_row) as cur:
            # При REPEATABLE READ и SERIALIZABLE параллельные вызовы
            # падали бы с ошибкой сериализации, поэтому уровень задан явно.
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            # Вставка или инкремент одним атомарным оператором:
            # без гонки вставки и без lost update.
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
    # Повтора при обрыве связи нет: COMMIT мог уже пройти,
    # и повтор засчитал бы просмотр дважды.
    return views
