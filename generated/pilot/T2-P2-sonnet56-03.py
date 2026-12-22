import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    # conn.transaction() делает COMMIT при выходе из блока и ROLLBACK при исключении
    with conn.transaction(), conn.cursor() as cur:
        # Проверка после блокировки должна видеть коммиты других процессов,
        # поэтому уровень изоляции не зависит от настроек соединения и сервера
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Уникального ограничения на event_id нет: обработку одного события
        # сериализует advisory-блокировка, которая держится до конца транзакции.
        # Все, кто пишет в payment_event, обязаны брать эту же блокировку
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (event_id,),
        )

        # Отдельный запрос после блокировки получает свежий снимок данных
        cur.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        )
        if cur.fetchone() is not None:
            return False

        cur.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )
        if cur.rowcount != 1:
            raise LookupError(f"account {account_id} not found")

        cur.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )

    return True
