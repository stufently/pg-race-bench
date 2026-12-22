import psycopg

# Пространство имён advisory-блокировок для платёжных событий.
_EVENT_LOCK_SEED = 0x5041594D


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    # Уникального ключа на event_id нет, поэтому "проверить и вставить"
    # защищено advisory-блокировкой до конца транзакции. Любой другой код,
    # пишущий в payment_event, обязан брать ту же блокировку.
    with conn.transaction(), conn.cursor() as cur:
        # При REPEATABLE READ и SERIALIZABLE снимок был бы взят до ожидания
        # блокировки, и проверка не увидела бы чужой коммит.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # Коллизия хешей приведёт лишь к лишнему ожиданию.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, %s::bigint))",
            (event_id, _EVENT_LOCK_SEED),
        )
        # Отдельный запрос после блокировки получает свежий снимок.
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
            # Исключение откатывает и вставку события.
            raise RuntimeError(f"account {account_id}: balance was not updated")

    return True
