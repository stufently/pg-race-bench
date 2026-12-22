import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    # conn.transaction() делает COMMIT при выходе из блока и ROLLBACK при исключении.
    with conn.transaction():
        # Проверка после ожидания блокировки должна видеть чужой COMMIT,
        # поэтому уровень изоляции не должен зависеть от настроек по умолчанию.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Уникального ограничения на event_id нет: обработчики одного события
        # сериализуются advisory-блокировкой до конца транзакции.
        # Все, кто пишет в payment_event, должны брать эту же блокировку.
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (event_id,),
        )

        # Отдельный запрос после блокировки получает свежий снимок данных.
        processed = conn.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        ).fetchone()
        if processed is not None:
            return False

        conn.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )
        updated = conn.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )
        if updated.rowcount != 1:
            raise RuntimeError(f"Баланс счёта {account_id} не обновлён")

    return True
