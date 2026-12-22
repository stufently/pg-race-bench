import hashlib

import psycopg


def _event_lock_key(event_id: str) -> int:
    digest = hashlib.blake2b(event_id.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big", signed=True)


def handle_payment(conn: psycopg.Connection, event_id: str, account_id: int, amount: int) -> bool:
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (_event_lock_key(event_id),))

            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM payment_event WHERE event_id = %s)",
                (event_id,),
            )
            already_processed = cur.fetchone()[0]

            if not already_processed:
                cur.execute(
                    "INSERT INTO payment_event (event_id, account_id, amount) VALUES (%s, %s, %s)",
                    (event_id, account_id, amount),
                )
                cur.execute(
                    "UPDATE account SET balance = balance + %s WHERE id = %s",
                    (amount, account_id),
                )

        conn.commit()
        return not already_processed
    except BaseException:
        conn.rollback()
        raise
