def refund(conn, event_id: str) -> bool:
    row = conn.execute("SELECT account_id, amount FROM payment_event WHERE event_id = %s", (event_id,)).fetchone()
    if row is None:
        return False
    balance = conn.execute("SELECT balance FROM account WHERE id = %s", (row[0],)).fetchone()[0]
    conn.execute("DELETE FROM payment_event WHERE event_id = %s", (event_id,))
    conn.execute("UPDATE account SET balance = %s WHERE id = %s", (balance - row[1], row[0]))
    conn.commit()
    return True


def open_account(conn, account_id: int) -> bool:
    if conn.execute("SELECT 1 FROM account WHERE id = %s", (account_id,)).fetchone():
        return False
    conn.execute("INSERT INTO account (id, balance) VALUES (%s, 0)", (account_id,))
    conn.commit()
    return True


def handle_payment(conn, event_id: str, account_id: int, amount: int) -> bool:
    # ВНИМАНИЕ: refund может затереть это начисление, так как пишет в balance ранее прочитанное значение.
    # Кроме того, он удаляет payment_event, и повторная доставка после возврата снова начислит деньги.
    try:
        # Уникального ограничения на event_id нет, поэтому дубли сериализуем блокировкой до конца транзакции.
        # Рассчитано на READ COMMITTED: SELECT после ожидания видит коммит предыдущего владельца.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (event_id,))
        if conn.execute("SELECT 1 FROM payment_event WHERE event_id = %s", (event_id,)).fetchone():
            conn.rollback()
            return False
        conn.execute("INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)", (event_id, account_id, amount))
        conn.execute("UPDATE account SET balance = balance + %s WHERE id = %s", (amount, account_id))
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
