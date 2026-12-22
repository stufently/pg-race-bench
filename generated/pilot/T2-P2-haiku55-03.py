import psycopg


def handle_payment(conn: psycopg.Connection, event_id: str, account_id: int, amount: int) -> bool:
    """
    Идемпотентно начисляет amount на счёт account_id по событию event_id.

    Возвращает True, если событие обработано впервые и деньги начислены.
    Возвращает False, если событие уже было обработано ранее (ничего не меняется).
    При любой ошибке транзакция откатывается и исключение пробрасывается дальше.

    Гарантия: одно и то же event_id начисляется ровно один раз, даже при
    параллельных вызовах из нескольких процессов. Для этого все обработчики
    одного event_id сериализуются транзакционной advisory-блокировкой,
    которая снимается автоматически при commit или rollback.
    """
    try:
        with conn.cursor() as cur:
            # Сериализуем обработку одного event_id между процессами.
            # Коллизии хешей приводят только к лишней сериализации, но не к ошибкам.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # После получения блокировки уже зафиксированные вставки видны
            # (READ COMMITTED берёт новый снимок на каждый оператор).
            cur.execute(
                "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
                (event_id,),
            )
            if cur.fetchone() is not None:
                conn.commit()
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
                raise LookupError(f"account {account_id} not found")

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
