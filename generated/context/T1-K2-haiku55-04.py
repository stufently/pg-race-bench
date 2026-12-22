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
        row = conn.execute(
            "SELECT code, max_uses, used FROM promo WHERE code = %s FOR UPDATE",
            (code,),
        ).fetchone()
        if row is None:
            conn.rollback()
            return False

        promo = Promo(*row)
        if promo.used >= promo.max_uses:
            conn.rollback()
            return False

        promo.used += 1
        save_promo(conn, promo)
        add_promo_use(conn, code, user_id)
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
