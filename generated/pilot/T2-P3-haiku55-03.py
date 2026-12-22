import psycopg


def handle_payment(conn: psycopg.Connection, event_id: str, account_id: int, amount: int) -> bool:
    try:
        with conn.cursor() as cur:
            # Сериализуем обработку одного event_id между процессами.
            # Блокировка снимается при commit/rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
                (event_id,),
            )

            # После получения блокировки предыдущий обработчик уже закоммитил свои данные,
            # поэтому проверка видит актуальное состояние (READ COMMITTED).
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM payment_event WHERE event_id = %s)",
                (event_id,),
            )
            (already_processed,) = cur.fetchone()
            if already_processed:
                conn.commit()
                return False

            # Сначала блокируем и меняем строку счёта, затем вставляем событие.
            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )
            if cur.rowcount != 1:
                raise LookupError(f"account {account_id} not found")

            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )

        conn.commit()
        return True
    except BaseException:
        try:
            conn.rollback()
        except psycopg.Error:
            pass
        raise
