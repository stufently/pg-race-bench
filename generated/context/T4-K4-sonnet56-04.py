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


def withdraw(conn, account_id: int, amount: int) -> bool:
    with conn.transaction():
        # При READ COMMITTED чтения после получения блокировки видят изменения предыдущего владельца
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        account = get_account(conn, account_id)
        if account is None:
            return False

        # Все списания одного клиента выполняются по очереди, блокировка снимается с концом транзакции
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (account.client_id,))

        accounts = {a.id: a for a in client_accounts(conn, account.client_id)}
        account = accounts.get(account_id)
        if account is None or sum(a.balance for a in accounts.values()) < amount:
            return False

        account.balance -= amount
        save_account(conn, account)
        return True
