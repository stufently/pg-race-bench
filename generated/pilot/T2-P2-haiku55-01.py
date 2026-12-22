import psycopg
from psycopg import Connection


def handle_payment(conn: Connection, event_id: str, account_id: int, amount: int) -> bool:
    try:
        with conn.cursor() as cur:
            # Сериализуем обработку одного event_id между процессами.
            # Блокировка снимается автоматически при commit/rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # После получения блокировки проверка видит все зафиксированные
            # вставки конкурентных транзакций (READ COMMITTED, новый снимок на statement).
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is not None:
                conn.commit()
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

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
