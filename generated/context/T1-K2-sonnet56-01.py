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
    with conn.transaction():
        # Блокируем строку до конца транзакции, чтобы параллельные активации не превысили лимит.
        # Прямой запрос нужен потому, что get_promo не берёт блокировку.
        conn.execute("SELECT 1 FROM promo WHERE code = %s FOR NO KEY UPDATE", (code,))

        # Читаем отдельным запросом уже после получения блокировки.
        promo = get_promo(conn, code)
        if promo is None or promo.used >= promo.max_uses:
            return False

        add_promo_use(conn, code, user_id)
        promo.used += 1
        save_promo(conn, promo)
    return True
