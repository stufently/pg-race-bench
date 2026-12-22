import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # PostgreSQL не хранит NUL в text, поэтому такого кода заведомо нет
    if "\x00" in code:
        return False

    # commit при успешном выходе из блока, rollback при любом исключении
    with conn.transaction():
        # При REPEATABLE READ и SERIALIZABLE конкурентные активации
        # завершались бы ошибками сериализации
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # UPDATE блокирует строку кода и после ожидания блокировки
        # заново проверяет used < max_uses, поэтому лимит не превышается
        cur = conn.execute(
            """
            WITH claimed AS (
                UPDATE promo
                SET used = used + 1
                WHERE code = %s AND used < max_uses
                RETURNING code
            )
            INSERT INTO promo_use (code, user_id)
            SELECT code, %s FROM claimed
            """,
            (code, user_id),
        )
        redeemed = cur.rowcount == 1

    return redeemed
