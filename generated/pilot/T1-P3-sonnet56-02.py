import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # Внешний блок транзакции: COMMIT при выходе, ROLLBACK при любом исключении.
    with conn.transaction():
        # Уровень задаётся явно: при REPEATABLE READ / SERIALIZABLE по умолчанию
        # конкурентные активации падали бы с ошибками сериализации.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Проверка лимита и инкремент выполняются одним атомарным UPDATE.
        # Конкурирующие транзакции ждут блокировку строки и после этого
        # перепроверяют условие на её актуальной версии.
        cur = conn.execute(
            "UPDATE promo SET used = used + 1 WHERE code = %s AND used < max_uses",
            (code,),
        )
        if cur.rowcount == 0:
            return False

        conn.execute(
            "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
            (code, user_id),
        )

    # True возвращается только после успешного COMMIT.
    return True
