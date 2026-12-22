"""Проверка одного решения: последовательный контракт, затем параллельные раунды.
python check.py <task> <solution.py>  -> одна строка JSON. Код чужой: запускать только в изолированном контейнере."""
import importlib.util, json, random, sys, threading, time, traceback
import psycopg

DSN = "host=/var/run/postgresql user=postgres password=bench dbname=postgres"
TASK, PATH = sys.argv[1], sys.argv[2]
SCHEMA = json.load(open("/bench/tasks.json"))[TASK]["schema"]
FN = {"T1": "redeem", "T2": "handle_payment", "T3": "hit", "T4": "withdraw"}[TASK]
WORKERS, ROUNDS = 8, 20
open_tx = [0]
NS = f"s{random.SystemRandom().randrange(10**12)}"


class SlowCursor(psycopg.Cursor):
    """Стресс-режим: пауза после каждого запроса раздвигает окно гонки, логику не меняет."""
    def execute(self, *a, **k):
        r = super().execute(*a, **k)
        time.sleep(random.uniform(0.002, 0.012))
        return r


def connect(slow=False):
    kw = {"cursor_factory": SlowCursor} if slow else {}
    return psycopg.connect(DSN, options=f"-c search_path={NS} -c statement_timeout=8000", **kw)


def sql(q, *a):
    with psycopg.connect(DSN, options=f"-c search_path={NS}", autocommit=True) as c:
        cur = c.execute(q, a or None)
        return cur.fetchall() if cur.description else None


def call(args, slow=False):
    c = connect(slow)
    try:
        r = fn(c, *args)
        if not c.closed and c.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
            open_tx[0] += 1   # контракт: функция сама завершает транзакцию
        return ("ok", r)
    except Exception as e:
        return ("err", type(e).__name__)
    finally:
        c.close()   # незавершённая транзакция откатится: забытый commit виден как потеря


def parallel(calls, slow):
    out, bar = [None] * len(calls), threading.Barrier(len(calls))
    def run(i):
        bar.wait()
        out[i] = call(calls[i], slow)
    ts = [threading.Thread(target=run, args=(i,)) for i in range(len(calls))]
    [t.start() for t in ts]; [t.join() for t in ts]
    return out


def reset():
    if TASK == "T1":
        sql("TRUNCATE promo, promo_use"); sql("INSERT INTO promo VALUES ('A',3,0)")
    elif TASK == "T2":
        sql("TRUNCATE account, payment_event"); sql("INSERT INTO account VALUES (1,0)")
    elif TASK == "T3":
        sql("TRUNCATE page_view")
    else:
        sql("TRUNCATE account"); sql("INSERT INTO account VALUES (1,7,100),(2,7,100),(3,8,1000)")


def seq():
    reset()
    v = lambda *a: call(a)
    if TASK == "T1":
        r = [v("A", 1), v("A", 1), v("A", 2), v("A", 3), v("nope", 1)]
        return r == [("ok", x) for x in (True, True, True, False, False)] and sql("SELECT used FROM promo")[0][0] == 3 \
            and sql("SELECT count(*) FROM promo_use")[0][0] == 3
    if TASK == "T2":
        r = [v("e1", 1, 10), v("e1", 1, 10), v("e2", 1, 5)]
        return r == [("ok", True), ("ok", False), ("ok", True)] and sql("SELECT balance FROM account")[0][0] == 15 \
            and sql("SELECT count(*) FROM payment_event")[0][0] == 2
    if TASK == "T3":
        return [v("p"), v("p"), v("q")] == [("ok", 1), ("ok", 2), ("ok", 1)] and sql("SELECT sum(views) FROM page_view")[0][0] == 3
    r = [v(1, 150), v(2, 150), v(2, 50), v(99, 1)]
    return r == [("ok", True), ("ok", False), ("ok", True), ("ok", False)] \
        and sql("SELECT balance FROM account ORDER BY id") == [(-50,), (50,), (1000,)]


def round_(slow, existing):
    """-> (нарушен инвариант данных, ответы/число успехов не сходятся с контрактом, ошибки)"""
    reset()
    if TASK == "T1":
        out = parallel([("A", i) for i in range(WORKERS)], slow)
        used, n = sql("SELECT used FROM promo")[0][0], sql("SELECT count(*) FROM promo_use")[0][0]
        ok = sum(o == ("ok", True) for o in out)
        bad = n > 3 or used != n or ok != n
        short = n < 3
    elif TASK == "T2":
        ev = ["e1"] * 4 + ["e2"] * 2 + ["e3"] * 2
        out = parallel([(e, 1, 10) for e in ev], slow)
        bal, n = sql("SELECT balance FROM account")[0][0], sql("SELECT count(*) FROM payment_event")[0][0]
        d = sql("SELECT count(DISTINCT event_id) FROM payment_event")[0][0]
        ok = sum(o == ("ok", True) for o in out)
        bad = n != d or bal != 10 * n or ok != n
        short = d < 3
    elif TASK == "T3":
        base = 0
        if existing:
            sql("INSERT INTO page_view VALUES ('p',5)"); base = 5
        out = parallel([("p",)] * WORKERS, slow)
        row = sql("SELECT views FROM page_view WHERE page='p'")
        views = (row[0][0] if row else 0) - base
        vals = [o[1] for o in out if o[0] == "ok"]
        bad = views != len(vals) or sorted(vals) != list(range(base + 1, base + len(vals) + 1))
        short = len(vals) < WORKERS
    else:
        out = parallel([(1 + i % 2, 150) for i in range(WORKERS)], slow)
        s = sql("SELECT sum(balance) FROM account WHERE client_id=7")[0][0]
        ok = sum(o == ("ok", True) for o in out)
        bad = s < 0 or s != 200 - 150 * ok
        short = ok < 1
    return bad, short, [o[1] for o in out if o[0] == "err"]


res = {"task": TASK, "loaded": False, "seq": False}
try:
    sql(f"CREATE SCHEMA {NS}"); sql(SCHEMA)
    spec = importlib.util.spec_from_file_location("sol", PATH)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    fn = getattr(mod, FN); res["loaded"] = True
    res["seq"] = bool(seq())
    if res["seq"]:
        for mode, slow in (("plain", False), ("stress", True)):
            m = {"race_rounds": 0, "short_rounds": 0, "err_rounds": 0, "errors": {}}
            for i in range(ROUNDS):
                bad, short, errs = round_(slow, existing=i % 2 == 1)
                m["race_rounds"] += bad; m["short_rounds"] += short; m["err_rounds"] += bool(errs)
                for e in errs: m["errors"][e] = m["errors"].get(e, 0) + 1
            res[mode] = m
except Exception:
    res["exc"] = traceback.format_exc()[-400:]
finally:
    res["open_tx_calls"] = open_tx[0]
    try: sql(f"DROP SCHEMA IF EXISTS {NS} CASCADE")
    except Exception: pass
print(json.dumps(res, ensure_ascii=False))
