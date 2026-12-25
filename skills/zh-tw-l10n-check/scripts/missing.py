#!/usr/bin/env python3
"""List the strings a zh-TW file is missing, then merge the translations back.

  missing.py export SOURCE TARGET [--ref REF] > todo.json
      Keys that SOURCE has and TARGET lacks, in SOURCE order:
      {"key": {"source": "...", "ref": "..."}}. --ref adds another locale's
      text (for example zh-CN) as a meaning hint. Reads every format check.py
      reads. Also prints, on stderr, TARGET keys that SOURCE no longer has.

  missing.py coverage DIR [--source en] [--target zh-TW] [--top N]
      Walks DIR for SOURCE locale files, either named after the locale
      (views/budgets/en.yml, en.json) or inside a folder named after it
      (locales/en/common.json), pairs each with the TARGET file at the same
      place, and prints how many keys each TARGET file lacks, largest first,
      then the total. A TARGET file that doesn't exist counts every key;
      Rails-style devise.en.yml pairs with devise.zh-TW.yml; an English
      plural "one" form is not counted when the target has "other"
      (Chinese has one plural form); unreadable files are skipped on stderr.
      Use it to pick the next batch; export does the per-file work.

  gettext .po: keys are "msgctxt | msgid". export takes every msgid of SOURCE
      (an en/ or zh/ catalogue, or a .pot) that TARGET has no msgstr for,
      including entries TARGET has but left empty or marked "#, fuzzy" (msgfmt
      skips those); the source text is the (singular) msgid and SOURCE's own
      non-fuzzy msgstr, if any, becomes "ref". A plural entry counts once. coverage pairs
      locale/zh/LC_MESSAGES/django.po with locale/zh_Hant/LC_MESSAGES/django.po
      (--source zh --target zh_Hant). merge does not write .po: insert the
      entries with your own tool or msgmerge.

  missing.py merge SOURCE TARGET done.json > new_target
      done.json is {"key": "translation"} for the keys you translated.
      Writes TARGET again with SOURCE's nesting and key order: existing
      translations are kept as they are, new ones are filled in, and keys
      SOURCE no longer has are dropped (listed on stderr). JSON and YAML only.
      A TARGET value whose shape differs from SOURCE's (string vs. section) is
      replaced and listed as dropped. Lists are written whole or not at all.
      A missing or empty TARGET starts from nothing. Write to a new file:
      redirecting onto TARGET itself empties it before it is read.
      YAML output is re-serialised by PyYAML, so quoting of existing lines can
      change (with --keep-target-order, one-line values that didn't change are
      written back as TARGET had them); JSON keeps 2-space indent unless --indent.
      --keep-target-order keeps TARGET's own order and extra keys and puts each
      new key after its previous SOURCE sibling: use it when the project's file
      isn't in SOURCE order and you want the smallest diff.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check as C

def is_po(path):
    return C.EXT.get(os.path.splitext(path)[1].lower()) == "po"

def load_po_pair(path):
    """gettext: ({key: msgid}, {key: msgstr} for translated entries). key is "msgctxt | msgid"."""
    s, t = C.load_po(C.read_text(path), skip_fuzzy=True, singular=True)
    return ({k: v[0] for k, v in s.items()}, {k: v[0] for k, v in t.items()})

def load_any(path):
    fmt = C.EXT.get(os.path.splitext(path)[1].lower())
    if fmt == "po":            # as a target: only entries that have a translation count
        return load_po_pair(path)[1]
    if fmt not in C.LOADERS:
        sys.exit("missing.py: cannot read %s (format %s)" % (path, fmt))
    d = C.LOADERS[fmt](C.read_text(path))
    return {k: (v[0] if isinstance(v, (list, tuple)) else v) for k, v in d.items()}

def export(a):
    if is_po(a.source):        # source text is the msgid; the source file's own msgstr (e.g. zh) is the hint
        src, own = load_po_pair(a.source)
        ref = dict(own)
    else:
        src, ref = load_any(a.source), {}
    tgt = load_any(a.target) if os.path.exists(a.target) and C.read_text(a.target).strip() else {}
    if a.ref:
        ref = load_any(a.ref)
    out = {}
    for k, v in src.items():
        if k not in tgt:
            out[k] = {"source": v}
            if k in ref:
                out[k]["ref"] = ref[k]
    stale = [k for k in tgt if k not in src]
    print("missing.py: %d missing, %d target-only keys%s" % (len(out), len(stale), (": " + ", ".join(stale[:10])) if stale else ""), file=sys.stderr)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()

def raw_tree(path, kind):
    if not os.path.exists(path) or not C.read_text(path).strip():
        return None
    text = C.read_text(path)
    if kind == "json":
        return json.loads(text)
    try:
        import yaml
    except ImportError:
        sys.exit("missing.py: merging YAML needs PyYAML (pip install pyyaml)")
    return yaml.safe_load(text)

def root(tree):
    if isinstance(tree, dict) and len(tree) == 1 and C.LOCALE_RE.match(str(next(iter(tree)))):
        return next(iter(tree)), next(iter(tree.values()))
    return None, tree

def is_msg(v):                             # Chrome messages.json entry: one string
    return isinstance(v, dict) and isinstance(v.get("message"), str) and set(v) <= {"message", "description", "placeholders"}

def flat(tree):
    out = {}
    C.flatten(tree, "", out)
    return out

def merge(a):
    kinds = {C.EXT.get(os.path.splitext(p)[1].lower()) for p in (a.source, a.target)}
    if len(kinds) != 1 or not kinds <= {"json", "yaml"}:
        sys.exit("missing.py: merge needs SOURCE and TARGET both JSON or both YAML")
    kind = kinds.pop()
    stree, ttree = raw_tree(a.source, kind), raw_tree(a.target, kind)
    done = json.load(open(a.done, encoding="utf-8"))
    bad = [k for k, v in done.items() if not isinstance(v, str)] if isinstance(done, dict) else ["(not an object)"]
    if bad:
        sys.exit('missing.py: done.json must be {"key": "translation"}; bad entries: ' + ", ".join(bad[:5]))
    if ttree is None:
        print("missing.py: warning: TARGET is empty or missing, starting from nothing", file=sys.stderr)
    sname, s = root(stree) if kind == "yaml" else (None, stree)
    tname, t = root(ttree) if kind == "yaml" else (None, ttree)
    if sname and not tname and ttree is None:
        stem = os.path.splitext(os.path.basename(a.target))[0].split(".")[-1]   # views/x/zh-TW.yml, x.zh-TW.yml
        if not re.match(r"^[a-z]{2,3}([-_]([A-Za-z]{2,4}|[0-9]{3}))*$", stem):
            sys.exit("missing.py: TARGET doesn't exist and its name doesn't say the locale (want e.g. zh-TW.yml)")
        tname = stem
    used, absent, NO = set(), [], object()
    def node(v, tv, key, top):
        if top:                                    # ARB @metadata: keep TARGET's own
            return tv if tv is not None else NO
        if isinstance(v, dict) and not is_msg(v):
            return build(v, tv, key)
        if isinstance(v, list):
            tl = tv if isinstance(tv, list) else []
            out = [node(x, tl[i] if i < len(tl) else None, "%s[%d]" % (key, i), False) for i, x in enumerate(v)]
            return NO if NO in out else out          # a list is written whole or not at all
        if tv is not None and type(tv) is type(v):
            return tv                              # existing translation
        if v is None:
            return None
        if key in done:
            used.add(key)
            return dict(v, message=done[key]) if is_msg(v) else done[key]
        if isinstance(v, str):
            absent.append(key)
            return NO
        return v                                   # numbers, booleans: copy from SOURCE
    def build(sn, tn, path):
        tn = tn if isinstance(tn, dict) else {}
        out = dict(tn) if a.keep_target_order else {}   # start from TARGET as it is, extra keys included
        prev = None
        for k, v in sn.items():
            key = "%s.%s" % (path, k) if path else str(k)
            val = node(v, tn.get(k), key, not path and str(k).startswith("@"))
            if val is NO or val in ({}, None) and k not in tn:
                continue
            if a.keep_target_order and k not in tn:   # new key: right after its previous SOURCE sibling
                items = list(out.items()); i = [n for n, (x, _) in enumerate(items) if x == prev]
                items.insert(i[0] + 1 if i else 0, (k, val)); out = dict(items)
            else:
                out[k] = val
            prev = k
        return out
    new = build(s if isinstance(s, dict) else {}, t, "")
    newflat = flat(new)
    dropped = [k for k in flat(t) if k not in newflat]
    unused = [k for k in done if k not in used]
    print("missing.py: filled %d, still missing %d, dropped %d, unused translations %d" % (len(used), len(absent), len(dropped), len(unused)), file=sys.stderr)
    for label, ks in (("still missing", absent), ("dropped", dropped), ("unused", unused)):
        for k in ks[:20]:
            print("  %s: %s" % (label, k), file=sys.stderr)
        if len(ks) > 20:
            print("  ... and %d more %s" % (len(ks) - 20, label), file=sys.stderr)
    tree = {tname: new} if tname else new
    if kind == "json":
        sys.stdout.write(json.dumps(tree, ensure_ascii=False, indent=a.indent) + "\n")
    else:
        import yaml
        out = "---\n" + yaml.dump(tree, allow_unicode=True, sort_keys=False, width=1000)
        if a.keep_target_order and ttree is not None:
            out = keep_lines(C.read_text(a.target), out)
        sys.stdout.write(out)
    return 1 if unused else 0

def keep_lines(orig, out):
    """--keep-target-order on YAML: PyYAML re-quotes some existing lines ("·" -> '·', "a，b" -> a，b).
    Put back TARGET's own text for every one-line `key: value` whose value is unchanged, so the diff
    shows only the new keys."""
    import difflib, yaml
    def kv(line):
        m = re.match(r"^(\s*)([^\s#][^:]*):\s+(\S.*)$", line)
        if not m:
            return None
        try:
            v = yaml.safe_load(m.group(3))
        except yaml.YAMLError:
            return None
        return (m.group(1), m.group(2).strip("'\"")), v
    o, n = orig.split("\n"), out.split("\n")
    res = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, o, n, autojunk=False).get_opcodes():
        seg = n[j1:j2]
        if tag == "replace":
            olds = {}
            for line in o[i1:i2]:
                p = kv(line)
                if p:
                    olds.setdefault(p[0], []).append((p[1], line))
            for x, line in enumerate(seg):
                p = kv(line)
                for v, ol in olds.get(p[0], []) if p else []:
                    if v == p[1] and type(v) is type(p[1]):
                        seg[x] = ol
                        break
        res += seg
    return "\n".join(res)

def pairs(top, src, tgt):
    for d, dirs, files in os.walk(top):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x != "node_modules")
        parts = os.path.relpath(d, top).split(os.sep)
        for f in sorted(files):
            stem, ext = os.path.splitext(f)
            if C.EXT.get(ext.lower()) not in C.LOADERS and C.EXT.get(ext.lower()) != "po":
                continue
            if stem == src:
                yield os.path.join(d, f), os.path.join(d, tgt + ext)
            elif stem.endswith("." + src):              # Rails devise.en.yml
                yield os.path.join(d, f), os.path.join(d, stem[:-len(src)] + tgt + ext)
            elif src in parts:
                i = len(parts) - 1 - parts[::-1].index(src)
                q = parts[:i] + [tgt] + parts[i + 1:]
                yield os.path.join(d, f), os.path.join(top, *q, f)

def plural_one(k, tgt):
    """en's "one" form: Chinese has only "other", so it is not a gap when the target has that."""
    for sep in (".", "_"):
        if k.endswith(sep + "one"):
            return (k[:-3] + "other") in tgt
    return False

def coverage(a):
    if not os.path.isdir(a.dir):
        sys.exit("missing.py: %s is not a folder" % a.dir)
    rows, total, keys = [], 0, 0
    for sp, tp in pairs(a.dir, a.source, a.target):
        try:
            src = load_po_pair(sp)[0] if is_po(sp) else load_any(sp)
            has = os.path.exists(tp) and C.read_text(tp).strip()
            tgt = load_any(tp) if has else {}
        except (Exception, SystemExit) as e:
            print("missing.py: skipped %s: %s" % (os.path.relpath(sp, a.dir), e), file=sys.stderr)
            continue
        miss = sum(1 for k in src if k not in tgt and (is_po(sp) or not plural_one(k, tgt)))
        keys += len(src); total += miss
        if miss:
            note = "" if has else (" (empty)" if os.path.exists(tp) else " (no file)")
            rows.append((miss, len(src), os.path.relpath(tp, a.dir), note))
    rows.sort(key=lambda r: (-r[0], r[2]))
    for miss, n, path, note in rows[:a.top] if a.top > 0 else rows:
        print("%6d / %-6d %s%s" % (miss, n, path, note))
    print("missing.py: %d of %d keys missing in %d file(s)" % (total, keys, len(rows)))
    if not keys and os.path.basename(os.path.normpath(a.dir)) == a.source:
        print("missing.py: point at the folder that holds %s/, not at %s/ itself" % (a.source, a.source), file=sys.stderr)
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export"); e.add_argument("source"); e.add_argument("target"); e.add_argument("--ref")
    m = sub.add_parser("merge"); m.add_argument("source"); m.add_argument("target"); m.add_argument("done")
    m.add_argument("--indent", type=int, default=2)
    m.add_argument("--keep-target-order", action="store_true", help="keep TARGET's key order and its extra keys; put each new key after its previous SOURCE sibling (smallest diff)")
    c = sub.add_parser("coverage"); c.add_argument("dir"); c.add_argument("--source", default="en"); c.add_argument("--target", default="zh-TW")
    c.add_argument("--top", type=int, default=0, help="print only the N largest gaps")
    a = ap.parse_args(argv)
    return {"export": export, "merge": merge, "coverage": coverage}[a.cmd](a)

if __name__ == "__main__":
    sys.exit(main() or 0)
