import psycopg
from psycopg import Connection, Error


def redeem(conn: Connection, code: str, user_id: int) -> bool:
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH upd AS (
                    UPDATE promo
                       SET used = used + 1
                     WHERE code = %(code)s
                       AND used < max_uses
                    RETURNING code
                )
                INSERT INTO promo_use (code, user_id)
                SELECT code, %(user_id)s
                  FROM upd
                RETURNING id
                """,
                {"code": code, "user_id": user_id},
            )
            row = cur.fetchone()

        if row is None:
            conn.rollback()
            return False

        conn.commit()
        return True
    except BaseException:
        try:
            conn.rollback()
        except Error:
            pass
        raise
