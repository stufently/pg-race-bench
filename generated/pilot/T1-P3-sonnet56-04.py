import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # Блок сам делает COMMIT при успехе и ROLLBACK при любом исключении.
    with conn.transaction(), conn.cursor() as cur:
        # Не зависим от default_transaction_isolation: в READ COMMITTED
        # конкурирующий UPDATE ждёт блокировку строки и заново проверяет WHERE,
        # а не падает с ошибкой сериализации.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Проверка лимита и инкремент выполняются одним оператором,
        # поэтому lost update (check-then-act) невозможен.
        cur.execute(
            "UPDATE promo SET used = used + 1 "
            "WHERE code = %s AND used < max_uses",
            (code,),
        )
        if cur.rowcount == 0:
            return False

        cur.execute(
            "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
            (code, user_id),
        )

    # True возвращается только после успешного COMMIT.
    return True
