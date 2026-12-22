from psycopg import Connection


def handle_payment(conn: Connection, event_id: str, account_id: int, amount: int) -> bool:
    """
    Начисляет amount на счёт account_id ровно один раз для данного event_id.

    Возвращает True, если событие обработано впервые (баланс начислен),
    и False, если событие уже обработано ранее (данные не изменяются).
    При любой ошибке транзакция откатывается и исключение пробрасывается.
    """
    with conn.transaction():
        with conn.cursor() as cur:
            # Сериализуем обработку одного event_id между конкурентными транзакциями.
            # Блокировка снимается автоматически при commit или rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # Под блокировкой проверяем, не обработано ли событие ранее.
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is not None:
                return False

            # Внешний ключ payment_event.account_id -> account.id гарантирует,
            # что счёт существует; иначе будет IntegrityError и откат.
            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) "
                "VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )

            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )
            if cur.rowcount != 1:
                raise LookupError(f"account {account_id} not found")

    return True
