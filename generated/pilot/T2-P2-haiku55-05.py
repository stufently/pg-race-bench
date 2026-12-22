import psycopg
from psycopg import Connection


def handle_payment(conn: Connection, event_id: str, account_id: int, amount: int) -> bool:
    # conn.transaction() коммитит блок при успешном выходе (в том числе при return)
    # и откатывает его при исключении.
    with conn.transaction():
        with conn.cursor() as cur:
            # Транзакционная блокировка на ключ event_id: параллельные процессы
            # с тем же событием ждут здесь, а не вставляют дубликат.
            # Снимается автоматически при commit/rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # После получения блокировки READ COMMITTED видит уже закоммиченные
            # вставки предыдущих обработчиков этого же события.
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is not None:
                return False

            # Если account_id не существует, FK-ограничение вызовет исключение,
            # и транзакция откатится.
            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) "
                "VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )
            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )

    return True
