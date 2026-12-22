import psycopg


def handle_payment(conn: psycopg.Connection, event_id: str, account_id: int, amount: int) -> bool:
    """
    Идемпотентно начисляет amount на счёт account_id по событию event_id.

    Возвращает True, если событие обработано впервые (деньги начислены),
    False, если event_id уже был обработан ранее (ничего не изменено).
    Транзакцию завершает сама функция: commit при успехе, rollback при любой ошибке.

    Порядок блокировок фиксирован (сначала событие, затем счёт), поэтому взаимных
    блокировок между конкурентными вызовами не возникает.
    """
    try:
        with conn.cursor() as cur:
            # Сериализуем обработку одного event_id между конкурентными транзакциями.
            # Ограничений UNIQUE по схеме нет, поэтому проверка и вставка защищаются
            # блокировкой. Она снимается автоматически при commit/rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # После получения блокировки видны все закоммиченные обработки этого event_id.
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is not None:
                conn.commit()
                return False

            # Блокируем строку счёта, чтобы не допустить гонки при обновлении баланса
            # и гарантировать существование счёта до вставки события.
            cur.execute(
                "SELECT 1 FROM account WHERE id = %s FOR UPDATE",
                (account_id,),
            )
            if cur.fetchone() is None:
                raise LookupError(f"account {account_id} not found")

            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)",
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
