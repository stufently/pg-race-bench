import psycopg

# Пространство имён для advisory-блокировок этой функции (seed хеша).
_EVENT_LOCK_SEED = 0x7061796D656E74


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    # conn.transaction() делает COMMIT при выходе из блока и ROLLBACK при исключении.
    with conn.transaction(), conn.cursor() as cur:
        # При REPEATABLE READ и выше снимок был бы взят до получения блокировки,
        # и проверка могла бы не увидеть уже закоммиченное событие.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Уникального ограничения на event_id нет, поэтому обработчики одного
        # события выстраиваются в очередь. Блокировка снимается при завершении
        # транзакции. Коллизия хешей приведёт только к лишнему ожиданию.
        # Гарантия действует, пока все записи в payment_event идут через эту блокировку.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, %s))",
            (event_id, _EVENT_LOCK_SEED),
        )

        cur.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        )
        if cur.fetchone() is not None:
            return False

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
            raise RuntimeError(f"account {account_id}: balance was not updated")

    return True
