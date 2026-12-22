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
    with conn.transaction():
        # Каждый запрос после ожидания блокировки должен видеть уже закоммиченные данные
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        # Порядок всегда один (событие, затем счёт), поэтому взаимных блокировок нет
        conn.execute("SELECT pg_advisory_xact_lock(1, hashtext(%s))", (event_id,))

        if event_exists(conn, event_id):
            return False

        # Защищает от потери обновления при разных событиях по одному счёту
        conn.execute("SELECT pg_advisory_xact_lock(2, hashtext(%s))", (str(account_id),))

        account = get_account(conn, account_id)
        if account is None:
            raise LookupError(f"account {account_id} not found")

        add_event(conn, event_id, account_id, amount)
        account.balance += amount
        save_account(conn, account)

    return True
