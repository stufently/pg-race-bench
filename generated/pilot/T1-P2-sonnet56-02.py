import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    with conn.transaction():
        # Уровень изоляции задаётся явно: при READ COMMITTED конкурирующий UPDATE
        # ждёт блокировку строки и заново проверяет used < max_uses.
        # При более строгих уровнях вместо этого возникали бы ошибки сериализации.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        cur = conn.execute(
            """
            WITH claimed AS (
                UPDATE promo
                   SET used = used + 1
                 WHERE code = %s
                   AND used < max_uses
             RETURNING code
            )
            INSERT INTO promo_use (code, user_id)
            SELECT code, %s
              FROM claimed
            """,
            (code, user_id),
        )
        redeemed = cur.rowcount == 1

    # True возвращается только после успешного COMMIT.
    return redeemed
