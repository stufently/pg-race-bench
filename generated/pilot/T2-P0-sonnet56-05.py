import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    with conn.transaction():
        # После ожидания блокировки следующий SELECT должен видеть чужой commit
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Уникального ограничения на event_id нет, поэтому обработку
        # одного события сериализуем блокировкой до конца транзакции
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
