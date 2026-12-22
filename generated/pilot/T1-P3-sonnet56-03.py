import psycopg


def redeem(conn: psycopg.Connection, code: str, user_id: int) -> bool:
    """
    Активирует промокод. Транзакция завершается внутри функции.

    Возвращает False, если кода нет или лимит исчерпан.
    Ошибки БД пробрасываются вызывающему после отката. Если соединение
    оборвалось во время COMMIT, исход неизвестен, и слепой повтор может
    активировать код второй раз.
    """
    with conn.transaction():
        # При REPEATABLE READ и SERIALIZABLE конкурентные вызовы получали бы
        # SerializationFailure, поэтому уровень изоляции задаётся явно.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Проверка лимита и увеличение счётчика выполняются одним оператором.
        # UPDATE блокирует строку, а конкуренты после её освобождения
        # перепроверяют WHERE на новой версии, поэтому lost update невозможен.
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

    # Сюда попадаем только после успешного COMMIT.
    return True
