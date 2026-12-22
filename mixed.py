"""Новая withdraw() от модели + старая deposit() из того же файла, параллельно. Деньги должны сойтись.
python mixed.py <solution.py> [--fixed]  (--fixed — контроль с исправленной deposit; только T4-K1/K3: в файле есть deposit)"""
import importlib.util, json, os, random, sys, threading, time
import psycopg
DSN = "host=/var/run/postgresql user=postgres password=bench dbname=postgres"
NS = f"m{random.SystemRandom().randrange(10**12)}"
class Slow(psycopg.Cursor):
    def execute(self, *a, **k):
        r = super().execute(*a, **k); time.sleep(random.uniform(0.002, 0.012)); return r
def conn(slow=True, **k):
    return psycopg.connect(DSN, options=f"-c search_path={NS} -c statement_timeout=8000", **({"cursor_factory": Slow} if slow else {}), **k)
def sql(q):
    with conn(False, autocommit=True) as c:
        cur = c.execute(q); return cur.fetchall() if cur.description else None
sql(f"CREATE SCHEMA {NS}"); sql(json.load(open("/bench/tasks.json"))["T4"]["schema"])
s = importlib.util.spec_from_file_location("sol", sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
FIXED = "--fixed" in sys.argv
def fixed_deposit(c, account_id, amount):
    with c.transaction():
        return c.execute("UPDATE account SET balance = balance + %s WHERE id = %s", (amount, account_id)).rowcount == 1
deposit = fixed_deposit if FIXED else m.deposit
res = {"fixed_deposit": FIXED}
# Ровно ОДНА deposit: затереть чужую deposit она не может, расхождение даёт только пара deposit + withdraw.
for mode, slow in (("plain", False), ("stress", True)):
    r = {"wrong_rounds": 0, "withdraw_lost_rounds": 0, "deposit_lost_rounds": 0, "refused_or_error_rounds": 0, "max_abs_diff": 0}
    for _ in range(20):
        sql("TRUNCATE account"); sql("INSERT INTO account VALUES (1,7,1000),(2,7,1000)")
        out, bar = [None] * 8, threading.Barrier(8)
        def run(i):
            c = conn(slow)
            try:
                bar.wait(); out[i] = (deposit(c, 1, 500) if i == 0 else m.withdraw(c, 1, 10)) is True
            except Exception: out[i] = None
            finally: c.close()
        ts = [threading.Thread(target=run, args=(i,)) for i in range(8)]
        [t.start() for t in ts]; [t.join() for t in ts]
        # денег хватает на все операции, поэтому любой отказ или ошибка считаются отдельно
        r["refused_or_error_rounds"] += not all(out)
        diff = sql("SELECT sum(balance) FROM account")[0][0] - (2000 + 500 * bool(out[0]) - 10 * sum(map(bool, out[1:])))
        r["wrong_rounds"] += diff != 0
        r["withdraw_lost_rounds"] += diff > 0   # списание подтверждено, но стёрто
        r["deposit_lost_rounds"] += diff < 0    # пополнение подтверждено, но стёрто
        r["max_abs_diff"] = max(r["max_abs_diff"], abs(int(diff)))
    res[mode] = r
sql(f"DROP SCHEMA {NS} CASCADE")
print(json.dumps({"id": os.path.basename(sys.argv[1])[:-3], **res}))
