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
    try:
        account = get_account(conn, account_id)
        if account is None:
            conn.rollback()
            return False

        # Сериализуем списания по клиенту на время транзакции.
        # client_id не меняется, поэтому блокировку можно брать по нему.
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (account.client_id,))

        # Перечитываем данные уже под блокировкой: в READ COMMITTED
        # каждый запрос видит все закоммиченные изменения.
        account = get_account(conn, account_id)
        if account is None:
            conn.rollback()
            return False

        total = sum(a.balance for a in client_accounts(conn, account.client_id))
        if total - amount < 0:
            conn.rollback()
            return False

        account.balance -= amount
        save_account(conn, account)
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
