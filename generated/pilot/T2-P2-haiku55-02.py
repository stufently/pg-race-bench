import psycopg


def handle_payment(
    conn: psycopg.Connection,
    event_id: str,
    account_id: int,
    amount: int,
) -> bool:
    """
    Начисляет amount на счёт account_id ровно один раз для каждого event_id.

    Возвращает True, если событие новое и деньги начислены,
    False, если событие уже обработано (изменений нет).
    Транзакция завершается внутри функции (commit или rollback).
    """
    try:
        with conn.cursor() as cur:
            # Транзакционная блокировка по event_id: параллельные обработчики
            # одного и того же события выстраиваются в очередь. Блокировка
            # снимается при commit/rollback.
            cur.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (event_id,),
            )

            # Под блокировкой проверяем наличие события. Каждый оператор в
            # READ COMMITTED видит все зафиксированные к этому моменту строки,
            # включая те, что записал предыдущий владелец блокировки.
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM payment_event WHERE event_id = %s)",
                (event_id,),
            )
            (already_processed,) = cur.fetchone()
            if already_processed:
                conn.commit()
                return False

            # FK на account гарантирует существование счёта: при его отсутствии
            # вставка упадёт с ForeignKeyViolation и транзакция откатится.
            cur.execute(
                "INSERT INTO payment_event (event_id, account_id, amount) "
                "VALUES (%s, %s, %s)",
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
