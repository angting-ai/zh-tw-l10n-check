#!/usr/bin/env python3
"""siblings.py — after a wording fix, find sibling strings that still use the old word.

Usage: siblings.py OLD_FILE NEW_FILE [--window N] [--min-len 2]

OLD_FILE / NEW_FILE are two versions of the same zh-TW locale file (before and after
your change; any format check.py reads except .po/.xcstrings). For every changed string
it finds words whose count went down (點擊→點選, 服務商→供應商, 控件→控制項; from check.py's
term list plus a few UI words such as 打開, 重置, 社區),
then warns about strings that still contain the old word and are siblings of the changed
one: same key prefix (everything before the last '.' / '_') or, for keys 4+ levels deep, the
same grandparent (settings.usage.cards.x and settings.usage.local.y), within N entries of it in
file order (default 3, i.e. the same menu or dialog in most files), or anywhere in the file
if it is a short label (≤ 10 characters: menu items and buttons are what users compare).

Why: reviewers of wording PRs mostly flag "this menu now says 開啟 here and 打開 next to
it", not wrong words. Limits: only words in its list are tracked; it can't know which
strings share a screen beyond key prefix, file order and label length, so read each hit.
Exit code: 0 nothing found, 1 siblings found (read each one; not every hit needs a change), 2 usage error
(unreadable, empty or unsupported file).
Keys of .strings files are often whole English sentences, so 'same prefix' means little there.
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check as C

def fail(msg):
    print("%s: error: %s" % (os.path.basename(sys.argv[0]) or "siblings.py", msg), file=sys.stderr)
    sys.exit(2)

def load(path):
    fmt = C.EXT.get(os.path.splitext(path)[1].lower())
    if fmt not in C.LOADERS:
        fail("unsupported format (use .json, .yml, .strings, .xml, .ts/.js): %s" % path)
    try:
        text = C.read_text(path)
        if not text.strip():
            fail("the file is empty: %s" % path)
        return {k: v for k, (v, _) in C.LOADERS[fmt](text).items()}
    except SystemExit:
        raise
    except Exception as e:
        fail("cannot read %s: %s" % (path, str(e).splitlines()[0] if str(e) else type(e).__name__))

# Words a wording fix commonly replaces: check.py's TERMS plus words that are fine in some
# Taiwan contexts but are what reviewers ask to keep consistent inside one UI.
EXTRA = {"打開": "開啟", "社區": "社群", "內核": "核心", "退出": "結束", "程序": "程式", "重置": "重設",
         "添加": "新增", "當前": "目前", "本地": "本機", "配置": "設定", "控件": "控制項", "服務商": "供應商",
         "掃碼": "掃描", "拖拽": "拖曳", "獲取": "取得", "人工智能": "人工智慧", "功能表": "選單",
         "提供商": "供應商", "點擊": "點選", "保存": "儲存"}
# Compounds that contain a replaced word but are standard Taiwan usage.
ALLOW = {"用戶": ["用戶端"], "程序": ["處理程序"], "配置": ["版面配置"], "本地": ["本地化"]}

def count(text, w):
    n = text.count(w)
    for a in ALLOW.get(w, []):
        n -= text.count(a)
    return n

def suggestions(w):
    out = [x for x in re.split(r"[／/]", C.TERMS[w][0]) if x] if w in C.TERMS else []
    if w in EXTRA and EXTRA[w] not in out:
        out.append(EXTRA[w])
    return out

def pairs(old, new, words):
    """Tracked words whose count went down in this string, with what replaced them:
    the word's own Taiwan suggestion if its count went up, else 'removed'."""
    out = set()
    for w in words:
        if count(old, w) > count(new, w):
            up = [x for x in suggestions(w) if new.count(x) > old.count(x)]
            out.add((w, "/".join(up) if up else None))
    return out

def prefix(k):
    m = re.match(r"(.*)[._]", k)
    return m.group(1) if m else None

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old"); ap.add_argument("new")
    ap.add_argument("--window", type=int, default=3, help="entries before/after in file order that count as the same screen (default 3)")
    ap.add_argument("--min-len", type=int, default=2, help="shortest tracked word (default 2)")
    ap.add_argument("--label-len", type=int, default=10,
                    help="a string this short is treated as a UI label (menu item, button) and checked file-wide")
    a = ap.parse_args(argv)
    old, new = load(a.old), load(a.new)
    words = [w for w in sorted(set(C.TERMS) | set(EXTRA), key=lambda x: (-len(x), x)) if len(w) >= a.min_len]
    if a.window < 0 or a.label_len < 0 or a.min_len < 1:
        fail("--window and --label-len must be >= 0, --min-len >= 1")
    keys = list(new); pos = {k: i for i, k in enumerate(keys)}
    common = [k for k in keys if k in old]
    if keys and old and len(common) < 0.5 * min(len(keys), len(old)):
        print("siblings.py: warning: only %d of %d keys are in both files — wrong file, renamed keys, or two different formats?" % (len(common), len(keys)), file=sys.stderr)
    changed = [k for k in keys if k in old and old[k] != new[k]]
    found = []
    seen = set()
    for k in changed:
        for w_old, w_new in sorted(pairs(old[k], new[k], words), key=lambda p: p[0]):
            for s in keys:
                if s == k or count(new[s], w_old) <= 0:
                    continue
                near = abs(pos[s] - pos[k]) <= a.window
                same = prefix(s) is not None and prefix(s) == prefix(k)
                g1, g2 = prefix(prefix(s) or ""), prefix(prefix(k) or "")
                page = s.count(".") >= 3 and g1 is not None and g1 == g2   # same page: settings.usage.*
                label = len(new[s]) <= a.label_len and len(new[s].strip()) > 0
                if not (near or same or page or label) or (s, w_old) in seen:
                    continue
                seen.add((s, w_old))
                found.append((s, w_old, w_new, k, "next to" if near else "same prefix as" if same else "same page as" if page else "short label, like"))
    print("siblings.py: %d changed string(s), %d sibling(s) still using a replaced word" % (len(changed), len(found)))
    for s, w_old, w_new, k, why in found:
        did = "changed to 「%s」" % w_new if w_new else "removed"
        print("  WARN  sibling  %s — still 「%s」 (%s in %s, %s it): %s" % (s, w_old, did, k, why, new[s][:80].replace("\n", " ")))
    return 1 if found else 0

if __name__ == "__main__":
    sys.exit(main())
