import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # conn.transaction() делает commit при успехе и rollback при любом исключении.
    with conn.transaction():
        # При REPEATABLE READ и SERIALIZABLE конкурентные активации падали бы
        # с ошибкой сериализации, поэтому уровень изоляции задаётся явно.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Проверка лимита и увеличение счётчика выполняются одним оператором.
        # UPDATE блокирует строку, а после ожидания блокировки PostgreSQL
        # перепроверяет условие на новой версии строки, поэтому lost update
        # и превышение лимита невозможны.
        cur = conn.execute(
            "UPDATE promo SET used = used + 1 "
            "WHERE code = %s AND used < max_uses",
            (code,),
        )
        if cur.rowcount != 1:
            return False

        conn.execute(
            "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
            (code, user_id),
        )

    # True возвращается только после успешного commit.
    return True
