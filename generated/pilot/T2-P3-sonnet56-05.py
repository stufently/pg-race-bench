import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """Начисляет платёж ровно один раз на каждый event_id.

    Уникального ограничения в схеме нет, поэтому защита от дублей держится на
    advisory-блокировке: все, кто пишет в payment_event, обязаны брать ту же
    блокировку (или вызывать эту функцию).

    При исключении транзакция откатывается. Если ошибка возникла на COMMIT
    (например, оборвалась связь), исход неизвестен, но повторный вызов с тем же
    event_id безопасен.
    """
    # Вне начатой транзакции блок сам делает COMMIT или ROLLBACK.
    with conn.transaction(), conn.cursor() as cur:
        # Проверка после ожидания блокировки должна видеть коммит конкурента.
        # В REPEATABLE READ и SERIALIZABLE снимок оказался бы устаревшим.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Сериализует обработку одного event_id до конца транзакции.
        # Коллизия хешей приводит только к лишнему ожиданию.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
            (event_id,),
        )

        # Отдельный запрос после блокировки, чтобы получить свежий снимок.
        cur.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        )
        if cur.fetchone() is not None:
            return False

        # Атомарный инкремент: разные события одного счёта не теряют обновления.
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

    return True
