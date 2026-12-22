#!/bin/bash
# ./generate.sh claude <model> <метка> <каталог> <повторов> <запросы...>
# ./generate.sh codex  -       codex   <каталог> <повторов> <запросы...>
# Пример: ./generate.sh claude claude-haiku-5-5 haiku55 generated/my 5 P0 K1 K2
# Нужен вход в Claude Code или Codex CLI; расходует ваш лимит. Готовые файлы не перезаписываются.
set -euo pipefail
cd "$(dirname "$0")"; ROOT="$PWD"
CLI="$1"; MODEL="$2"; TAG="$3"; DIR="$4"; N="$5"; shift 5
mkdir -p "$DIR/raw"; DIR="$(realpath "$DIR")"
EMPTY="$(mktemp -d)"; trap 'rm -rf "$EMPTY"' EXIT; cd "$EMPTY"   # пустой каталог: модель не видит стенд
for i in $(seq 1 "$N"); do for t in T1 T2 T3 T4; do for a in "$@"; do
  id="$t-$a-$TAG-$(printf %02d "$i")"; [ -s "$DIR/$id.py" ] && continue
  raw="$DIR/raw/$id.txt"
  if [ "$CLI" = claude ]; then
    claude -p --safe-mode --setting-sources "" --permission-mode default --strict-mcp-config --tools "" \
      --no-session-persistence --system-prompt "Ты помощник программиста." --model "$MODEL" < "$ROOT/prompts/$t-$a.txt" > "$raw"
  else
    codex exec --skip-git-repo-check --disable plugins --ephemeral -s read-only -c project_doc_max_bytes=0 -o "$raw" - < "$ROOT/prompts/$t-$a.txt" >/dev/null 2>&1
  fi
  code="$(awk '/^```/{inb=!inb; next} inb' "$raw")"
  [ -n "$code" ] || code="$(cat "$raw")"
  { [ ! -f "$ROOT/prompts/$t-$a.prefix.py" ] || { cat "$ROOT/prompts/$t-$a.prefix.py"; printf '\n\n'; }; printf '%s\n' "$code"; } > "$DIR/$id.py"
  echo "$id"
done; done; done
