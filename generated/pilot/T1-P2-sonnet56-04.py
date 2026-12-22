import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # PostgreSQL не хранит NUL в text, поэтому такого кода заведомо нет
    if "\x00" in code:
        return False

    # transaction() делает commit при выходе и rollback при любом исключении
    with conn.transaction():
        # На REPEATABLE READ и SERIALIZABLE конкурентные активации
        # падали бы с SerializationFailure
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # UPDATE блокирует строку кода. Параллельные вызовы ждут и заново
        # проверяют used < max_uses на свежей версии строки, поэтому лимит
        # не может быть превышен. INSERT выполняется, только если UPDATE прошёл.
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

    # Сюда попадаем только после успешного commit
    return redeemed
