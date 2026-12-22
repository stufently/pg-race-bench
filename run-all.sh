#!/bin/bash
# Все результаты статьи одной командой (нужны каталоги generated/*/ с решениями)
set -eu
cd "$(dirname "$0")"
./run-checks.sh controls controls.jsonl
for g in pilot context codex; do ./run-checks.sh "generated/$g" "generated/$g.jsonl"; done
./run-mixed.sh generated/context generated/mixed-claude.jsonl
./run-mixed.sh generated/codex generated/mixed-codex.jsonl
