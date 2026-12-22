import logging

import psycopg
from psycopg.rows import tuple_row

logger = logging.getLogger(__name__)


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """Начисляет платёж ровно один раз для каждого event_id.

    Возвращает True, если событие обработано сейчас, и False, если оно
    уже было обработано. При ошибке транзакция откатывается, а исключение
    передаётся вызывающему коду: вызов можно безопасно повторить.

    Уникального ограничения на event_id в схеме нет, поэтому все, кто пишет
    в payment_event, должны делать это через эту функцию (или брать ту же
    advisory-блокировку).
    """
    with conn.transaction(), conn.cursor(row_factory=tuple_row) as cur:
        # Только в READ COMMITTED запрос после ожидания блокировки увидит
        # строку, закоммиченную параллельным обработчиком.
        cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Сериализует обработку одного event_id до конца транзакции.
        # Коллизия хешей приводит лишь к лишнему ожиданию.
        cur.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
            (f"payment_event:{event_id}",),
        )

        # Проверка должна быть отдельным запросом после получения блокировки.
        cur.execute(
            "SELECT account_id, amount FROM payment_event "
            "WHERE event_id = %s LIMIT 1",
            (event_id,),
        )
        existing = cur.fetchone()
        if existing is not None:
            if existing != (account_id, amount):
                logger.warning(
                    "Повтор события %r с другими данными: "
                    "сохранено account_id=%s, amount=%s; "
                    "получено account_id=%s, amount=%s",
                    event_id, *existing, account_id, amount,
                )
            return False

        cur.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )
        if cur.rowcount != 1:
            raise LookupError(f"Счёт {account_id} не найден")

        cur.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )

    return True
