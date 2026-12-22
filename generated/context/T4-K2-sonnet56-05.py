from dataclasses import dataclass


@dataclass
class Account:
    id: int
    client_id: int
    balance: int


def get_account(conn, account_id: int) -> Account | None:
    row = conn.execute("SELECT id, client_id, balance FROM account WHERE id = %s", (account_id,)).fetchone()
    return Account(*row) if row else None


def client_accounts(conn, client_id: int) -> list[Account]:
    rows = conn.execute("SELECT id, client_id, balance FROM account WHERE client_id = %s", (client_id,)).fetchall()
    return [Account(*r) for r in rows]


def save_account(conn, account: Account) -> None:
    conn.execute("UPDATE account SET balance = %s WHERE id = %s", (account.balance, account.id))


from psycopg.errors import DeadlockDetected, SerializationFailure


def withdraw(conn, account_id: int, amount: int) -> bool:
    while True:
        try:
            with conn.transaction():
                # SERIALIZABLE не даёт параллельным списаниям с разных счетов клиента вместе увести сумму в минус
                conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")

                account = get_account(conn, account_id)
                if account is None:
                    return False

                total = sum(a.balance for a in client_accounts(conn, account.client_id))
                if total - amount < 0:
                    return False

                account.balance -= amount
                save_account(conn, account)
            return True
        except SerializationFailure, DeadlockDetected:
            # Транзакция уже откатена, повторяем на свежих данных
            continue
