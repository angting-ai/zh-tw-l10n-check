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
overwritten). Plural entries and entries without a blank line between them are reported,
not edited. CRLF line endings and a UTF-8 BOM are kept. A replaced word may cross a wrapped line ("…介" / "面…"). The result goes to
stdout (or back into FILE.po with --in-place); the summary goes to stderr.
Exit 0 when every row was applied, 1 when some were skipped or not found, 2 on bad input.
"""
import difflib, json, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check as C


LINE_OK = re.compile(r'^\s*(?:msgstr(?:\[0\])?\s+)?"(?:[^"\\]|\\.)*"\s*$')


def esc(t):
    """Text as it is written inside a .po string literal."""
    return t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")


def entries_of(block):
    src, tgt = C.load_po(block + "\n")
    return src, tgt


def toks(t):
    """Split escaped text into units a line break may fall between (never inside \\" or \\n)."""
    return re.findall(r'\\.|.', t, re.S)


def apply_row(lines, s, old, new):
    """lines: block lines; s: index of the msgstr line. Returns new lines or None."""
    seg = lines[s:]
    old, new = esc(old), esc(new)
    cur = old          # the msgstr as edited so far; edits go right to left, so i1/i2 stay valid
    for op, i1, i2, j1, j2 in reversed(difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()):
        if op == "equal":
            continue
        a, c = old[i1:i2], new[j1:j2]
        for w in range(1, 13):             # widen the anchor until it occurs exactly once in this msgstr
            L, R = cur[max(0, i1 - w):i1], cur[i2:i2 + w]
            if cur.count(L + a + R) == 1 or (i1 - w <= 0 and i2 + w >= len(cur)):
                break
        cur = cur[:i1] + c + cur[i2:]
        hit = [k for k, l in enumerate(seg) if (L + a + R) in l]
        if len(hit) == 1 and seg[hit[0]].count(L + a + R) == 1:
            seg[hit[0]] = seg[hit[0]].replace(L + a + R, L + c + R)
            continue
        # the text crosses a wrapped line: allow `"` newline `"` between escape units
        pat = '(?:"\n\\s*")?'.join(re.escape(u) for u in toks(L + a + R))
        joined = "\n".join(seg)
        m = list(re.finditer(pat, joined))
        if len(m) != 1:
            return None
        brk = re.search('"\n\\s*"', m[0].group(0))
        joined = joined[:m[0].start()] + L + c + (brk.group(0) if brk and R else "") + R + joined[m[0].end():]
        seg = joined.split("\n")
    if not all(LINE_OK.match(l) for l in seg if l.strip()):
        return None
    return lines[:s] + seg


def main():
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2 or any(f != "--in-place" for f in flags):
        print(__doc__, file=sys.stderr); return 2
    po_path, fx = args
    try:
        raw = open(po_path, "rb").read()
        rows = json.load(open(fx, encoding="utf-8"))
    except (OSError, ValueError) as x:
        print("po_apply.py: %s" % x, file=sys.stderr); return 2
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        print("po_apply.py: UTF-16 files are not supported", file=sys.stderr); return 2
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    want = {}
    for r in rows:
        if r.get("drop") or r.get("new") == r.get("old"):
            continue
        key = ((r["ctx"] + " | ") if r.get("ctx") is not None else "") + r["msgid"]
        if key in want and want[key]["new"] != r["new"]:
            print("po_apply.py: two different fixes for %r" % key[:70], file=sys.stderr); return 2
        want[key] = r
    parts = re.split(r"(\n[ \t]*\n)", text)          # blocks and the blank lines between them
    done, skipped = set(), []
    for bi in range(0, len(parts), 2):
        b = parts[bi]
        src, tgt = entries_of(b)
        hits = [k for k in src if k in want]
        if not hits:
            continue
        key = hits[0]; r = want[key]
        if len(src) > 1:
            skipped += [(k, "entries not separated by a blank line") for k in hits]; continue
        if re.search(r"^\s*msgstr\[[1-9]", b, re.M):
            skipped.append((key, "plural entry (msgstr[1..]) not supported")); continue
        if tgt.get(key, ("",))[0] != r["old"]:
            skipped.append((key, "msgstr is not 'old' any more")); continue
        lines = b.split("\n")
        s = next((i for i, l in enumerate(lines) if re.match(r"\s*msgstr(\[0\])?\s", l)), None)
        nl_ = apply_row(lines, s, r["old"], r["new"]) if s is not None else None
        nb = "\n".join(nl_) if nl_ else None
        ok = False
        if nb is not None:
            s2, t2 = entries_of(nb)
            ok = list(s2) == list(src) and all(s2[k][0] == src[k][0] for k in src) and t2.get(key, ("",))[0] == r["new"]
        if ok:
            parts[bi] = nb; done.add(key)
            if re.search(r"^#,.*fuzzy", b, re.M):
                print("  note: %s is #, fuzzy (msgfmt ignores it)" % key[:70], file=sys.stderr)
        else:
            skipped.append((key, "could not place the change exactly"))
    missing = [k for k in want if k not in done and k not in dict(skipped)]
    out = "".join(parts).replace("\n", nl)
    data = ("\ufeff" if bom else "") + out
    if "--in-place" in flags:
        open(po_path, "w", encoding="utf-8", newline="").write(data)
    else:
        sys.stdout.buffer.write(data.encode("utf-8"))
    print("po_apply.py: changed %d; skipped %d; not found %d" % (len(done), len(skipped), len(missing)), file=sys.stderr)
    for k, why in skipped:
        print("  skipped %s: %s" % (k[:70], why), file=sys.stderr)
    for k in missing:
        print("  not found %s" % k[:70], file=sys.stderr)
    return 0 if not skipped and not missing else 1


if __name__ == "__main__":
    sys.exit(main())
