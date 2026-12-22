import psycopg


def handle_payment(conn: psycopg.Connection, event_id: str, account_id: int, amount: int) -> bool:
    """
    Начисляет amount на счёт account_id ровно один раз для данного event_id.

    Возвращает True, если событие обработано впервые, и False, если оно уже обработано.
    Транзакция завершается внутри функции (commit или rollback).

    Идемпотентность обеспечивается транзакционной advisory-блокировкой по event_id:
    параллельные вызовы с одним event_id сериализуются, и второй видит результат
    первого после его коммита. Схему менять не требуется.
    """
    try:
        with conn.cursor() as cur:
            # Блокировка на время транзакции, ключ — хеш event_id.
            # Коллизии разных event_id лишь сериализуют их обработку, на корректность не влияют.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # Под блокировкой READ COMMITTED видит все закоммиченные вставки предыдущих вызовов.
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is not None:
                conn.commit()
                return False

            # Вставка проверяет существование account через внешний ключ;
            # если счёта нет, будет выброшено psycopg.errors.ForeignKeyViolation.
            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)",
                (event_id, account_id, amount),
            )
            cur.execute(
                "UPDATE account SET balance = balance + %s WHERE id = %s",
                (amount, account_id),
            )

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
