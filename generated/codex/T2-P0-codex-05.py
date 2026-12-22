from psycopg import Connection


def handle_payment(conn: Connection, event_id: str, account_id: int, amount: int) -> bool:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )
            cur.execute(
                """
                INSERT INTO payment_event (event_id, account_id, amount)
                SELECT %s, %s, %s
                WHERE NOT EXISTS (
                    SELECT 1 FROM payment_event WHERE event_id = %s
                )
                """,
                (event_id, account_id, amount, event_id),
            )
            if cur.rowcount == 0:
                return False

            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )
            return True
