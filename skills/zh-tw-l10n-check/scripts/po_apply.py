#!/usr/bin/env python3
"""Apply reviewed wording fixes to a gettext .po file, changing only the replaced words.

Rewriting a .po with a library re-wraps every long msgstr, so a 150-string wording fix turns
into a diff of thousands of lines that nobody wants to review. po_apply.py edits the msgstr
lines in place instead: msgids, comments, flags, line wrapping and every other byte stay as
they were, and each changed entry is parsed again and compared with the intended text.

  po_apply.py FILE.po FIXES.json [--in-place]

FIXES.json is a list of {"msgid": ..., "ctx": msgctxt or null, "old": current msgstr,
"new": wanted msgstr}; rows with "drop": true are skipped. An entry is changed only when its
current msgstr is exactly "old" (so a file that moved on since the review is reported, not
overwritten). A replaced word may cross a wrapped line ("…介" / "面…"). The result goes to
stdout (or back into FILE.po with --in-place); the summary goes to stderr.
Exit 0 when every row was applied, 1 when some were skipped or not found, 2 on bad input.
"""
import difflib, json, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check as C


def entry_of(block):
    src, tgt = C.load_po(block + "\n")
    return next(iter(tgt.items()), (next(iter(src), None), ("", None)))


def apply_row(lines, s, old, new):
    """lines: block lines; s: index of the msgstr line. Returns new lines or None."""
    seg = lines[s:]
    for op, i1, i2, j1, j2 in reversed(difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()):
        if op == "equal":
            continue
        a, c = old[i1:i2], new[j1:j2]
        for w in range(1, 9):              # widen the anchor until it is unique in this msgstr
            L, R = old[max(0, i1 - w):i1], old[i2:i2 + w]
            if sum(l.count(L + a + R) for l in seg) <= 1:
                break
        hit = [k for k, l in enumerate(seg) if (L + a + R) in l]
        if len(hit) == 1 and seg[hit[0]].count(L + a + R) == 1:
            seg[hit[0]] = seg[hit[0]].replace(L + a + R, L + c + R)
            continue
        # the text crosses a wrapped line: allow `"` newline `"` between any two characters
        pat = '(?:"\n")?'.join(re.escape(ch) for ch in (L + a + R))
        joined = "\n".join(seg)
        m = list(re.finditer(pat, joined))
        if len(m) != 1:
            return None
        brk = '"\n"' if '"\n"' in m[0].group(0) and R else ""
        joined = joined[:m[0].start()] + L + c + brk + R + joined[m[0].end():]
        seg = joined.split("\n")
    return lines[:s] + seg


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__, file=sys.stderr); return 2
    po_path, fx = args
    try:
        text = C.read_text(po_path) if hasattr(C, "read_text") else open(po_path, encoding="utf-8").read()
        rows = json.load(open(fx, encoding="utf-8"))
    except (OSError, ValueError) as x:
        print("po_apply.py: %s" % x, file=sys.stderr); return 2
    want = {}
    for r in rows:
        if r.get("drop") or r.get("new") == r.get("old"):
            continue
        key = ((r["ctx"] + " | ") if r.get("ctx") else "") + r["msgid"]
        want[key] = r
    blocks = text.split("\n\n")
    done, skipped = set(), []
    for bi, b in enumerate(blocks):
        key, (val, _) = entry_of(b)
        r = want.get(key)
        if not r:
            continue
        if val != r["old"]:
            skipped.append((key, "msgstr is not 'old' any more")); continue
        lines = b.split("\n")
        s = next((i for i, l in enumerate(lines) if l.lstrip().startswith("msgstr")), None)
        nl = apply_row(lines, s, r["old"], r["new"]) if s is not None else None
        nb = "\n".join(nl) if nl else None
        if nb is not None and entry_of(nb)[1][0] == r["new"]:
            blocks[bi] = nb; done.add(key)
        else:
            skipped.append((key, "could not place the change exactly"))
    missing = [k for k in want if k not in done and k not in dict(skipped)]
    out = "\n\n".join(blocks)
    if "--in-place" in sys.argv:
        open(po_path, "w", encoding="utf-8").write(out)
    else:
        sys.stdout.write(out)
    print("po_apply.py: changed %d; skipped %d; not found %d" % (len(done), len(skipped), len(missing)), file=sys.stderr)
    for k, why in skipped:
        print("  skipped %s: %s" % (k[:70], why), file=sys.stderr)
    for k in missing:
        print("  not found %s" % k[:70], file=sys.stderr)
    return 0 if not skipped and not missing else 1


if __name__ == "__main__":
    sys.exit(main())
