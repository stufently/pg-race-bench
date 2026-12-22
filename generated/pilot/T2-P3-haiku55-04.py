import psycopg


def handle_payment(conn: psycopg.Connection, event_id: str, account_id: int, amount: int) -> bool:
    try:
        with conn.cursor() as cur:
            # Транзакционная advisory-блокировка на event_id: параллельные процессы
            # с тем же событием ждут здесь и снимается она при commit/rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # После снятия блокировки READ COMMITTED видит уже закоммиченные вставки.
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM payment_event WHERE event_id = %s)",
                (event_id,),
            )
            (already_processed,) = cur.fetchone()
            if already_processed:
                conn.commit()
                return False

            # Отсутствие счёта приведёт к ForeignKeyViolation на вставке.
            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )
            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )
            if cur.rowcount != 1:
                raise LookupError(f"account {account_id} not found")

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
