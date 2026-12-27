---
name: zh-tw-l10n-check
description: Check Traditional Chinese (Taiwan; zh-TW, zh-Hant, zh_TW) translation files before opening or while reviewing a localization PR. Finds broken placeholders, Simplified Chinese characters, Mainland-China wording written in Traditional script (視頻, 默認, 軟件, 服務器…), wording that differs from what the project's existing zh-TW files mostly use (金鑰/密鑰, 共享/共用), untranslated strings, and missing/extra keys in JSON, YAML, Apple .strings/.xcstrings, gettext .po, Android strings.xml, .NET .resx and JS/TS locale modules (.ts/.js export default objects), plus JS/TS/JSON files that hold every language in one place (--lang-key zh-Hant). Use when adding or editing zh-TW/zh-Hant strings, reviewing a zh-TW PR, or when a maintainer asks for a Taiwan wording check.
---

# zh-TW localization check

A first-pass checker for Traditional Chinese (Taiwan) translations. It catches
the mechanical problems that make a zh-TW PR look careless. It is **not** a native
speaker: it can't judge tone, accuracy or context, so you still read every warning.

## When to use

- Before opening a PR that adds or changes zh-TW / zh-Hant / zh_TW strings.
- When reviewing someone else's zh-TW translation PR.
- When a maintainer asks "can you check the Taiwan wording?".

## Steps

1. **Find the locale files.** Look for the source locale (usually `en`) and the
   Taiwan one: `zh-TW.json`, `zh_TW.po`, `zh-Hant.lproj/Localizable.strings`,
   `values-zh-rTW/strings.xml`, `config/locales/zh-TW.yml`, `Localizable.xcstrings`, …
   e.g. `git ls-files | grep -iE 'zh[-_]?(tw|hant)'`.
   If the project only has `zh-CN`/`zh-Hans`, don't run this on it — it's a different locale.
2. **Run the script** (Python 3, no dependencies). It is `scripts/check.py` inside this skill's
   folder (the folder containing this SKILL.md, e.g. `.claude/skills/zh-tw-l10n-check/`), not in the
   project. Run it from the project root with the script's full path; the locale paths are the project's:
   ```bash
   CHECK=/path/to/skills/zh-tw-l10n-check/scripts/check.py   # this skill's folder
   python3 "$CHECK" locales/en.json locales/zh-TW.json
   python3 "$CHECK" config/locales/en.yml config/locales/zh-TW.yml
   python3 "$CHECK" en.lproj/Localizable.strings zh-Hant.lproj/Localizable.strings
   python3 "$CHECK" res/values/strings.xml res/values-zh-rTW/strings.xml
   python3 "$CHECK" po/zh_TW.po                       # msgid vs msgstr
   python3 "$CHECK" Localizable.xcstrings --xcstrings-lang zh-Hant
   # one file per screen (locales/en/*.json): check one, compare its terms with the others
   python3 "$CHECK" locales/en/chat.json locales/zh-Hant/chat.json \
     --also locales/en/settings.json locales/zh-Hant/settings.json
   # the project's own word list (e.g. from its translation issue): agent = 代理 ! 代理人
   python3 "$CHECK" locales/en/chat.json locales/zh-Hant/chat.json --glossary glossary.txt
   # adding strings to a project that already has zh-TW files: follow the wording it uses most
   python3 "$CHECK" locales/en/new.json locales/zh-Hant/new.json --majority locales/zh-Hant/
   python3 "$CHECK" zh-TW.json --keys-as-source --context-sep "|"   # keys are the English source text (i18next natural keys, gettext-style JSON)
   python3 "$CHECK" src/i18n/strings.js --lang-key zh-Hant          # one JS/TS/JSON file holds every language: { en: '…', 'zh-Hant': '…' } per string, or "zh-Hant": { … } blocks
   ```
   The format comes from the file extension; override it with `--format json|yaml|strings|xcstrings|po|android`.
   Add `--json` for machine-readable output. The exit code is 1 if there is any error.
3. **Fix every ERROR.** A placeholder mismatch can crash the app or show raw `{name}`;
   Simplified characters and clear Mainland terms (視頻, 默認, 軟件, 屏幕, 服務器…) are wrong for zh-TW.
4. **Read each WARN in context and decide.** Terms like 用戶, 保存, 數據, 設置, 登錄 and 運行 are
   sometimes correct in Taiwan (保存期限, 設置路標, 行星運行, 商標登錄, 統計數據, 餐廳菜單). "English left inside the translation" means a phrase copied from the source was not translated (外部知識庫, not external knowledge) — translate it unless it is a name the user sees in English elsewhere (a menu of another program, a service name). Untranslated warnings may be product
   names. Missing keys usually fall back to the source language, so check whether the project wants them
   all translated. A `consistency` warning is right to differ when the English word has two roles:
   a button and a status (Open → 開啟 / 開啟中), or different nouns (Next → 下一步 / 下一則). Matching ignores
   case and trailing punctuation; `.po` msgctxt and `--context-sep` contexts are kept apart. Files given
   with `--also` are only used for this comparison (run the script on each of them for the other checks),
   and only groups that include the main file are reported; turn it off with `--no-consistency`.
   Don't "fix" a warning you can't justify.
   Record each warning you read and keep on purpose in an accepted file, one per line:
   `CATEGORY<TAB>KEY<TAB>TEXT<TAB>REASON` (TEXT is part of the message, e.g. the flagged word; the reason is required).
   Run again with `--accepted accepted.tsv`: those warnings are hidden and counted, so what is left is what you
   haven't decided yet. Errors can't be accepted. A line that no longer matches is reported on stderr, so
   the file stays honest when the strings change.
5. Fix only lines you touched or were asked about. Don't reformat the whole file or change keys.
6. Run the script again and include the summary line in the PR description.

## What it checks

| Category | Level | What |
|---|---|---|
| placeholder | error | `{name}`, `{{name}}`, `%{name}`, `%s %d %@ %1$s`, `%(name)s`, Chrome `$NAME$`, ICU argument names, HTML/XML tags: anything missing or added compared with the source |
| simplified | error | 2,189 Simplified-only characters (every GB2312 character absent from Big5/CP950 that OpenCC s2t changes; Taiwan standard, so HK forms such as 温 户 税 are flagged too; 着 included), plus ~35 Simplified spellings built on 于 and 么, whose characters also occur in Traditional text (由于, 用于, 大于, 什么 → 由於, 用於, 大於, 什麼). A surname 于 right after 由／在／位 (由于美人主持) is a known false alarm |
| term | error/warn | Mainland wording in Traditional script, with the Taiwan alternative |
| untranslated | warn | Same as the source and contains two or more English words |
| code-value | warn | The source names values a program parses (`backticked` names; in sentences about columns, rows, values or labels also quoted values and lists like "Buy, Sell or Dividend") and the translation drops the English. Keep them: Buy（買入） |
| punct | warn | ASCII `, ; : ! ?` between Chinese characters; a spaced dash (` — `, ` – `, ` - `, ` -- `) between Chinese characters; ASCII `"…"` around Chinese text (use 「…」); `&` between Chinese words (use 與 or 和) |
| glossary | warn | With `--glossary FILE`: a string whose English has a listed word but whose Chinese has none of the project's terms, or has a word to avoid. One rule per line: `agent = 代理, 代理程式 ! 代理人, 智能體` (any expected term is enough; full-width ＝ ！ ， 、 work; a line starting with `#`, or ` # ` and what follows, is a comment). English matching ignores case and extra spaces and takes plurals in -s/-es/-ies; `{agent}`-style placeholders, file names (`agent-player.db`) and hyphenated words (`multi-agent`) don't count. The Chinese side is a plain substring test, so 代理人 also contains 代理: list it after `!` to catch it. Only the main target is checked, not `--also` files |
| consistency | warn | The same short English label (up to three words, e.g. `Save`, `Main agent`) translated two or more ways, within the file and across the files given with `--also SOURCE TARGET` |
| majority | warn | With `--majority REFERENCE` (file or folder, repeatable): the target uses one of two normal Taiwan wordings (金鑰／密鑰, 共享／共用, 供應商／提供者, 執行個體／實例, 排程／時間表, 輕觸／點選 …) that the project's existing zh-TW files rarely use: the other one appears at least 3 times and 3× as often. A folder scan reads only zh-TW/zh-Hant paths and skips the target; a named file is always counted, so compare with the version before your edit. `--majority-groups FILE` adds groups, one `App, 應用程式 ! App Store` per line (after `!`: phrases not to count). It counts characters, not meaning: 密鑰 for "secret" beside 金鑰 for "key" is a deliberate difference, so read each warning |
| tone | warn | The file mixes 您 and 你 |
| missing / extra | warn | Keys in only one of the two files. A missing plural `one`/`few` key is ignored when `other` exists, because Chinese uses only `other` |

## Taiwan wording guidance

- **Follow the project's existing wording** when two Taiwan words are both fine (金鑰 or 密鑰, 共享 or 共用): run with `--majority`. Also grep the project's zh-TW file for the exact phrase before writing a compound: after merging, maintainers rewrote 頁首頁尾 → 頁首及頁尾, 頁面設定 → 版面設定 and 適合資料 → 符合資料 to match their own wording.
- **After changing wording in an existing file**, run `scripts/siblings.py BEFORE AFTER` (BEFORE from the target branch, not HEAD) to find strings on the same screen that still use the word you replaced; exit 1 means read each hit, not that all must change.
- **After a file-wide find-and-replace** (設備→裝置, 選中→選取), run `scripts/boundary.py BEFORE AFTER` (needs `pip install jieba opencc-python-reimplemented`) to catch replacements that cut across two words (預設備註 → 預裝置註).
- **Filling in missing strings:** `scripts/missing.py coverage LOCALES_DIR --top 10` shows which zh-TW files lack the most keys across the project; then `scripts/missing.py export EN TARGET [--ref zh-CN] > todo.json`, translate into `{"key": "譯文"}`, then `scripts/missing.py merge EN TARGET done.json > new` (JSON/YAML; `--keep-target-order` for the smallest diff). Run `check.py` on the result. For gettext, `coverage DIR --source zh --target zh_Hant` and `export` read `.po` (keys `msgctxt | msgid`, empty msgstr counts as missing); `merge` doesn't write `.po`.
- **Keep values the app parses in English.** When a hint tells users what to type (CSV column values, commands, enum names such as `Dividend`, `Buy`, `Sell`), keep the accepted English token and add the Chinese in brackets: `Dividend（股利）`. Translating the token makes the user's input fail validation. Check the model or parser before translating such hints; no checker can tell.
- **Be consistent with 您 / 你.** Most apps use 您 in UI text. Follow the existing file and don't mix the two.
- **Use full-width punctuation in Chinese sentences:** ，。：；！？「」（）. Use 「」 for quotes, not “”.
  Keep ASCII inside code, placeholders, URLs, keyboard shortcuts and file names.
- **Spacing:** follow the project's existing style for spaces between Chinese and Latin text or numbers.
  If there is no style, don't change it.
- **Use the platform's official terms.** Apple, Google/Android, Microsoft and the app stores publish zh-TW
  terminology, e.g. 設定, 通知, 帳號, 登入, 檔案, 資料夾, 螢幕, 影片, 應用程式, 下載, 解除安裝.
  If the project already has a glossary or a term it uses consistently, follow that instead.
- Common Taiwan IT wording: 軟體, 程式, 伺服器, 網路, 資料庫, 預設, 連結, 列印, 記憶體, 快取, 外掛程式,
  介面, 搜尋, 匯入／匯出, 重新整理, 載入, 欄位, 使用者.
- Don't use OpenCC-style character conversion from zh-CN as a translation. It produces 視頻/默認/軟件.

## PR etiquette

- **Say whether a human native speaker reviewed it.** For example: "Checked with zh-tw-l10n-check; not yet
  reviewed by a native Taiwanese speaker." Don't imply a review that didn't happen.
- Read and follow the project's CONTRIBUTING guide and any **AI / LLM contribution policy**. If AI-assisted PRs
  aren't allowed, don't open one.
- Keep the PR focused: translation changes only, with no unrelated formatting churn. Explain any wording choice
  that differs from the existing file.
- If the project translates through a platform (Crowdin, Weblate, Transifex, Pontoon), contribute there
  instead of editing the files directly, unless maintainers say otherwise.
