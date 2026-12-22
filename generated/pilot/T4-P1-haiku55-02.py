import psycopg


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("amount must be positive")

    try:
        with conn.cursor() as cur:
            # Блокируем все счета клиента в фиксированном порядке (ORDER BY id),
            # чтобы параллельные списания по счетам одного клиента
            # сериализовались и не могли одновременно пройти проверку суммы.
            cur.execute(
                """
                SELECT id, balance
                FROM account
                WHERE client_id = (SELECT client_id FROM account WHERE id = %s)
                ORDER BY id
                FOR UPDATE
                """,
                (account_id,),
            )
            balances = {row_id: balance for row_id, balance in cur.fetchall()}

            # Если счёт не найден, сюда не попадаем: список будет пуст или
            # не содержит account_id.
            ok = (
                account_id in balances
                and sum(balances.values()) - amount >= 0
            )

            if ok:
                cur.execute(
                    "UPDATE account SET balance = balance - %s WHERE id = %s",
                    (amount, account_id),
                )

        if ok:
            conn.commit()
        else:
            conn.rollback()
        return ok

    except BaseException:
        conn.rollback()
        raise
