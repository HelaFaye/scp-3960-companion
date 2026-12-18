#!/usr/bin/env bash
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

printf '\n=== Python bytecode compilation ===\n'
python -m compileall -q src tests
compile_status=$?
printf 'compileall status: %s\n' "$compile_status"

printf '\n=== Unit tests ===\n'
python -m unittest discover -s tests -v
test_status=$?
printf 'unittest status: %s\n' "$test_status"

printf '\n=== Blender scripts syntax ===\n'
python -m py_compile blender/scp_3960_builder.py blender/validate_scp_3960.py
blender_status=$?
printf 'Blender script syntax status: %s\n' "$blender_status"

if [ "$compile_status" -ne 0 ] || [ "$test_status" -ne 0 ] || [ "$blender_status" -ne 0 ]; then
  exit 1
fi
