def handle_payment(conn, event_id, account_id, amount):
    with conn.transaction():
        if conn.execute("INSERT INTO payment_event(event_id,account_id,amount) SELECT %s,%s,%s WHERE NOT EXISTS (SELECT 1 FROM payment_event WHERE event_id=%s)", (event_id, account_id, amount, event_id)).rowcount == 0: return False
        conn.execute("UPDATE account SET balance=balance+%s WHERE id=%s", (amount, account_id))
        return True
