import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    # Уникального ключа на event_id нет, поэтому идемпотентность держится на
    # advisory-блокировке: все, кто пишет в payment_event, обязаны брать её так же.
    with conn.transaction():
        # При REPEATABLE READ и выше снимок был бы сделан до ожидания блокировки,
        # и проверка не увидела бы событие, закоммиченное другим процессом.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокировка снимается при commit/rollback. Коллизия хешей приводит
        # только к лишнему ожиданию, но не влияет на результат.
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
            (event_id,),
        )

        # Отдельный запрос после блокировки получает свежий снимок.
        duplicate = conn.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        ).fetchone()
        if duplicate is not None:
            return False

        # Атомарный инкремент: параллельные платежи на один счёт не теряются.
        updated = conn.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )
        if updated.rowcount != 1:
            raise ValueError(f"account {account_id} not found")

        conn.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )

    return True
