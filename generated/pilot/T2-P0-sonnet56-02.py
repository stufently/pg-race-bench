import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    # conn.transaction() делает commit при выходе и rollback при исключении
    with conn.transaction():
        # Нужен новый снимок на каждый запрос, чтобы после ожидания блокировки
        # видеть строку, закоммиченную параллельным обработчиком
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Уникального ограничения нет, поэтому обработку одного event_id
        # сериализуем advisory-блокировкой до конца транзакции
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (event_id,),
        )

        processed = conn.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        ).fetchone()
        if processed is not None:
            return False

        conn.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )
        conn.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )

    return True
