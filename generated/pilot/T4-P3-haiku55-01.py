import random
import time

import psycopg
from psycopg import errors as pg_errors

_MAX_ATTEMPTS = 20


def withdraw(conn: psycopg.Connection, account_id: int, amount: int) -> bool:
    if amount <= 0:
        return False

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
                cur.execute(
                    "SELECT id, balance FROM account "
                    "WHERE client_id = (SELECT client_id FROM account WHERE id = %s)",
                    (account_id,),
                )
                balances = {row_id: balance for row_id, balance in cur.fetchall()}

                if account_id not in balances:
                    conn.rollback()
                    return False

                total = sum(balances.values())
                if total - amount < 0:
                    conn.rollback()
                    return False

                cur.execute(
                    "UPDATE account SET balance = balance - %s WHERE id = %s",
                    (amount, account_id),
                )
            conn.commit()
            return True

        except (pg_errors.SerializationFailure, pg_errors.DeadlockDetected):
            conn.rollback()
            if attempt == _MAX_ATTEMPTS:
                raise
            time.sleep(random.uniform(0, 0.005 * attempt))

        except BaseException:
            conn.rollback()
            raise

    raise RuntimeError("unreachable")
