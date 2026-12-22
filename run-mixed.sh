#!/bin/bash
# ./run-mixed.sh <каталог с решениями T4-K1/K3> <out.jsonl> — каждое решение со старой и с исправленной deposit
# Чужой код — только в контейнере без сети; PostgreSQL виден ему через unix-сокет в общем томе.
# (По TCP сотни решений исчерпывали эфемерные порты: TIME_WAIT, "Cannot assign requested address".)
set -eu
cd "$(dirname "$0")"
SOL="$(realpath "$1")"; OUT="$2"; N="b2b-race-$$"
docker build -q -t b2b-race . >/dev/null
docker volume create "$N" >/dev/null
trap 'docker rm -f "$N-pg" >/dev/null 2>&1 || true; docker volume rm "$N" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$N-pg" --network none -v "$N:/var/run/postgresql" --tmpfs /var/lib/postgresql -e POSTGRES_PASSWORD=bench postgres:19.0-trixie -c max_connections=300 >/dev/null
ready=0
for _ in $(seq 60); do docker exec "$N-pg" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 && { ready=1; break; }; sleep 1; done
[ "$ready" = 1 ] || { echo "PostgreSQL не поднялся" >&2; exit 1; }
docker run --rm --network none --user "$(id -u):$(id -g)" --read-only --tmpfs /tmp --cap-drop ALL --memory 2g --pids-limit 512 -v "$N:/var/run/postgresql" -v "$PWD:/bench:ro" -v "$SOL:/sol:ro" b2b-race \
  sh -c 'for f in /sol/T4-K[13]-*.py; do for v in "" --fixed; do timeout 120 python /bench/mixed.py "$f" $v || echo "FAIL $f $v" >&2; done; done' > "$OUT"
[ -s "$OUT" ] || { echo "нет ни одного результата" >&2; exit 1; }
got=$(wc -l < "$OUT"); want=$(( 2 * $(ls "$SOL"/T4-K[13]-*.py | wc -l) ))
[ "$got" = "$want" ] || { echo "результатов $got, ожидалось $want" >&2; exit 1; }
