from psycopg import Connection


def handle_payment(conn: Connection, event_id: str, account_id: int, amount: int) -> bool:
    with conn.transaction():
        with conn.cursor() as cur:
            # Сериализуем обработку одинакового event_id между параллельными соединениями.
            # Блокировка снимается автоматически при commit или rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # После получения блокировки видим уже закоммиченные вставки других транзакций.
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM payment_event WHERE event_id = %s)",
                (event_id,),
            )
            (already_processed,) = cur.fetchone()
            if already_processed:
                return False

            # Внешний ключ на account(id) гарантирует, что счёта не существует -> ошибка и rollback.
            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )
            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )

    return True
