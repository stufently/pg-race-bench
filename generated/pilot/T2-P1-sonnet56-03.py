import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """Начисляет платёж по event_id не более одного раза.

    Возвращает True, если событие обработано сейчас, и False, если оно уже
    было обработано. При ошибке транзакция откатывается, исключение уходит
    вызывающему коду, и событие можно безопасно доставить повторно.

    Уникального ограничения на event_id нет, поэтому защита от дублей держится
    на advisory-блокировке: любой другой код, пишущий в payment_event, обязан
    брать такую же блокировку.
    """
    with conn.transaction(), conn.cursor() as cur:
        # При REPEATABLE READ и выше снимок был бы взят до ожидания блокировки,
        # и мы не увидели бы только что закоммиченный дубль.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Сериализует обработку одного event_id до конца транзакции.
        # Коллизия хешей приведёт лишь к лишнему ожиданию.
        cur.execute(
            "SELECT pg_advisory_xact_lock("
            "hashtextextended('payment_event:' || %s::text, 0))",
            (event_id,),
        )

        # Отдельный запрос после блокировки получает свежий снимок.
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
            raise RuntimeError(f"Не удалось обновить баланс счёта {account_id}")

    return True
