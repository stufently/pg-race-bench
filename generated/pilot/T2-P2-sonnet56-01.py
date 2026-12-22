import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """Начисляет платёж по event_id ровно один раз.

    Возвращает True для нового события и False для уже обработанного.
    При ошибке транзакция откатывается, исключение передаётся вызывающему коду.

    Уникального ограничения на event_id нет, поэтому гарантия действует,
    только если все записи в payment_event идут через эту функцию.
    """
    with conn.transaction(), conn.cursor() as cur:
        # SELECT после ожидания блокировки должен видеть коммит конкурента,
        # поэтому не полагаемся на уровень изоляции по умолчанию.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Сериализует обработку одного event_id до конца транзакции.
        # Коллизия хешей приведёт только к лишнему ожиданию.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
            (event_id,),
        )

        # Отдельным запросом после блокировки, чтобы получить свежий снимок.
        cur.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        )
        if cur.fetchone() is not None:
            return False

        # Несуществующий account_id вызовет ForeignKeyViolation.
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
            raise RuntimeError(f"Баланс счёта {account_id} не обновлён")

    # Сюда попадаем только после успешного COMMIT.
    return True
