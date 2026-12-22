import psycopg

# Отделяет ключи этой блокировки от других advisory-блокировок в той же базе.
_LOCK_SEED = 0x7061796D656E74


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    # conn.transaction() делает COMMIT при выходе из блока и ROLLBACK при исключении.
    with conn.transaction(), conn.cursor() as cur:
        # Нужен именно READ COMMITTED: проверка после ожидания блокировки
        # должна видеть строку, закоммиченную другим процессом.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Уникального ограничения на event_id нет, поэтому обработчики одного
        # события сериализуются блокировкой до конца транзакции.
        # Все, кто пишет в payment_event, должны брать эту же блокировку.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, %s::bigint))",
            (event_id, _LOCK_SEED),
        )

        # Отдельный запрос после блокировки, чтобы получить свежий снимок.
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
            raise RuntimeError(f"account {account_id}: баланс не обновлён")

    return True
