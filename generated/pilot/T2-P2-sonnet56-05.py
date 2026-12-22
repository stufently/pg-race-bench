import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """
    Начисляет amount на счёт ровно один раз для каждого event_id.

    Возвращает True, если событие обработано сейчас, и False, если оно уже было
    обработано. При ошибке транзакция откатывается, а исключение уходит наружу:
    вызов с теми же аргументами можно безопасно повторить, в том числе после
    обрыва соединения во время COMMIT.

    Гарантия действует, пока все, кто пишет в payment_event, берут ту же
    advisory-блокировку: уникального ограничения на event_id в схеме нет.
    """
    # conn.transaction() сам делает COMMIT при выходе и ROLLBACK при исключении.
    with conn.transaction(), conn.cursor() as cur:
        # Нужен именно READ COMMITTED: запрос после ожидания блокировки должен
        # видеть строки, закоммиченные её предыдущим владельцем.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Сериализует обработку одного event_id до конца транзакции.
        # Коллизия хешей приводит только к лишнему ожиданию.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
            (event_id,),
        )

        # Проверка обязана быть отдельным запросом после получения блокировки.
        cur.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        )
        if cur.fetchone() is not None:
            return False

        # Атомарный инкремент: параллельные платежи на один счёт не теряются.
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

    # Сюда попадаем только после успешного COMMIT.
    return True
