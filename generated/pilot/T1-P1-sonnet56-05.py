import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # PostgreSQL не хранит NUL в text, поэтому такого кода заведомо нет
    if "\x00" in code:
        return False

    # commit при нормальном выходе из блока, rollback при любом исключении
    with conn.transaction():
        # При READ COMMITTED конкурентный UPDATE дождётся блокировки строки
        # и заново проверит условие на её актуальной версии.
        # Уровень задаётся явно, чтобы не зависеть от настроек соединения и сервера.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Проверка лимита и увеличение счётчика выполняются атомарно
        cur = conn.execute(
            "UPDATE promo SET used = used + 1 WHERE code = %s AND used < max_uses",
            (code,),
        )
        if cur.rowcount != 1:
            return False

        conn.execute(
            "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
            (code, user_id),
        )

    # True возвращается только после успешного commit
    return True
