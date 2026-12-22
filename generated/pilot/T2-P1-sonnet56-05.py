import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """Начисляет платёж по событию не более одного раза на каждый event_id.

    Возвращает True, если платёж начислен этим вызовом, и False, если событие
    уже было обработано. При исключении вызов можно безопасно повторить
    (на новом соединении, если прежнее разорвано).

    Уникального ограничения на event_id нет, поэтому гарантия действует,
    только если все записи в payment_event идут через эту блокировку.
    """
    with conn.transaction():
        # Проверка ниже должна видеть всё, что закоммичено до получения
        # блокировки, даже если у соединения задан более строгий уровень.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Сериализует обработку одного event_id до конца транзакции.
        # Коллизия хешей приведёт лишь к лишнему ожиданию.
        conn.execute(
            "SELECT pg_advisory_xact_lock("
            "hashtextextended('handle_payment:' || %s::text, 0))",
            (event_id,),
        )

        # Отдельный запрос после блокировки: ему нужен свежий снимок данных.
        duplicate = conn.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        ).fetchone()
        if duplicate is not None:
            return False

        # Несуществующий account_id вызовет ForeignKeyViolation и откат.
        conn.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )
        conn.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )

    return True
