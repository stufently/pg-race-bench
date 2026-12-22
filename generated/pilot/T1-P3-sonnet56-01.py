import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    # PostgreSQL не хранит NUL в text, поэтому такого кода не может существовать
    if "\x00" in code:
        return False

    try:
        with conn.cursor() as cur:
            # На REPEATABLE READ и SERIALIZABLE конкурентные вызовы падали бы
            # с ошибкой сериализации, поэтому уровень задаётся явно
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

            # Проверка лимита и увеличение счётчика выполняются одним оператором:
            # конкурирующий UPDATE ждёт блокировку строки и после этого
            # перепроверяет WHERE на её новой версии
            cur.execute(
                """
                UPDATE promo
                   SET used = used + 1
                 WHERE code = %s
                   AND used < max_uses
                """,
                (code,),
            )
            redeemed = cur.rowcount == 1

            if redeemed:
                cur.execute(
                    "INSERT INTO promo_use (code, user_id) VALUES (%s, %s)",
                    (code, user_id),
                )

        if redeemed:
            conn.commit()
        else:
            conn.rollback()
    except BaseException:
        # Ошибка отката (например, при обрыве соединения)
        # не должна заслонять исходное исключение
        try:
            conn.rollback()
        except psycopg.Error:
            pass
        raise

    return redeemed
