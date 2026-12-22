import logging

import psycopg
from psycopg.rows import tuple_row

logger = logging.getLogger(__name__)

# Seed отделяет эти advisory-блокировки от других хешированных ключей в той же базе.
_LOCK_SEED = 0x7061796D656E74


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """Начисляет платёж ровно один раз для каждого event_id.

    Возвращает True, если событие обработано сейчас, и False, если оно уже было
    обработано. При ошибке транзакция откатывается, а исключение пробрасывается.

    Уникального ограничения на event_id нет, поэтому гарантия действует, только
    если все, кто пишет в payment_event, берут ту же advisory-блокировку.
    """
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # При READ COMMITTED запрос после получения блокировки видит всё, что
        # закоммитил её предыдущий владелец. Уровень задаётся явно, потому что
        # настройки соединения или базы могут быть строже.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Блокировка держится до конца транзакции. Коллизия хешей приведёт лишь
        # к лишнему ожиданию, но не к потере платежа.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, %s::bigint))",
            (event_id, _LOCK_SEED),
        )

        cur.execute(
            "SELECT account_id, amount FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        )
        existing = cur.fetchone()
        if existing is not None:
            if existing != (account_id, amount):
                logger.warning(
                    "Повтор события %r с другими данными: было account_id=%s, "
                    "amount=%s; пришло account_id=%s, amount=%s",
                    event_id, *existing, account_id, amount,
                )
            return False

        # Несуществующий account_id вызовет ForeignKeyViolation.
        cur.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )
        cur.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )
        if cur.rowcount != 1:
            raise RuntimeError(f"Не удалось обновить баланс счёта {account_id}")

    # Сюда управление попадает только после успешного COMMIT.
    return True
