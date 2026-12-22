from psycopg import Connection

# Одна атомарная инструкция: условный UPDATE и INSERT выполняются вместе.
# UPDATE берёт блокировку строки promo, поэтому параллельные активации
# не могут превысить max_uses. Если промокода нет или лимит исчерпан,
# UPDATE не затрагивает строк, и INSERT ничего не вставляет.
_REDEEM_SQL = """
WITH upd AS (
    UPDATE promo
       SET used = used + 1
     WHERE code = %(code)s
       AND used < max_uses
    RETURNING code
)
INSERT INTO promo_use (code, user_id)
SELECT code, %(user_id)s FROM upd
RETURNING id
"""


def redeem(conn: Connection, code: str, user_id: int) -> bool:
    try:
        with conn.cursor() as cur:
            cur.execute(_REDEEM_SQL, {"code": code, "user_id": user_id})
            row = cur.fetchone()

        if row is None:
            conn.rollback()
            return False

        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
