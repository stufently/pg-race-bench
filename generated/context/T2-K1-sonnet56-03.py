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


# Внимание: refund() может нарушить то, что гарантирует эта функция:
# 1) он удаляет строку payment_event, поэтому повторная доставка после возврата начислит деньги снова;
# 2) он записывает баланс, вычисленный по ранее прочитанному значению, и может затереть параллельное начисление.
def handle_payment(conn, event_id: str, account_id: int, amount: int) -> bool:
    with conn.transaction():
        # Уникального ограничения на event_id нет: параллельные дубликаты сериализуются блокировкой до конца транзакции.
        # Рассчитано на уровень изоляции READ COMMITTED.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (event_id,))
        if conn.execute("SELECT 1 FROM payment_event WHERE event_id = %s", (event_id,)).fetchone():
            return False
        conn.execute("INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)", (event_id, account_id, amount))
        conn.execute("UPDATE account SET balance = balance + %s WHERE id = %s", (amount, account_id))
    return True
