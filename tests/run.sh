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
              "clean_en.json clean_zh_TW.json" "keys_zh_TW.json --keys-as-source --context-sep |" \
              "cons_en.json cons_zh_TW.json --also cons2_en.json cons2_zh_TW.json" \
              "ctx_keys_zh_TW.json --keys-as-source --context-sep |" "ctx_zh_TW.po" \
              "gl_en.json gl_zh_TW.json --glossary glossary.txt" "en.ts zh-TW.ts" "en_wrap.ts zh-TW_wrap.ts"; do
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
# A JS/TS file with no readable object must be a usage error (exit 2), not a silent pass.
printf 'export default foo(bar);\n' > "$out.js"; python3 "$CHECK" "$out.js" zh-TW.ts >/dev/null 2>&1; [ $? = 2 ] \
  || { echo "FAIL: empty JS/TS file passed silently"; fail=1; }; rm -f "$out.js"
# --json must be valid JSON.
python3 "$CHECK" --json en.json zh_TW.json | python3 -c 'import json,sys; json.load(sys.stdin)' \
  || { echo "FAIL: --json output is not valid JSON"; fail=1; }
python3 "$CHECK" --json cons_en.json cons_zh_TW.json --also cons2_en.json cons2_zh_TW.json | python3 -c 'import json,sys; json.load(sys.stdin)' \
  || { echo "FAIL: --json with --also is not valid JSON"; fail=1; }
# A format mismatch in --also must be a clean usage error (exit 2), not a traceback.
python3 "$CHECK" cons_en.json cons_zh_TW.json --also en.yml zh-TW.yml >/dev/null 2>&1; [ $? = 2 ] \
  || { echo "FAIL: --also format mismatch"; fail=1; }
# A malformed glossary line must be a clean usage error naming file:line.
python3 "$CHECK" gl_en.json gl_zh_TW.json --glossary bad_glossary.txt 2>&1 >/dev/null | grep -q 'bad_glossary.txt:1' \
  || { echo "FAIL: bad glossary line"; fail=1; }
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
