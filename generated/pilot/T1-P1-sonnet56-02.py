import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # PostgreSQL text не может содержать NUL, значит такого кода в базе нет
    if "\x00" in code:
        return False

    # Commit при нормальном выходе из блока, rollback при любом исключении
    with conn.transaction():
        # В READ COMMITTED конкурентный UPDATE дождётся блокировки строки
        # и заново проверит used < max_uses на её актуальной версии.
        # Уровень задаётся явно, чтобы не зависеть от настроек соединения и сервера
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        cur = conn.execute(
            """
            UPDATE promo
               SET used = used + 1
             WHERE code = %s
               AND used < max_uses
            """,
            (code,),
        )
        if cur.rowcount != 1:
            return False

        conn.execute(
            "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
            (code, user_id),
        )

    # True возвращается только после успешного COMMIT
    return True
