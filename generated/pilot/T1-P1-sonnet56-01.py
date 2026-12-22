import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # PostgreSQL не хранит NUL в text, поэтому такого кода заведомо нет.
    if "\x00" in code:
        return False

    # Блок сам делает commit при успехе и rollback при любом исключении.
    with conn.transaction():
        # При READ COMMITTED конкурирующий UPDATE ждёт блокировку строки и заново
        # проверяет used < max_uses, поэтому лимит не превышается и нет
        # ошибок сериализации из-за одновременного обновления.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        cur = conn.execute(
            """
            WITH redeemed AS (
                UPDATE promo
                   SET used = used + 1
                 WHERE code = %s
                   AND used < max_uses
             RETURNING code
            )
            INSERT INTO promo_use (code, user_id)
            SELECT code, %s::bigint
              FROM redeemed
            """,
            (code, user_id),
        )
        redeemed = cur.rowcount == 1

    return redeemed
