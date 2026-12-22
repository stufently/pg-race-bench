from psycopg import Connection


def handle_payment(conn: Connection, event_id: str, account_id: int, amount: int) -> bool:
    with conn.transaction():
        with conn.cursor() as cur:
            # Сериализуем обработку одного event_id между процессами.
            # Блокировка снимается при commit/rollback транзакции.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # Блокируем строку счёта. Порядок блокировок: сначала event, затем account,
            # поэтому взаимоблокировок между разными событиями не возникает.
            cur.execute(
                "SELECT 1 FROM account WHERE id = %s FOR UPDATE",
                (account_id,),
            )
            if cur.fetchone() is None:
                raise LookupError(f"account {account_id} not found")

            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM payment_event WHERE event_id = %s)",
                (event_id,),
            )
            if cur.fetchone()[0]:
                return False

            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )
            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )
    return True
