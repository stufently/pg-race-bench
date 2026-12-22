import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    try:
        with conn.cursor() as cur:
            # При READ COMMITTED проверка после ожидания блокировки видит чужой commit
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            # Уникального ограничения нет, поэтому сериализуем обработку по event_id
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is not None:
                conn.rollback()
                return False

            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) "
                "VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )
            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
