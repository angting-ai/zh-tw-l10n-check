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
              "ctx_keys_zh_TW.json --keys-as-source --context-sep |" "ctx_zh_TW.po" "ctxmix_zh_TW.po" \
              "gl_en.json gl_zh_TW.json --glossary glossary.txt" "en.ts zh-TW.ts" "en_wrap.ts zh-TW_wrap.ts" \
              "maj_en.json maj_zh_TW.json --majority maj_ref_zh_TW.json" \
              "maj_en.json maj_zh_TW.json --majority maj_ref_zh_TW.json --majority maj_ref2_zh-TW.yml" \
              "maj_en.json maj_zh_TW.json --majority maj_ref_zh_TW.json --majority-groups maj_groups.txt" \
              "majdir/new_en.json majdir/new_zh-TW.json --majority majdir" \
              "sw_en.json sw_zh_TW.json" "en.resx zh-Hant.resx" "nt_en.json nt_zh_TW.json --no-consistency" "t2_en.json t2_zh_TW.json" "cv_en.json cv_zh_TW.json" "t3_en.json t3_zh_TW.json" "pe_en.json pe_zh_TW.json --no-consistency" "acc_en.json acc_zh_TW.json --accepted acc_ok.txt" "acc_en.json acc_zh_TW.json --accepted acc_bad.txt" "ml_all.js --lang-key zh-Hant" "ml_all.js --lang-key ko"; do
    echo "\$ check.py $args"
    python3 "$CHECK" $args 2>&1
    echo "exit=$?"
    echo
  done
} > "$out"
{
  M=../skills/zh-tw-l10n-check/scripts/missing.py
  for args in "export mis_en.json mis_zh_TW.json" "merge mis_en.json mis_zh_TW.json mis_done.json" \
              "merge mis_en.json mis_zh_TW.json mis_done.json --keep-target-order" \
              "export mis_en.yml mis_zh-TW.yml" "merge mis_en.yml mis_zh-TW.yml mis_done_yml.json" \
              "merge mis_en.yml new_mis.zh-TW.yml mis_done_yml.json" "merge mis_en.yml new_mis_notalocale.yml mis_done_yml.json" \
              "merge mis2_en.json mis2_zh_TW.json mis2_done.json --keep-target-order" \
              "merge mis3_en.yml mis3_zh-TW.yml mis_done_yml.json --keep-target-order" \
              "coverage cov" "coverage cov --top 1" \
              "export covpo/zh/LC_MESSAGES/django.po covpo/zh_Hant/LC_MESSAGES/django.po" \
              "coverage covpo --source zh --target zh_Hant"; do
    echo "\$ missing.py $args"
    python3 "$M" $args 2>&1
    echo "exit=$?"
    echo
  done
} >> "$out"
{
  echo "\$ po_apply.py poapply_zh_TW.po poapply_fixes.json"
  # stdout and stderr go to separate files: piped together their order differs between machines
  python3 ../skills/zh-tw-l10n-check/scripts/po_apply.py poapply_zh_TW.po poapply_fixes.json >"$out.po" 2>"$out.e"
  echo "exit=$?"; cat "$out.po" "$out.e"; rm -f "$out.po" "$out.e"
  echo
} >> "$out"
{
  echo "\$ siblings.py sib_old_zh-TW.json sib_new_zh-TW.json"
  python3 ../skills/zh-tw-l10n-check/scripts/siblings.py sib_old_zh-TW.json sib_new_zh-TW.json
  echo "exit=$?"
} >> "$out"
# siblings.py: identical files report nothing and exit 0.
python3 ../skills/zh-tw-l10n-check/scripts/siblings.py sib_old_zh-TW.json sib_old_zh-TW.json >/dev/null \
  || { echo "FAIL: siblings.py on identical files"; fail=1; }
: > "$out.zh-TW.json"; python3 ../skills/zh-tw-l10n-check/scripts/siblings.py "$out.zh-TW.json" sib_new_zh-TW.json >/dev/null 2>&1; [ $? = 2 ] \
  || { echo "FAIL: siblings.py empty file must exit 2"; fail=1; }; rm -f "$out.zh-TW.json"
python3 ../skills/zh-tw-l10n-check/scripts/siblings.py no_such_zh-TW.json sib_new_zh-TW.json >/dev/null 2>&1; [ $? = 2 ] \
  || { echo "FAIL: siblings.py missing file must exit 2"; fail=1; }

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
# --majority: valid JSON with the counts; usage errors exit 2 (bad group line names file:line).
python3 "$CHECK" --json maj_en.json maj_zh_TW.json --majority maj_ref_zh_TW.json | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["majority"]["groups"]' \
  || { echo "FAIL: --json with --majority"; fail=1; }
python3 "$CHECK" maj_en.json maj_zh_TW.json --majority maj_ref_zh_TW.json --majority-groups maj_bad_groups.txt 2>&1 >/dev/null | grep -q 'maj_bad_groups.txt:1' \
  || { echo "FAIL: bad --majority-groups line"; fail=1; }
python3 "$CHECK" maj_en.json maj_zh_TW.json --majority-groups maj_groups.txt >/dev/null 2>&1; [ $? = 2 ] \
  || { echo "FAIL: --majority-groups without --majority"; fail=1; }
python3 "$CHECK" maj_en.json maj_zh_TW.json --majority no_such_file.json >/dev/null 2>&1; [ $? = 2 ] \
  || { echo "FAIL: missing --majority reference"; fail=1; }
# A broken file found by a folder scan is skipped with a note; a named empty file is a clean usage error.
python3 "$CHECK" majdir/new_en.json majdir/new_zh-TW.json --majority majdir 2>&1 >/dev/null | grep -q 'skipped unreadable majdir/sub/broken_zh-TW.json' \
  || { echo "FAIL: broken file in --majority folder"; fail=1; }
: > "$out.zh-TW.json"; python3 "$CHECK" maj_en.json maj_zh_TW.json --majority "$out.zh-TW.json" 2>&1 | grep -q 'error: cannot read --majority .*: the file is empty' \
  || { echo "FAIL: empty --majority file"; fail=1; }; rm -f "$out.zh-TW.json"
# boundary.py (needs jieba + opencc-python-reimplemented; skipped if not installed): catches the two
# real cross-word replacements from 2026-12-23 (預設備註→預裝置註, 點選中間→點選取間), not 開檔 in 打開檔案.
if python3 -c "import jieba, opencc" 2>/dev/null; then
  b=$(python3 -W ignore ../skills/zh-tw-l10n-check/scripts/boundary.py bnd_old_zh-TW.json bnd_new_zh-TW.json 2>/dev/null)
  echo "$b" | grep -q "  a — 「設備」 spans 「預設」 + 「備註」" && echo "$b" | grep -q "  b — 「選中」 spans 「點選」 + 「中間」" \
    && ! echo "$b" | grep -q "  f —" && ! echo "$b" | grep -q "  c —" || { echo "FAIL: boundary.py"; echo "$b"; fail=1; }
else echo "(boundary.py tests skipped: pip install jieba opencc-python-reimplemented)"; fi
# No character in the Simplified list may exist in Big5 / CP950 (Taiwan Traditional).
python3 - "$CHECK" <<'PY' || fail=1
import importlib.util, sys
spec = importlib.util.spec_from_file_location("check", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
bad = []
for c in m.SIMPLIFIED:
    try: c.encode("cp950"); bad.append(c)
    except UnicodeEncodeError: pass
if bad: print("FAIL: also Traditional (in CP950):", "".join(bad)); sys.exit(1)
miss = [c for c in "钥计签败状阈" if c not in m.SIMPLIFIED]
if miss: print("FAIL: Simplified characters not in the list:", "".join(miss)); sys.exit(1)
if m.SIMP_WORDS_RE.findall("空回复，請重复") != ["回复", "重复"]: print("FAIL: 复 words"); sys.exit(1)
PY

if [ "${1:-}" = "--update" ]; then
  cp "$out" expected.txt; echo "expected.txt updated"
elif ! diff -u expected.txt "$out"; then
  echo "FAIL: output differs from expected.txt"; fail=1
fi
rm -f "$out"
[ $fail = 0 ] && echo "all tests passed"
exit $fail
