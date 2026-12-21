#!/usr/bin/env bash
# Run the fixtures and compare with expected.txt.  ./run.sh --update rewrites it.
set -u
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
CHECK=../skills/zh-tw-l10n-check/scripts/check.py
out=$(mktemp)
fail=0
{
  for args in "en.json zh_TW.json" "en.yml zh-TW.yml" "en.strings zh-Hant.strings" \
              "en.xml zh-rTW.xml" "zh_TW.po" "Localizable.xcstrings" \
              "clean_en.json clean_zh_TW.json" "keys_zh_TW.json --keys-as-source --context-sep |"; do
    echo "\$ check.py $args"
    python3 "$CHECK" $args
    echo "exit=$?"
    echo
  done
} > "$out"

# Clean Taiwan sample must produce no findings at all.
grep -A2 '^\$ check.py clean_en.json' "$out" | grep -q 'Summary: 0 error(s), 0 warning(s)' \
  || { echo "FAIL: false positives on clean sample"; fail=1; }
# Built-in YAML parser must agree with PyYAML (when PyYAML is installed).
if python3 -c 'import yaml' 2>/dev/null; then
  diff <(python3 "$CHECK" en.yml zh-TW.yml) <(ZHTW_NO_PYYAML=1 python3 "$CHECK" en.yml zh-TW.yml) >/dev/null \
    || { echo "FAIL: YAML fallback differs from PyYAML"; fail=1; }
fi
# --json must be valid JSON.
python3 "$CHECK" --json en.json zh_TW.json | python3 -c 'import json,sys; json.load(sys.stdin)' \
  || { echo "FAIL: --json output is not valid JSON"; fail=1; }
# No character in the Simplified list may exist in Big5 / CP950 (Taiwan Traditional).
python3 - "$CHECK" <<'PY' || fail=1
import importlib.util, sys
spec = importlib.util.spec_from_file_location("check", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
bad = []
for c in m.SIMPLIFIED:
    try: c.encode("cp950"); bad.append(c)
    except UnicodeEncodeError: pass
if bad: print("FAIL: also Traditional (in CP950):", "".join(bad)); sys.exit(1)
PY

if [ "${1:-}" = "--update" ]; then
  cp "$out" expected.txt; echo "expected.txt updated"
elif ! diff -u expected.txt "$out"; then
  echo "FAIL: output differs from expected.txt"; fail=1
fi
rm -f "$out"
[ $fail = 0 ] && echo "all tests passed"
exit $fail
