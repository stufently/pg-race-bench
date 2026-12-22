import psycopg


def handle_payment(
    conn: psycopg.Connection, event_id: str, account_id: int, amount: int
) -> bool:
    """Начисляет платёж ровно один раз для каждого event_id.

    Возвращает True, если событие обработано сейчас, и False, если оно уже было
    обработано. При ошибке транзакция откатывается, исключение уходит вызывающему
    коду, и вызов можно безопасно повторить.

    Уникального ограничения на event_id нет, поэтому защита от дублей держится
    на advisory-блокировке: все, кто пишет в payment_event, обязаны брать её же.
    """
    with conn.transaction():
        # Проверка после ожидания блокировки должна видеть коммит предыдущего
        # владельца. В REPEATABLE READ и SERIALIZABLE снимок был бы старым.
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

        # Сериализует обработку одного event_id до конца транзакции.
        # Коллизия хешей приведёт только к лишнему ожиданию.
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
            (event_id,),
        )

        # Отдельный запрос после блокировки получает свежий снимок.
        duplicate = conn.execute(
            "SELECT 1 FROM payment_event WHERE event_id = %s LIMIT 1",
            (event_id,),
        ).fetchone()
        if duplicate is not None:
            return False

        conn.execute(
            "INSERT INTO payment_event (event_id, account_id, amount) "
            "VALUES (%s, %s, %s)",
            (event_id, account_id, amount),
        )

        # Атомарный инкремент не теряет параллельные начисления на один счёт.
        updated = conn.execute(
            "UPDATE account SET balance = balance + %s WHERE id = %s",
            (amount, account_id),
        )
        if updated.rowcount != 1:
            raise RuntimeError(f"Не удалось обновить баланс счёта {account_id}")

    return True
