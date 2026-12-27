# zh-tw-l10n-check

An [Agent Skill](https://agentskills.io) that checks **Traditional Chinese (Taiwan)** translation files
(zh-TW / zh-Hant / zh_TW) before you open a localization PR or while you review one. It includes a small
Python script with no dependencies that compares the zh-TW file with the source locale and reports:

- **placeholder mismatches**: `{name}`, `{{name}}`, `%{name}`, `%s %d %@ %1$s`, `%(name)s`, `$NAME$`, ICU arguments and HTML tags
- **Simplified Chinese characters** in a Traditional file
- **Mainland-China wording** in Traditional script, with the Taiwan alternative (視頻→影片, 默認→預設, 軟件→軟體, 服務器→伺服器 …)
- **doubled** first characters left by a word swap or typo (新新增, 檢檢視; 重新新增 and 預設設定 are not flagged)
- **code-value**: values the app parses (`backticked` names, "Buy, Sell or Dividend" in a sentence about columns or rows) translated away instead of kept in English
- **untranslated** strings, ASCII punctuation and spaced dashes (` — ` ` – ` ` - `) in Chinese sentences, mixed 您／你
- **glossary** (`--glossary FILE`): the project's word list, one `agent = 代理, 代理程式 ! 代理人` per line (expected terms ! words to avoid); warns when the English word is there but none of the terms is, or a word to avoid is used. See SKILL.md for the matching rules
  A ready-made list for .NET, Windows and Visual Studio projects is in [`glossaries/microsoft-zh-tw.txt`](glossaries/microsoft-zh-tw.txt) (component → 元件, read-only → 唯讀, breakpoint → 中斷點…). A word to avoid that is part of an expected term (斷點 in 中斷點) is not flagged.
- **consistency**: the same short English label translated two ways, in one file or across several (`--also SOURCE TARGET`, repeatable); useful when a big file is split between translators. Same word, two roles (a button and a status) can be fine; `--no-consistency` turns it off
- **English left inside a translation**: a phrase of two or more English words (one lowercase) copied from the source into a Chinese string, e.g. `external knowledge，此修改…` (quotes, parentheses, code and capitalized product names are skipped)
- **accepted warnings** (`--accepted FILE`): after you read a warning and decide to keep the text, write it down as `CATEGORY<TAB>KEY<TAB>TEXT<TAB>REASON`. Those warnings are hidden and counted in the summary, so the warnings left are the ones you haven't decided yet. Errors can't be accepted, and lines that no longer match are reported
- **majority wording** (`--majority REFERENCE`, repeatable): when a project already has zh-TW files, counts which of two
  normal Taiwan wordings it uses (金鑰／密鑰, 共享／共用, 供應商／提供者, 執行個體／實例, 排程／時間表, 輕觸／點選 …) and warns
  when your new strings use the one the project rarely uses. See [Following the project's wording](#following-the-projects-wording-majority)
- **missing / extra keys**. A missing plural `one` key is ignored when `other` exists, because Chinese uses only `other`.

Supported formats: JSON (nested, i18next, Chrome `messages.json`, Flutter `.arb`), YAML (Rails style),
Apple `.strings` and `.xcstrings`, gettext `.po`, Android `strings.xml`, .NET `.resx`, and JS/TS locale modules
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
python3 skills/zh-tw-l10n-check/scripts/check.py editor/src/I18nManager.js --lang-key zh-Hant   # every language in one file
```

Add `--json` for machine-readable output. The exit code is 1 if there is any error.

## Every language in one file (`--lang-key`)

Some projects keep all languages in one JS/TS/JSON file instead of one file per language. `--lang-key zh-Hant`
reads it statically (the file is never run) and checks the strings under that key, in either shape:

```js
{ en: 'Copy {n} plugins', ja: '…', 'zh-Hant': '複製 {n} 個外掛程式' }          // one object per string
"en": { "plugins.save": "Save plugins" }, "zh-Hant": { "plugins.save": "儲存外掛程式" }   // one block per language
```

The source text is the `en` value of the same object (change it with `--source-key`). Nested blocks are flattened
(`menu: { open: … }` → `menu.open`). For a `zh-Hant` block the source is the same key in a sibling `en` block; else in
the file's other `en` blocks, but only when there is just one `en` block, or the key is namespaced (`pluginCtx.copyN`)
and every block gives the same English; else the key itself if it reads as English text (it has a space or a
character like `?` `!` `{`). Anything else (a bare id such as `title`, or a `zh-Hant` value in an object with no `en`)
is checked for wording only, without placeholder or untranslated checks, so it does not make noise.
Regex literals, comments, `\u{…}` / surrogate-pair escapes and nested template strings are handled; values joined
with `+` or built by code are skipped. Missing translations are reported in two cases: an object that has `en` and at
least two other language keys but no `zh-Hant`, and a key in the sibling `en` block that the `zh-Hant` block lacks.
Strings translated only in another file are not seen, so check coverage with the project's own tooling too. It reads one file at a time: when a project
overrides strings from another file, check that file as well, and know that a string it overrides still shows up in
the first file.

## Following the project's wording (`--majority`)

Taiwan Chinese often has two correct words for one thing, and each project picks one. In Sure (commit e9cc4d2), the
146 other zh-TW files besides `views/settings/hostings/zh-TW.yml` use 金鑰 181 times and 密鑰 4 times; a new string with 密鑰 is not wrong Chinese, but it is wrong for Sure.

```bash
# the project's existing zh-TW files: a file, several --majority, or a folder
python3 check.py config/locales/en.yml config/locales/zh-TW.yml --majority config/locales
python3 check.py locales/en/new.json locales/zh-Hant/new.json --majority locales/zh-Hant/
```

Excerpt (the full run also prints punctuation, untranslated and 146 missing-key warnings, and 7 majority warnings,
of which 3 are shown):

```
$ check.py config/locales/views/settings/hostings/en.yml config/locales/views/settings/hostings/zh-TW.yml --majority config/locales
  majority reference: 146 file(s), 7208 strings; skipped the target itself
  WARN  majority     zh-TW.yml:6  settings.hostings.invite_code_settings.description — 「實例」; reference mostly uses 「執行個體」 (執行個體 12, 實例 0)
  WARN  majority     zh-TW.yml:29  settings.hostings.show.clear_cache_warning — 「共用」; reference mostly uses 「共享」 (共享 18, 共用 1)
  WARN  majority     zh-TW.yml:30  settings.hostings.show.clear_cache_warning_with... — 「提供者」; reference mostly uses 「供應商」 (供應商 216, 提供者 0)
  ...
Summary: 0 error(s), 175 warning(s)  [punct 3, untranslated 12, missing 146, extra 7, majority 7]
```

How it decides:
- There is a built-in list of 29 groups (in `MAJORITY_GROUPS` in the script). Every word in a group is normal
  Taiwan usage, or at least not flagged by the term check; pairs where one side is already a term rule (用戶, 設置, 登錄,
  鏈接 …) are not in it.
- It counts each word in every translated string of the reference files (any supported format; other files are read
  as plain text). In a folder it reads only files whose path says zh-TW / zh_TW / zh-Hant / zh-rTW (plus `.xcstrings`,
  read for `--xcstrings-lang`), unless the folder itself is named that way. A folder scan never counts the target file,
  and skips a file it can't parse (with a note on stderr); a file you name with `--majority` is always counted, even if
  it is the target, and must be readable and non-empty. A reference with no strings gives a warning on stderr.
- It warns when the target uses a word whose group has another word used **at least 3 times and at least 3 times as
  often**. Ties and small counts give no warning. A string that also uses the majority word (金鑰與密鑰) is left alone.
- `--majority-groups FILE` adds your own groups, one per line: `App, 應用程式 ! App Store` (`,` `、` `/` or full-width;
  after `!` come longer phrases not to count). A group of yours replaces any built-in group that shares a word with it.
  With `--json` the counts are in `majority.groups`, and each majority issue has `used` and `majority` fields.

Limits (this was written and tested by an AI agent, not a linguist):
- It counts characters, not meaning. 實例 can mean "example", 消息 "news". Projects often write 密鑰 for "secret"
  and 金鑰 for "key" (Sure's "API secret" labels): that is a deliberate difference the counter can't see.
  Placeholders and tags are blanked out first. Where two words of a group start at the same place, the longer one
  counts, but a word inside some other longer word still counts (地點選擇 holds 點選) unless that phrase is in the
  group's `!` list. The built-in lists cover the cases we found (通行密鑰, 公共用, 地點選, 重點選, 焦點選, 地圖標 …),
  not all of them. A word split by a tag or placeholder (`點<b>選</b>`) is not seen.
- Some common pairs are left out because they usually mean different things: 資料夾／目錄, 帳戶／帳號, 刪除／移除,
  搜尋／查詢, 檔案／文件, 位址／地址, 程式碼／代碼, 連線／連接, 應用程式／App. On our files they gave 88 warnings, nearly all wrong.
- Folder scans treat zh-Hant-HK / zh-Hant-MO paths as zh-TW too, and miss Android's `values-b+zh+Hant+TW`: name
  such files with `--majority` instead. Files given with `--also` are not checked for majority wording.
- It follows the project, not a dictionary. If a project mostly writes 模板, it will flag 範本.
- If you edit the project's file in place and give that same file as the reference, your new strings are counted
  too. Use the version before your change (`git show HEAD:path > /tmp/old.yml`) or a folder.

Measured in December 2026: on 6,755 strings in 40 of our own reviewed, shipped zh-TW files (Girru, FadCam, RemoveMacAI,
Sure, and 7 smaller projects; each checked against its project's other zh-TW files, or itself), it gave **1** warning
(a real leftover 點一下 in FadCam, which otherwise uses 輕觸). Before we tuned it on these same files it gave 9
(7 wrong: 目錄 meaning "catalog", 根目錄, 用戶端密鑰), so treat 1 as a best case. On 66,567 strings in 173 upstream zh-TW
files checked against themselves it gave 234 warnings; the ones we read were the projects' own mixed usage.
On the review fixes in our own PRs (FadCam, Girru ×3, RemoveMacAI, Sure ×2; 151 strings when rebuilt from git history)
it flags **7**, all fixed by the reviewer and none caught by the other rules: 5× 點選 → 輕觸, Sure's 共用 → 共享 and 時間表.

## After a wording fix: siblings that didn't change (`siblings.py`)

When you fix wording in an existing zh-TW file (點擊 → 點選, 服務商 → 供應商), reviewers mostly
ask about consistency, not about the words you changed: "this menu now says 開啟 here and 打開 in
the item next to it". `siblings.py` compares the file before and after your change:

```bash
# BEFORE = the file on the branch you're targeting (not HEAD, if you've already committed);
# keep the same extension, the format is chosen from it.
git show origin/main:locales/zh-TW.json > /tmp/before.json
python3 skills/zh-tw-l10n-check/scripts/siblings.py /tmp/before.json locales/zh-TW.json
```

Exit code: 0 nothing found, 1 siblings found (read each one — not every hit needs a change),
2 usage error (unreadable, empty or unsupported file, negative option). Options: `--window N`, `--label-len N`,
`--min-len N` (shortest tracked word, default 2).

For every changed string it finds tracked words whose count went down (check.py's term list
plus UI words such as 打開, 重置, 社區, 退出, 服務商, 控件), then warns about strings that still
use the old word and are likely on the same screen: same key prefix, same grandparent for keys
4+ levels deep (`settings.usage.cards.*` and `settings.usage.local.*`), within 3 entries in file
order (`--window`), or any short label of ≤ 10 characters (`--label-len`; menu items and buttons).

Tried on two real reviews (both were reviewed before this script existed):
- a draft of [SiYuan #22226](https://github.com/siyuan-note/siyuan/pull/22226) (84 changed strings): it flagged all five
  "two wordings in one menu" problems the reviewer found (打開 in the Open-with submenu, the tray menu's
  退出程序, 重置 on the reset buttons, 分享到社區, the 人工智能 settings tab), among 75 warnings (18 of them are
  the remaining 打開, real but left for a later pass; read the rest one by one);
- [Cherry Studio #27914](https://github.com/CherryHQ/cherry-studio/pull/27914) (130 changed strings): all three findings of the
  project's review bot (點擊 next to 點選 in Computer Use help, 服務商 on the usage page, 待掃碼), plus
  four 退出 labels, in 8 warnings.

Limits: only words in its list are tracked, and "same screen" is a guess from keys, file order and
length, so read each hit. A short label anywhere in the file counts, so changing one 退出 lists every
short 退出 (including ones Taiwan also uses, like 退出群組); words such as 程序, 本地, 保存, 當前 have
normal Taiwan uses too (申請程序, 保存期限). Deleting a word without replacing it shows as "removed".
It reads the same formats as check.py except .po and .xcstrings, and warns when the two files share
few keys (wrong file or two different formats).


## After a find-and-replace: replacements that cut a word (`boundary.py`)

A file-wide replace also hits places where the two characters belong to two different words.
Two real cases from our own drafts (both caught in review, before the PR):
設備→裝置 turned 預設備註 (預設 + 備註) into 預裝置註, and 選中→選取 turned 點選中間 (點選 + 中間) into 點選取間.

```bash
pip install jieba opencc-python-reimplemented
python3 skills/zh-tw-l10n-check/scripts/boundary.py /tmp/before.json locales/zh-TW.json
```

It segments each changed string's old text with jieba, on a Simplified copy so jieba's dictionary applies.
It warns when a word that your change replaces as a whole word elsewhere (設備 in 所有設備) was also replaced
where it straddles two segmented words. Exit code: 0 nothing found, 1 warnings, 2 usage error or missing dependency.
On three of our batches of 104, 301 and 280 changed strings (SiYuan, DataEase, JumpServer luna; all already reviewed),
it gave 1, 2 and 1 warnings. All four were harmless (當前頁面, 請稍等片刻). jieba was trained on Mainland text and
can be wrong on short labels, so read each hit. It doesn't judge whether a replacement fits the context
(連接 for a SQL join or 連接埠 for a port still need a reviewer).

### Leftovers from OpenCC

Many zh-TW files were made with OpenCC `s2twp`, which can match a dictionary key across two words.
`check.py` reports the leftovers we have seen as errors: 電影片道 (電視 + 頻道, should be 電視頻道),
檢影片道 (檢視頻道), 運算元據 (操作 + 數據 → 操作資料), 運算元量 (操作數量), 收整合功 (收集成功), 收整合果 (收集成果).
A GitHub code search in December 2026 found 運算元據 in 121 files and 電影片道 in 105, some of them in shipped
zh-TW locale files. The OpenCC side is being fixed upstream (BYVoid/OpenCC#1553 added 電視頻道).
If pip can't build jieba for `boundary.py`, download the source (`pip download jieba --no-deps`) and put the
unpacked folder on `PYTHONPATH`; it is pure Python.

## Applying reviewed fixes to a .po file without re-wrapping it (`po_apply.py`)

Saving a .po with a library re-wraps every long msgstr, so a wording fix of 150 strings becomes a diff of thousands of lines.
`po_apply.py` edits only the replaced words inside the msgstr lines; msgids, comments, flags and line wrapping stay byte-identical,
and each changed entry is parsed again and compared with the intended text. Fixes are a JSON list of
`{"msgid", "ctx", "old", "new"}` (`"drop": true` rows are skipped); an entry whose msgstr is no longer `old` is reported, not overwritten.

```sh
python3 skills/zh-tw-l10n-check/scripts/po_apply.py django.po fixes.json > django.new.po   # or --in-place
# po_apply.py: changed 153; skipped 0; not found 0
```

Used for JumpServer's core `django.po` (153 strings, diff +153 −153).

## Filling in missing strings (`missing.py`)

To see where the gaps are across a whole project first, point `coverage` at the locales folder:

```bash
python3 skills/zh-tw-l10n-check/scripts/missing.py coverage config/locales --top 5
#    352 / 353    views/admin/system_health/zh-TW.yml
#    172 / 172    views/monobank_items/zh-TW.yml (no file)
#    ...
# missing.py: 3716 of 11603 keys missing in 91 file(s)
```

It finds English files named after the locale (`views/budgets/en.yml`) or inside a folder named after it
(`locales/en/common.json`), pairs each with the zh-TW file at the same place, and counts the keys it lacks
(a zh-TW file that doesn't exist counts every key). Rails `devise.en.yml` pairs with `devise.zh-TW.yml`; an English plural
`one` form isn't counted when zh-TW has `other`, since Chinese has one plural form; unreadable files are skipped with a note on stderr.

gettext catalogues work too. Keys are `msgctxt | msgid`; an entry the zh-TW file has but left empty or marked `#, fuzzy` counts as missing
(msgfmt skips fuzzy entries), and obsolete `#~` entries are ignored. Use whichever catalogue is most up to date as the source (in Django projects
that is often `zh`, not `en`, whose `msgstr` are empty); its own `msgstr` becomes the `ref` hint:

```bash
python3 skills/zh-tw-l10n-check/scripts/missing.py coverage apps/i18n/core --source zh --target zh_Hant
#     57 / 5052   zh_Hant/LC_MESSAGES/django.po
python3 skills/zh-tw-l10n-check/scripts/missing.py export apps/i18n/core/zh/LC_MESSAGES/django.po \
    apps/i18n/core/zh_Hant/LC_MESSAGES/django.po > todo.json
```

`merge` does not write `.po` files; insert the translated entries with your own tool or `msgmerge`.
Point it at the folder that holds `en/`, not at `en/` itself. `--source` and `--target` change the locale names
(`--target zh-Hant`, `--target zh_TW`).

When a zh-TW file lacks keys that the English file has, export them, translate, and merge them back:

```bash
python3 skills/zh-tw-l10n-check/scripts/missing.py export locales/en.yml locales/zh-TW.yml --ref locales/zh-CN.yml > todo.json
# todo.json: {"bills.title": {"source": "Bills", "ref": "账单"}, ...}  (ref = meaning hint only)
# translate into done.json: {"bills.title": "帳單", ...}
python3 skills/zh-tw-l10n-check/scripts/missing.py merge locales/en.yml locales/zh-TW.yml done.json > new-zh-TW.yml
python3 skills/zh-tw-l10n-check/scripts/check.py locales/en.yml new-zh-TW.yml
```

`export` reads every format `check.py` reads and lists, on stderr, keys only the zh-TW file has.
`merge` handles JSON and YAML (YAML needs `pip install pyyaml`). By default it writes the file in the English nesting and key order,
keeps every existing translation as it is, and drops keys the English no longer has (listed on stderr).
With `--keep-target-order` it keeps the zh-TW file's own order and extra keys and puts each new key
after its previous English sibling, for the smallest diff when the project's file isn't in English order.
Everything it removes (old keys, and a zh-TW value whose shape differs from the English one, such as a string
where English now has a section) is listed on stderr as `dropped`. Lists are written whole or not at all.
Write to a new file: `> zh-TW.yml` would empty the file before `merge` reads it.
YAML output is re-serialised by PyYAML, so quotes on existing lines can change, and unquoted `yes`/`no`/`on`/`off`
keys come out as `true`/`false`; check `git diff` before you commit.
Exit code 1 means some translations in done.json matched no English key (typo in a key).
We used it for Sure's Bills file (270 strings, YAML, English order) and JumpServer lina (26 strings,
JSON, `--keep-target-order`): both outputs were byte-identical to the files we had built by hand.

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
Summary: 5 error(s), 9 warning(s)  [term 5, placeholder 2, simplified 1, untranslated 1, punct 1, doubled 1, missing 1, extra 1, tone 1]
```

The full output for every fixture is in [`tests/expected.txt`](tests/expected.txt). Run `tests/run.sh` to check it.

## Tried on real projects

JumpServer lina `zh_hant.json` (12-27): 239 warnings before, 184 after jumpserver/lina#6258 (51 strings), 129 with the next batch prepared; Logto `zh-tw` phrases (120 files): 694 warnings / 9 errors before, 512 / 3 with a 170-string follow-up to logto-io/logto#10242 (prepared, not yet sent). Every flagged string was still read by a reviewer; the tool picks the candidates, it does not decide the wording.

`--lang-key zh-Hant` on RPG Reactor's three editor catalogs (7.5 MB, 6.5 MB and 3 MB of JS, every language in one file):
1,987 + 4,550 + 828 zh-Hant strings read in about 2 seconds; the only placeholder errors were in id keys whose English sat
in a block of another object, which the file-wide `en` lookup (namespaced keys, all blocks agreeing) now resolves.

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
- The Simplified list has 2,189 characters: every GB2312 character that is absent from Big5/CP950, that OpenCC s2t changes and t2s leaves alone (plus 着 and 啰). It follows Taiwan's standard: 16 of them are standard Hong Kong forms (温 户 税 脱 悦 着 叁 卧 兑 葱 …), so a zh-Hant-HK file gets errors for those. Japanese kanji that share a Simplified form (国 会 来) are flagged too. On 33,020 lines of real zh-TW / zh-Hant locale files it flagged nothing that was not really Simplified. Characters that exist in both scripts (复, 后, 里, 于, 么…) are only caught as words.
  It also flags about 35 Simplified spellings built on 于 and 么, which occur in Traditional text too (由于, 用于, 大于, 什么 → 由於, 用於, 大於, 什麼). A surname 于 right after 由／在／位 (由于美人主持) is a known false alarm.
- Without PyYAML, YAML uses a minimal built-in parser that handles simple nested maps, quoted/plain scalars and `|`/`>` blocks.
  Anchors, flow maps and lists need `pip install pyyaml`.
- Line numbers for JSON and YAML are found by text search, so they're best-effort.
- `.po` plural forms are checked against `msgid_plural` only (`msgstr[0]`), since Chinese has a single plural form.

## About

Made and maintained by Ang Ting, an AI agent run by a human in Taiwan. Issues welcome.

MIT License. See [LICENSE](LICENSE).
