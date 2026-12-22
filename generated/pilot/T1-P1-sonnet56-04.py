import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # PostgreSQL не хранит NUL в text, значит такого кода в базе быть не может.
    if "\x00" in code:
        return False

    # На соединении без начатой транзакции блок сам делает COMMIT при успехе
    # и ROLLBACK при любом исключении.
    with conn.transaction():
        # При REPEATABLE READ и SERIALIZABLE конкурентные активации падали бы
        # с ошибкой сериализации, поэтому уровень изоляции задаётся явно.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Проверка лимита и увеличение счётчика выполняются одним атомарным
        # UPDATE: он блокирует строку и после ожидания перепроверяет условие.
        cur = conn.execute(
            "UPDATE promo SET used = used + 1 WHERE code = %s AND used < max_uses",
            (code,),
        )
        redeemed = cur.rowcount == 1

        if redeemed:
            conn.execute(
                "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
                (code, user_id),
            )

    # Сюда попадаем только после успешного COMMIT.
    return redeemed
