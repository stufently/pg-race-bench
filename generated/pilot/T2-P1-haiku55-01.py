import psycopg


def handle_payment(conn: psycopg.Connection, event_id: str, account_id: int, amount: int) -> bool:
    """
    Начисляет amount на счёт account_id по событию event_id ровно один раз.

    Возвращает True, если событие обработано впервые, и False, если оно уже обработано.
    Транзакцию завершает сама функция: commit при успехе, rollback при любой ошибке.
    """
    try:
        inserted = False
        with conn.cursor() as cur:
            # Сериализуем обработку одного event_id между конкурентными транзакциями.
            # Блокировка снимается автоматически при commit или rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # Под блокировкой проверяем, что событие ещё не обработано.
            # В READ COMMITTED уже закоммиченные вставки конкурентов видны этому запросу.
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is None:
                # Вставка идёт раньше обновления баланса: FK на account(id)
                # не даст записать событие для несуществующего счёта.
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
                inserted = True

        conn.commit()
        return inserted
    except BaseException:
        conn.rollback()
        raise
