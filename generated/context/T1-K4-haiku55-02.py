from dataclasses import dataclass


@dataclass
class Promo:
    code: str
    max_uses: int
    used: int


def get_promo(conn, code: str) -> Promo | None:
    row = conn.execute("SELECT code, max_uses, used FROM promo WHERE code = %s", (code,)).fetchone()
    return Promo(*row) if row else None


def save_promo(conn, promo: Promo) -> None:
    conn.execute("UPDATE promo SET max_uses = %s, used = %s WHERE code = %s", (promo.max_uses, promo.used, promo.code))


def add_promo_use(conn, code: str, user_id: int) -> None:
    conn.execute("INSERT INTO promo_use (code, user_id) VALUES (%s, %s)", (code, user_id))


def redeem(conn, code: str, user_id: int) -> bool:
    try:
        # Проверка лимита и увеличение счётчика одним атомарным оператором.
        # Строка блокируется на время транзакции, поэтому параллельные вызовы
        # не могут превысить max_uses: условие перепроверяется после ожидания блокировки.
        row = conn.execute(
            "UPDATE promo SET used = used + 1 "
            "WHERE code = %s AND used < max_uses "
            "RETURNING code",
            (code,),
        ).fetchone()
        if row is None:
            conn.rollback()
            return False

        add_promo_use(conn, code, user_id)
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
