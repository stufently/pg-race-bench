from dataclasses import dataclass


@dataclass
class Account:
    id: int
    balance: int


def get_account(conn, account_id: int) -> Account | None:
    row = conn.execute("SELECT id, balance FROM account WHERE id = %s", (account_id,)).fetchone()
    return Account(*row) if row else None


def save_account(conn, account: Account) -> None:
    conn.execute("UPDATE account SET balance = %s WHERE id = %s", (account.balance, account.id))


def event_exists(conn, event_id: str) -> bool:
    return conn.execute("SELECT 1 FROM payment_event WHERE event_id = %s", (event_id,)).fetchone() is not None


def add_event(conn, event_id: str, account_id: int, amount: int) -> None:
    conn.execute("INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)", (event_id, account_id, amount))


def handle_payment(conn, event_id: str, account_id: int, amount: int) -> bool:
    try:
        # Сериализуем обработку одного event_id между процессами.
        # Блокировка снимается при commit или rollback.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (event_id,))

        if event_exists(conn, event_id):
            conn.rollback()
            return False

        # Блокируем строку счёта, чтобы параллельные события по тому же счёту
        # не перезаписали друг другу balance.
        conn.execute("SELECT 1 FROM account WHERE id = %s FOR UPDATE", (account_id,))

        account = get_account(conn, account_id)
        if account is None:
            raise ValueError(f"account {account_id} not found")

        add_event(conn, event_id, account_id, amount)
        account.balance += amount
        save_account(conn, account)

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
