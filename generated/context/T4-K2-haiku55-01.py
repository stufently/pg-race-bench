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

        # Блокируем все счета клиента в фиксированном порядке (по id), чтобы
        # параллельные списания по разным счетам одного клиента не нарушили
        # инвариант суммы и не образовали взаимоблокировок.
        conn.execute(
            "SELECT id FROM account WHERE client_id = %s ORDER BY id FOR UPDATE",
            (account.client_id,),
        )

        accounts = client_accounts(conn, account.client_id)
        target = next((a for a in accounts if a.id == account_id), None)
        if target is None:
            conn.rollback()
            return False

        total = sum(a.balance for a in accounts)
        if total - amount < 0:
            conn.rollback()
            return False

        target.balance -= amount
        save_account(conn, target)
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
