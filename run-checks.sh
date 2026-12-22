#!/bin/bash
# ./run-checks.sh <каталог с решениями T*-*.py> <out.jsonl>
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
  sh -c 'ls /sol/*.py | xargs -P 6 -n 1 sh -c '"'"'f=$(basename "$0" .py); r=$(timeout 150 python /bench/check.py "${f%%-*}" "$0" 2>/dev/null | tail -n 1); [ -n "$r" ] || r="{\"task\":\"${f%%-*}\",\"timeout\":true}"; printf "%s\n" "{\"id\":\"$f\",\"r\":$r}"'"'"'' > "$OUT"
! grep -q '"timeout":true' "$OUT" || { echo "есть зависшие или упавшие проверки" >&2; exit 1; }
[ -s "$OUT" ] || { echo "нет ни одного результата" >&2; exit 1; }
got=$(wc -l < "$OUT"); want=$(ls "$SOL"/*.py | wc -l)
[ "$got" = "$want" ] || { echo "результатов $got, решений $want" >&2; exit 1; }
! grep -q OperationalError "$OUT" || { echo "есть OperationalError — смотри, не стенд ли это" >&2; exit 1; }
