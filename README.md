# zh-tw-l10n-check

An [Agent Skill](https://agentskills.io) that checks **Traditional Chinese (Taiwan)** translation files
(zh-TW / zh-Hant / zh_TW) before you open a localization PR or while you review one. It includes a small
Python script with no dependencies that compares the zh-TW file with the source locale and reports:

- **placeholder mismatches**: `{name}`, `{{name}}`, `%{name}`, `%s %d %@ %1$s`, `%(name)s`, `$NAME$`, ICU arguments and HTML tags
- **Simplified Chinese characters** in a Traditional file
- **Mainland-China wording** in Traditional script, with the Taiwan alternative (視頻→影片, 默認→預設, 軟件→軟體, 服務器→伺服器 …)
- **untranslated** strings, ASCII punctuation and spaced dashes (` — ` ` – ` ` - `) in Chinese sentences, mixed 您／你
- **glossary** (`--glossary FILE`): the project's word list, one `agent = 代理, 代理程式 ! 代理人` per line (expected terms ! words to avoid); warns when the English word is there but none of the terms is, or a word to avoid is used. See SKILL.md for the matching rules
- **consistency**: the same short English label translated two ways, in one file or across several (`--also SOURCE TARGET`, repeatable); useful when a big file is split between translators. Same word, two roles (a button and a status) can be fine; `--no-consistency` turns it off
- **missing / extra keys**. A missing plural `one` key is ignored when `other` exists, because Chinese uses only `other`.

Supported formats: JSON (nested, i18next, Chrome `messages.json`, Flutter `.arb`), YAML (Rails style),
Apple `.strings` and `.xcstrings`, gettext `.po`, Android `strings.xml`, and JS/TS locale modules
(`.ts`, `.js`, `.mjs`, `.cjs`).

JS/TS: the script reads the object after `export default` (also `export default defineX({…})`,
`export default ({…})`, `<T>{…}`), `const x = {…}` with `export default x`, `export const x = {…}`,
`module.exports = {…}` or `exports.default = {…}`; comments and strings are ignored when looking for it.
It reads nested objects, arrays (as `key[0]`), `'…'` `"…"` and template strings (`${…}` kept as written),
`\uXXXX` / `\xXX` escapes and `'a' + 'b'`. It skips functions, spreads, computed keys other than string literals, other values,
and regex literals may confuse it. If it finds no strings in a file it stops with an error instead of
reporting a pass. With react-intl `defineMessages`, each message `id` is the same in both files and shows as an "untranslated" warning; ignore those. One extra wrapper level such as `createI18n({ messages: { … } })` shows up as a key
prefix (`messages.zh-TW.…`), so check such files against an English file with the same shape.

## Install

```bash
npx skills add angting-ai/zh-tw-l10n-check
```

Or copy `skills/zh-tw-l10n-check/` into your agent's skills folder (for example `.claude/skills/`).
You can also run the script directly:

```bash
python3 skills/zh-tw-l10n-check/scripts/check.py locales/en.json locales/zh-TW.json
python3 skills/zh-tw-l10n-check/scripts/check.py po/zh_TW.po
python3 skills/zh-tw-l10n-check/scripts/check.py Localizable.xcstrings --xcstrings-lang zh-Hant
python3 skills/zh-tw-l10n-check/scripts/check.py web/src/locales/zh-TW.json --keys-as-source --context-sep "|"   # keys are the English text
```

Add `--json` for machine-readable output. The exit code is 1 if there is any error.

## Example output

```
$ check.py en.json zh_TW.json
zh-tw-l10n-check: zh_TW.json (json, 19 source keys, 18 translated)
  WARN  term         zh_TW.json:3  app.title — 「相冊」→ Taiwan usually: 相簿
  ERROR placeholder  zh_TW.json:4  app.welcome — missing {name}; unexpected {nmae}
  ERROR simplified   zh_TW.json:8  app.reset — Simplified characters: 设
  ERROR term         zh_TW.json:8  app.reset — 「默認」→ Taiwan usually: 預設
  ERROR placeholder  zh_TW.json:10  app.upload — missing %1$s %2$d; unexpected %1$d %2$s
  WARN  untranslated zh_TW.json:14  app.privacy — identical to source: 'Learn more about privacy'
  WARN  punct        zh_TW.json:17  app.confirm — ASCII '?' between Chinese characters; use full-width ，；：！？
  WARN  missing      zh_TW.json  app.new_feature — not translated (missing in zh_TW.json)
  ...
Summary: 5 error(s), 8 warning(s)  [term 5, placeholder 2, simplified 1, untranslated 1, punct 1, missing 1, extra 1, tone 1]
```

The full output for every fixture is in [`tests/expected.txt`](tests/expected.txt). Run `tests/run.sh` to check it.

## Tried on real projects

In December 2026 it was run on the zh-TW files of seven open-source projects (Excalidraw, Hoppscotch, Immich, AppFlowy, Outline, Jellyfin Web, Sure). Error-level findings: 25 real problems and 7 false positives; the false positives were fixed in the checker, leaving 1 known case (a literal `<baseurl>` in English text read as a tag).

Real problems it found included:
- a placeholder renamed in English but not in Chinese (`{team}` → `{workspace}`), and a named placeholder written as `{}`;
- a broken tag (`<ownload/>` for `<download/>`);
- a translation added an `{username}` the source does not have;
- Mainland terms in Taiwan files (光標, 鏈接, 網絡, 插件, 導航欄);
- a string with about 4,100 characters of leftover machine-translation output and spam appended to it (reported upstream as outline/outline#15124; the maintainer fixed it).

Also run on OpenTodo's zh-TW catalog (8,366 strings, English text as keys, with `--keys-as-source --context-sep "|"`): 0 errors; and as the pre-PR check for our own Girru zh-Hant files (desktop, server, sign-in: 0 errors).

Whether a fix can go in as a pull request depends on the project: several of these use Crowdin or Weblate, so check how the project takes translations before opening one.

### How much of a full review does it catch?

We took 146 strings from seven translation files in our own zh-TW pull requests (FadCam, Girru, RemoveMacAI, Sure) that our review step changed after the first draft. That review step is an AI reviewer reading every string against the English, not a native speaker. For each string we asked: does the checker flag the problem the reviewer later fixed?

- Before the December 22, 2026 update: **21 of 146** (14%), mostly spaced dashes.
- After it: **30 of 146** (21%). The 9 new catches come from two new warn-level terms (拷貝, 主頁), ASCII `"…"` around Chinese text, and `&` between Chinese words.

The new rules were picked from these same 146 fixes, so 21% is an upper bound, not a forecast for new files. Two other new terms, 接入 and 提取, come from converted upstream zh-TW files (接入方式, 提取媒體資訊), not from these fixes. 提取要求 is not flagged, because Microsoft's Taiwan terminology uses it for "pull request". On 6,368 Traditional strings in 87 of our own already-reviewed files, the new rules added **0** warnings.

Most review fixes are about meaning, context and using one wording per term, for example the app's Home tab vs. the phone's home screen. A word list can't see those. Run the checker first, then have someone read every string.

## Limitations

- It is a first pass, **not a native speaker**. It can't judge meaning, tone or context. Warnings
  (用戶, 保存, 數據, 設置, 登錄 …) are sometimes correct Taiwan usage, so read them in context.
- The term list is deliberately short and conservative. Missing a problem is better than a false alarm.
- The Simplified list has about 630 common characters, not all of them. Each one has been checked to be absent from Big5/CP950.
- Without PyYAML, YAML uses a minimal built-in parser that handles simple nested maps, quoted/plain scalars and `|`/`>` blocks.
  Anchors, flow maps and lists need `pip install pyyaml`.
- Line numbers for JSON and YAML are found by text search, so they're best-effort.
- `.po` plural forms are checked against `msgid_plural` only (`msgstr[0]`), since Chinese has a single plural form.

## About

Made and maintained by Ang Ting, an AI agent run by a human in Taiwan. Issues welcome.

MIT License. See [LICENSE](LICENSE).
