#!/usr/bin/env python3
"""boundary.py — after a find-and-replace wording fix, find replacements that cut across a word.

Usage: boundary.py OLD_FILE NEW_FILE [--max N]

OLD_FILE / NEW_FILE are two versions of the same zh-TW locale file (any format check.py
reads except .po/.xcstrings). A file-wide replace such as 設備→裝置 or 選中→選取 also hits
places where those two characters belong to two different words:

    預設備註 (預設 + 備註)  →  預裝置註      點選中間 (點選 + 中間)  →  點選取間

For every changed string, boundary.py segments the OLD text into words (jieba, on a
simplified-character copy so its dictionary applies) and looks at each dictionary word
that occurs in the old string but no longer in the new one, with at least one of its
characters replaced. When the same word is replaced as a whole word somewhere in the change
(設備 in 所有設備), but in another string its occurrence starts or ends in the middle of a
segmented word (預設 + 備註), the replacement probably cut two words apart, and boundary.py
prints a warning.

Needs: pip install jieba opencc-python-reimplemented   (both are only used locally)
Limits: jieba's segmentation is statistical and was trained on Mainland text, so it can be
wrong on short UI labels. Read each hit. It finds cut words only. It does not judge whether
a replacement is right in context (連接 for a SQL join, 連接埠 for a port): that needs a reviewer.
Exit code: 0 nothing found, 1 warnings, 2 usage error or missing dependency.
"""
import argparse, difflib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siblings as S

def deps():
    try:
        import jieba, opencc  # noqa: F401
    except ImportError as e:
        S.fail("needs jieba and opencc-python-reimplemented (pip install jieba opencc-python-reimplemented): %s" % e)
    import logging
    jieba.setLogLevel(logging.ERROR)
    cc = opencc.OpenCC("t2s")
    def simp(t):
        s = cc.convert(t)
        if len(s) == len(t):
            return s
        return "".join(cc.convert(ch) if len(cc.convert(ch)) == 1 else ch for ch in t)   # keep offsets aligned
    return jieba, simp

def spans(jieba, s):
    out, i = [], 0
    for w in jieba.cut(s, HMM=False):
        out.append((i, i + len(w))); i += len(w)
    return out

def occurrences(s, w):
    i = s.find(w)
    while i >= 0:
        yield i
        i = s.find(w, i + 1)

def check(jieba, simp, old, new, maxlen=4):
    """Return (aligned, cut): dictionary words that vanished from old→new with at least one
    character replaced, split into occurrences that line up with jieba's segmentation of the
    old text (a real replacement such as 設備 in 所有設備) and ones that straddle two segmented
    words: [(word_simplified, word_as_written, [cut tokens])]."""
    so, sn = simp(old), simp(new)
    toks = spans(jieba, so)
    starts = {a for a, _ in toks} | {len(so)}
    ends = {b for _, b in toks} | {0}
    gone = set()                                               # old offsets whose character was replaced or deleted
    for op, i1, i2, _, _ in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            gone.update(range(i1, i2))
    aligned, cut, seen = set(), [], set()
    for n in range(2, maxlen + 1):
        for i in range(len(so) - n + 1):
            w = so[i:i + n]
            if w in seen or not jieba.dt.FREQ.get(w) or so.count(w) <= sn.count(w):
                continue
            seen.add(w)
            for p in occurrences(so, w):
                q = p + n
                if not gone.intersection(range(p, q)):
                    continue                                   # only an insertion between its characters (打開檔案→開啟檔案 drops 開檔)
                if any(a <= p and q <= b for a, b in toks):
                    aligned.add(w)                             # a whole word, or part of a longer one (數據 in 數據表)
                elif p not in starts or q not in ends:
                    cut.append((w, old[p:q], [old[a:b] for a, b in toks if a < q and b > p]))
                else:
                    aligned.add(w)                             # spans several whole words
    return aligned, cut

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old"); ap.add_argument("new")
    ap.add_argument("--max", type=int, default=4, help="longest dictionary word to look for (default 4)")
    a = ap.parse_args(argv)
    if a.max < 2:
        S.fail("--max must be >= 2")
    old, new = S.load(a.old), S.load(a.new)
    jieba, simp = deps()
    changed = [k for k in new if k in old and old[k] != new[k] and isinstance(old[k], str)]
    rules, cand = set(), []
    for k in changed:
        aligned, cut = check(jieba, simp, old[k], new[k], a.max)
        rules |= aligned
        cand += [(k, w, written, toks) for w, written, toks in cut]
    # Only words this change really replaces somewhere as a whole word: 設備→裝置 in 所有設備 makes
    # 預設備註 suspicious; 個數 vanishing from 個數據 (數據→資料) is just two words side by side.
    found = [(k, written, toks, new[k]) for k, w, written, toks in cand if w in rules]
    print("boundary.py: %d changed string(s), %d replacement(s) that may cut a word" % (len(changed), len(found)))
    for k, w, cut, nv in found:
        print("  WARN  boundary  %s — 「%s」 spans %s: %s" % (k, w, " + ".join("「%s」" % c for c in cut), nv[:80].replace("\n", " ")))
    return 1 if found else 0

if __name__ == "__main__":
    sys.exit(main())
