#!/usr/bin/env python3
"""First-pass checker for Traditional Chinese (Taiwan) translation files.

Usage:
  check.py SOURCE TARGET [--format auto|json|yaml|strings|xcstrings|po|android] [--json]
  check.py Localizable.xcstrings [--xcstrings-lang zh-Hant]   (one file holds both)
  check.py zh_TW.po                                           (msgid vs msgstr)
  check.py zh-TW.json --keys-as-source [--context-sep "|"]    (keys are the English text)
  check.py SOURCE TARGET --majority locales/zh-TW/            (follow the wording the project uses most)

Python 3 standard library only. PyYAML is used for YAML if it is installed;
otherwise a small built-in parser handles simple Rails-style nested YAML
(maps, quoted/plain scalars, | and > blocks; no anchors, flow maps or lists).
Exit code: 1 if any error was found, 0 otherwise (warnings do not fail).
"""
import argparse, html, json, os, re, sys

# ~630 common Simplified-only characters. Every one is absent from Big5/CP950
# (Taiwan's Traditional charset) and is not a Traditional form in OpenCC.
SIMPLIFIED = set(
    "们这说时会对发经过还国开关问门间车东见长马鸟龙语设认让请应该运进动务员图书账号码络数库软视频态获择选"
    "项单击键录储删辑显隐个为来实现从样当没给觉义业专丢两严丧临举乐习乡买乱争亏亚产亲亿仅仓仪众伞传伤伦伪"
    "侠侣侦侧侨俭债倾偿兰兴养兽内册写军农冲决况冻净减凤凭凯刘则刚创别剂剧劝办励劲劳势勋区医华协卖卢卫却厅"
    "历压厌厕县参双变叙叹吗启吴呜呗咏哑响哟唤啰啸团园围圆场块坚坛坝坟坠垄垒垦堕墙壮声壳壶处备够头夹夺奋奖"
    "妆妇妈娱娄婴孙学宝审宪宫宽宾寻导寿将尔尘尝层属岁岂岗岛峡币师帐带帮庆庙废弃张弹强归彻径忆忧总恋恶恳悦"
    "惧惩惯愤戏战户执扩扫扬抚抛抢护报担拟拥拦挡挣挤挥损换掷携摄摆摇摊撑敌断无旧旷昼晋晓晕暂术杀杂权条杨枪"
    "标栏树桥档梦检楼横欢欧歼毁毕汇汉汤沟沪泪泽浅浆测济浏浓涛润涨渊渐温湾湿满滚滞滤滥潜灭灯灵灾灿炉点炼烁"
    "烂烟热焕爱爷牵牺犹狭独猎猫献环玛珑琐电画畅疗疮疯盖盘睁矫矿砖础硕碍礼祸积称秽稳穷窃窍竞笔笼筛简箩类粮"
    "紧纠红约级纪纯纲纳纵纷纸纹线练组细织终绍绑结绕绝统继绩续维综绿缓编缘缩缴罗罚罢职联聪肃肠肤肿胀胆胶脑"
    "脚脱脸舰艺节芦苏茎药莱莹营萧萨蓝虑虽蚀蛮补衬袭装观规览讨训议讯记讲许论访证评识诉词译试诗诚话诞询详误"
    "读课谁调谈谋谢谣谱货质贩贪贫购贯贴贵贷费贺贼资赏赔赖赚赛赞赠赵趋跃践踪轨转轮轰轻载较辅辆辈辉输边达迁"
    "迈远违连迟递逻遗邮郑释鉴针钟钢钱钻铁铃铜铭银链销锁锅错锻镜闪闭闯闲闹闻阁阅队阳阴阵阶际陆陈险随难雾静"
    "韩页顶顺须顾顿预领颗题颜额风飞饭饮饰饱馆驱驾验骂骗鸡鸣鸭麦黄齐齿龄"
    "着")   # 着 is not in CP950 (HKSCS only); Taiwan writes 著

# 于, 么 and 着 also exist in Traditional text, so they are not in SIMPLIFIED, but these
# words are their Simplified spellings (Taiwan: 於, 麼, 著). Found in a real zh-Hant page
# that passed the character check (12-24: 由于, 什么, 用于, 帶着).
SIMP_WORDS = {w: w.replace("于", "於").replace("么", "麼").replace("着", "著") for w in (
    "由于 用于 等于 基于 位于 在于 于是 至于 处于 属于 过于 对于 关于 终于 鉴于 免于 便于 易于 难于 善于 敢于 急于 "
    "大于 高于 低于 多于 少于 早于 晚于 不同于 致力于 有助于 出于 介于 源于 限于 勇于 忙于 "
    "什么 怎么 那么 这么 多么 要么 为什么 "
    "帶着 接着 意味着 跟着 沿着 看着 隨着 随着 有着 等着 着急 着想 着手 睡着 試着 试着 向着 朝着 穿着 拿着 本着 憑着").split()
    if not any(c in SIMPLIFIED for c in w)}   # words with another Simplified-only character are already caught
SIMP_WORDS_RE = re.compile("|".join(sorted(map(re.escape, SIMP_WORDS), key=len, reverse=True)))

# Mainland-China usage written in Traditional script -> (Taiwan wording, level).
# "warn" = also a normal word in Taiwan in some contexts; read it in context.
E, W = "error", "warn"
TERMS = {
    "視頻": ("影片", E), "默認": ("預設", E), "缺省": ("預設", E), "軟件": ("軟體", E),
    "屏幕": ("螢幕", E), "主屏幕": ("主畫面", E), "鼠標": ("滑鼠", E), "文件夾": ("資料夾", E),
    "激活": ("啟用", E), "服務器": ("伺服器", E), "硬盤": ("硬碟", E), "內存": ("記憶體", E),
    "打印": ("列印", E), "鏈接": ("連結", E), "文檔": ("文件", E), "賬號": ("帳號", E),
    "賬戶": ("帳戶", E), "導航欄": ("導覽列", E), "音頻": ("音訊", E), "粘貼": ("貼上", E),
    "數據庫": ("資料庫", E), "應用程序": ("應用程式", E), "存儲": ("儲存", E),
    "分辨率": ("解析度", E), "小部件": ("小工具", E), "插件": ("外掛程式", E),
    "文件名": ("檔名", E), "二維碼": ("QR 碼", E), "截屏": ("截圖", E), "兼容": ("相容", E),
    "源代碼": ("原始碼", E), "互聯網": ("網際網路", E), "加載": ("載入", E),
    "網絡": ("網路", E), "字段": ("欄位", E), "緩存": ("快取", E), "光標": ("游標", E),
    "信息": ("資訊／訊息", W), "設置": ("設定", W), "用戶": ("使用者", W), "搜索": ("搜尋", W),
    "界面": ("介面", W), "彈窗": ("彈出式視窗", W), "調試": ("偵錯", W), "相冊": ("相簿", W),
    "導入": ("匯入", W), "導出": ("匯出", W), "創建": ("建立", W), "視圖": ("檢視", W),
    "實時": ("即時", W), "卸載": ("解除安裝", W), "在線": ("線上", W), "菜單": ("選單", W),
    "登錄": ("登入", W), "窗口": ("視窗", W), "刷新": ("重新整理", W), "點擊": ("點選／按一下", W),
    "保存": ("儲存", W), "重置": ("重設", W), "獲取": ("取得", W), "運行": ("執行", W),
    "數據": ("資料", W),
    # 拷貝, 主頁: from review fixes the checker missed in our own PRs; 接入, 提取: common in converted upstream zh-TW files
    "拷貝": ("複製／副本", W), "主頁": ("首頁", W),
    "接入": ("連接／串接", W), "提取": ("擷取／取得", W),
}
# Taiwan phrases that merely contain a flagged term; masked before matching.
SAFE = ["數據機", "文件名稱", "內存在", "在線上", "在線性", "字段落", "兼容並蓄", "推導出",
        "引導出", "誘導出", "引導入", "透視圖", "俯視圖", "剖視圖", "側視圖", "正視圖",
        "其實時", "確實時", "事實時", "真實時", "現實時",
        # word-boundary overlaps (電視+頻道, 中文+檔案, 店內+存放, 螢光+標記, 增加+載入 …)
        "電視頻", "音頻道", "音頻率", "文檔案", "文檔名", "沉默認", "庫存儲", "存儲值",
        "內存放", "內存款", "內存入", "內存貨", "內存取", "內存有", "光標記", "光標示",
        "加載入", "加載具", "提取要求", "主頁籤", "店主頁", "版主頁", "直接入", "連接入", "銜接入", "迎接入", "前提取", "服務器材", "用戶端", "租用戶",
        # non-computer networks, normal in Taiwan
        "人際網絡", "人脈網絡", "社會網絡", "關係網絡", "交通網絡", "銷售網絡", "服務網絡",
        # 保存 = keep / preserve (not the Save button), normal in Taiwan (12-22 lina review)
        "妥善保存", "長期保存", "永久保存", "保存期限", "保存期間", "保存良好"]
# --majority: competing wordings that are all normal in Taiwan (or at least not flagged above).
# A project should pick one; the reference files say which. Pairs where one side is already a
# TERMS rule (用戶, 設置, 登錄, 鏈接, 默認, 服務器, 信息 …) are left out to avoid double warnings.
# "!" phrases are masked before counting (a longer word that merely contains a member).
# Tried on our reviewed files and left out, because the two words usually mean different things:
# 資料夾/目錄 (catalog, 根目錄), 帳戶/帳號 (bank account vs login), 刪除/移除, 搜尋/查詢, 檔案/文件,
# 位址/地址 (電子郵件地址), 程式碼/代碼 (股票代碼), 專案/項目, 連線/連接, 應用程式/App.
MAJORITY_GROUPS = [
    "金鑰, 密鑰, 秘鑰 ! 通行密鑰, 通行金鑰, 密碼金鑰, 用戶端密鑰",   # passkey; client secret is often 密鑰 next to 金鑰 = key
    "共享, 共用 ! 公共用, 總共用, 一共用, 共用戶",
    "供應商, 提供者, 提供商",
    "執行個體, 實例 ! 事實例, 真實例, 確實例",
    "排程, 時間表",
    "訊息, 消息 ! 消息來源, 取消息",
    "圖示, 圖標 ! 地圖標, 在圖標示, 地圖示",            # 地圖+標記, 在圖+標示, 地圖+示意
    "範本, 模板",
    "工作階段, 會話",
    "權杖, 令牌",
    "佇列, 隊列",
    "執行緒, 線程",
    "叢集, 集群",
    "自訂, 自定義",
    "最佳化, 優化",
    "硬體, 硬件",
    "元件, 組件",
    "變數, 變量",
    "函式, 函數",
    "品質, 質量",
    "頭像, 大頭貼, 大頭照",
    "深色模式, 暗色模式, 夜間模式, 暗黑模式",
    "淺色模式, 亮色模式",
    "快速鍵, 快捷鍵",
    "剪貼簿, 剪貼板",
    "核取方塊, 勾選框, 複選框",
    "位元組, 字節",
    "封存, 歸檔",
    "輕觸, 點選, 點按, 輕點, 點一下, 按一下 ! 地點選, 重點選, 焦點選, 起點選, 終點選",   # 地點+選擇 …
]
TERM_RE = re.compile("|".join(sorted(map(re.escape, TERMS), key=len, reverse=True)))
SAFE_RE = re.compile("|".join(map(re.escape, SAFE)))

PH_RE = re.compile(r"""
   (?P<dbl>\{\{\s*[\w.\-]+\s*\}\})
  |(?P<ruby>%\{\w+\})
  |(?P<pyname>%\(\w+\)[-\#0+]*\d*(?:\.\d+)?[a-zA-Z])
  |(?P<pct>%%)
  |(?P<printf>%(?:(?P<pos>\d+)\$)?[-+\#0]*\d*(?:\.\d+)?(?:hh|h|ll|l|z|j|t|L|q)?[sdifuxXoeEgGcp@])
  |(?P<chrome>\$[A-Za-z][A-Za-z0-9_]*\$)
  |(?P<tag></?[A-Za-z][\w-]*(?:\s[^<>]*)?/?>|</?\d+>)""", re.X)
ICU_ARG = re.compile(r"\{\s*([\w.]+)\s*(?:,\s*(\w+)\s*)?([,}])")
ICU_BRANCH = re.compile(r"\s*(?:offset:\s*\d+\s*)?([=\w-]+)\s*\{")
PLURAL_KEY = re.compile(r"(?<=[._])(zero|one|two|few|many)$")
CJK = r"[\u3400-\u9fff]"
PUNCT_RE = re.compile(CJK + r"\s*([,;:!?])\s*(?=" + CJK + ")")
DASH_RE = re.compile(CJK + r"\s+([\u2013\u2014]|--?)\s+(?=" + CJK + ")")   # English spaced dash between Chinese
QUOTE_RE = re.compile(r'"(?=\S)[^"\n]*' + CJK + r'[^"\n]*(?<=\S)"')             # "中文" -> 「中文」
AMP_RE = re.compile(r"(?<=[\u3400-\u9fff]) ?& ?(?=" + CJK + ")")                   # 位置 & 隱私 -> 位置與隱私
LOCALE_RE = re.compile(r"^[a-z]{2,3}([-_][A-Za-z0-9]+)*$")

def _skip_braces(s, i):
    depth = 0
    for j in range(i, len(s)):
        depth += {"{": 1, "}": -1}.get(s[j], 0)
        if depth == 0:
            return j + 1
    return len(s)

def _icu(s, i, out):
    """Collect ICU/brace argument names; returns index of the unmatched '}'."""
    while i < len(s):
        if s[i] == "}":
            return i
        if s[i] != "{":
            i += 1
            continue
        m = ICU_ARG.match(s, i)
        if not m:
            i = _skip_braces(s, i)
            continue
        out.add("{%s}" % m.group(1))
        i = m.end()
        if m.group(3) == "}":
            continue
        if m.group(2) in ("plural", "select", "selectordinal"):
            while True:
                b = ICU_BRANCH.match(s, i)
                if not b:
                    break
                i = _icu(s, b.end(), out) + 1
            j = s.find("}", i)
            i = j + 1 if j >= 0 else len(s)
        else:
            i = _skip_braces(s, m.start())
    return i

def placeholders(s):
    """Return (set of normalised placeholders, text with placeholders removed)."""
    found, auto = set(), [0]

    def sub(m):
        kind, t = m.lastgroup, m.group(0)
        if kind == "printf":
            conv = re.sub(r"^%(\d+\$)?[-+#0]*\d*(\.\d+)?", "", t)
            if not m.group("pos"):
                auto[0] += 1
            found.add("%%%s$%s" % (m.group("pos") or auto[0], conv))
        elif kind == "tag":
            name = re.match(r"</?\s*([\w-]+)", t).group(1).lower()
            found.add(("</%s>" if t.startswith("</") else "<%s>") % name)
        elif kind == "dbl":
            found.add("{{%s}}" % t[2:-2].strip())
        elif kind != "pct":
            found.add(t)
        return " "

    rest = PH_RE.sub(sub, s)
    i = 0
    while i < len(rest):
        i = _icu(rest, i, found) + 1
    return found, rest

# ---------------------------------------------------------------- loaders
# Each loader returns {key: (value, line_or_None)} in file order.

def read_text(path):
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")

def flatten(obj, prefix, out):
    if isinstance(obj, dict):
        if isinstance(obj.get("message"), str) and set(obj) <= {"message", "description", "placeholders"}:
            out[prefix] = (obj["message"], None)          # Chrome extension messages.json
            return
        for k, v in obj.items():
            if not prefix and str(k).startswith("@"):     # Flutter .arb metadata
                continue
            flatten(v, "%s.%s" % (prefix, k) if prefix else str(k), out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            flatten(v, "%s[%d]" % (prefix, i), out)
    elif obj is not None:
        out[prefix] = (obj if isinstance(obj, str) else str(obj), None)

def strip_locale_root(d):
    if isinstance(d, dict) and len(d) == 1 and LOCALE_RE.match(str(next(iter(d)))):
        return next(iter(d.values()))
    return d

def load_json(text):
    out = {}
    flatten(json.loads(text), "", out)
    return out

def _yaml_scalar(v):
    m = re.match(r'\s*("(?:[^"\\]|\\.)*")|\s*\'((?:[^\']|\'\')*)\'', v)
    if m and m.group(1):
        try:
            return json.loads(m.group(1))
        except ValueError:
            return m.group(1)[1:-1]
    if m:
        return m.group(2).replace("''", "'")
    return re.sub(r"\s+#.*$", "", v.strip())

def load_yaml_fallback(text):
    out, stack, lines, i = {}, [], text.splitlines(), 0
    key_re = re.compile(r"^(\s*)(\"[^\"]*\"|'[^']*'|[^\s#'\"-][^:]*?)\s*:(?:\s+(.*))?$")
    while i < len(lines):
        m = key_re.match(lines[i])
        i += 1
        if not m:
            continue
        ind, key, val = len(m.group(1)), m.group(2).strip("\"'"), (m.group(3) or "").strip()
        while stack and stack[-1][0] >= ind:
            stack.pop()
        path = [k for _, k in stack] + [key]
        if not val or val.startswith(("#", "&")):
            stack.append((ind, key))
        elif val[:1] in "|>":
            block = []
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > ind):
                block.append(lines[i].strip())
                i += 1
            joined = ("\n" if val[0] == "|" else " ").join(block).strip()
            out[".".join(path)] = (joined + ("\n" if val in "|>" else ""), i - len(block) + 1)
        else:
            out[".".join(path)] = (_yaml_scalar(val), i)
    if len({k.split(".")[0] for k in out}) == 1 and LOCALE_RE.match(next(iter(out), "x.").split(".")[0]):
        out = {k.split(".", 1)[1]: v for k, v in out.items() if "." in k}
    return out

def load_yaml(text):
    try:
        if os.environ.get("ZHTW_NO_PYYAML"):
            raise ImportError
        import yaml
    except ImportError:
        return load_yaml_fallback(text)
    out = {}
    flatten(strip_locale_root(yaml.safe_load(text)), "", out)
    return out

def _unescape_c(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)), s)

def load_strings(text):
    tok = r'"(?:[^"\\]|\\.)*"|/\*.*?\*/|//[^\n]*'
    text = re.sub(tok, lambda m: m.group(0) if m.group(0)[0] == '"' else
                  re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    out = {}
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)"\s*;', text):
        out[_unescape_c(m.group(1))] = (_unescape_c(m.group(2)), text.count("\n", 0, m.start()) + 1)
    return out

def _android_text(s):
    s = re.sub(r"^\s*<!\[CDATA\[(.*)\]\]>\s*$", r"\1", s, flags=re.S).strip()
    if len(s) > 1 and s[0] == s[-1] == '"':
        s = s[1:-1]
    return html.unescape(_unescape_c(s))

def load_android(text):
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    out = {}
    for m in re.finditer(r"<(string|plurals|string-array)\b([^>]*?)(?:/>|>(.*?)</\1>)", text, re.S):
        name = re.search(r'name="([^"]+)"', m.group(2))
        if not name or 'translatable="false"' in m.group(2) or m.group(3) is None:
            continue
        if m.group(1) == "string":
            out[name.group(1)] = (_android_text(m.group(3)), text.count("\n", 0, m.start()) + 1)
            continue
        for n, it in enumerate(re.finditer(r"<item\b([^>]*)>(.*?)</item>", m.group(3), re.S)):
            q = re.search(r'quantity="(\w+)"', it.group(1))
            line = text.count("\n", 0, m.start(3) + it.start()) + 1
            out["%s.%s" % (name.group(1), q.group(1) if q else n)] = (_android_text(it.group(2)), line)
    return out

def load_po(text):
    src, tgt, cur, last = {}, {}, {}, None

    def flush():
        if cur.get("msgid"):
            key = (cur["msgctxt"] + " | " if "msgctxt" in cur else "") + cur["msgid"]
            src[key] = (cur.get("msgid_plural", cur["msgid"]), cur.get("_line"))
            val = cur.get("msgstr", cur.get("msgstr[0]", ""))
            if val:
                tgt[key] = (val, cur.get("_line"))
        cur.clear()

    for ln, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        m = re.match(r"(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+(\".*\")$", line)
        if m:
            last = m.group(1)
            if last == "msgctxt" or (last == "msgid" and "msgid" in cur):
                flush()
            cur[last] = json.loads(m.group(2))
            if last.startswith("msgstr") and "_line" not in cur:
                cur["_line"] = ln
        elif line.startswith('"') and last:
            cur[last] += json.loads(line)
        elif not line:
            flush()
            last = None
    flush()
    return src, tgt

def load_xcstrings(text, lang):
    data, src, tgt = json.loads(text), {}, {}
    source_lang = data.get("sourceLanguage", "en")

    def units(loc, prefix):
        if "stringUnit" in loc:
            yield prefix, loc["stringUnit"].get("value", "")
        for vtype, variants in loc.get("variations", {}).items():
            for k, sub in variants.items():
                yield from units(sub, "%s|%s.%s" % (prefix, vtype, k))

    for key, entry in data.get("strings", {}).items():
        if entry.get("shouldTranslate") is False:
            continue
        locs = entry.get("localizations", {})
        s = dict(units(locs[source_lang], key)) if source_lang in locs else {key: key}
        src.update({k: (v, None) for k, v in s.items()})
        if lang in locs:
            tgt.update({k: (v, None) for k, v in units(locs[lang], key)})
    return src, tgt

def load_js(text):
    """JS/TS locale modules: `export default {...}` (also wrapped as `defineX({...})`, `(<T>{...})`),
    `const x = {...}; export default x`, `export const x = {...}`, `module.exports = {...}`.
    Reads nested object literals and arrays of strings/objects; values are '…' "…" `…` strings
    (template `${…}` kept as written, 'a' + 'b' joined). Functions and other values are skipped."""
    import bisect
    n = len(text)
    nl = [k for k, c in enumerate(text) if c == "\n"]
    line_at = lambda pos: bisect.bisect_right(nl, pos - 1) + 1 if nl else 1
    ESC = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "b": "\b", "f": "\f", "v": "\v"}
    st = {"i": 0}
    def ws():
        i = st["i"]
        while i < n:
            if text[i].isspace():
                i += 1
            elif text.startswith("//", i):
                j = text.find("\n", i); i = n if j < 0 else j
            elif text.startswith("/*", i):
                j = text.find("*/", i + 2); i = n if j < 0 else j + 2
            else:
                break
        st["i"] = i
    def string():
        i = st["i"]; q, i0, buf = text[i], i, []
        i += 1
        while i < n and text[i] != q:
            c = text[i]
            if c == "\\" and i + 1 < n:
                d = text[i + 1]
                if d == "u" and text.startswith("{", i + 2):
                    j = text.find("}", i + 3)
                    try: buf.append(chr(int(text[i + 3:j], 16))); i = j + 1; continue
                    except ValueError: pass
                if d == "u" and re.match(r"[0-9a-fA-F]{4}", text[i + 2:i + 6]):
                    buf.append(chr(int(text[i + 2:i + 6], 16))); i += 6; continue
                if d == "x" and re.match(r"[0-9a-fA-F]{2}", text[i + 2:i + 4]):
                    buf.append(chr(int(text[i + 2:i + 4], 16))); i += 4; continue
                if d == "\r":
                    i += 3 if text.startswith("\n", i + 2) else 2; continue
                if d == "\n":
                    i += 2; continue
                buf.append(ESC.get(d, d)); i += 2
            elif q == "`" and text.startswith("${", i):
                depth, j = 0, i
                while j < n:                     # copy ${…} as written, nesting-aware
                    if text[j] == "{": depth += 1
                    elif text[j] == "}":
                        depth -= 1
                        if depth == 0: break
                    elif text[j] == "`" and depth:
                        k = text.find("`", j + 1); j = n if k < 0 else k
                    j += 1
                buf.append(text[i:j + 1]); i = j + 1
            else:
                buf.append(c); i += 1
        st["i"] = i + 1
        return "".join(buf), i0
    def skip_value():
        depth = 0
        while st["i"] < n:
            ws()
            i = st["i"]
            if i >= n: return
            c = text[i]
            if c in "'\"`":
                string(); continue
            if c in "{[(":
                depth += 1
            elif c in "}])":
                if depth == 0: return
                depth -= 1
            elif c == "," and depth == 0:
                return
            st["i"] = i + 1
    def value(full, out):
        ws(); i = st["i"]
        if i >= n: return
        c = text[i]
        if c == "{":
            obj(full, out)
        elif c == "[":
            arr(full, out)
        elif c in "'\"`":
            val, p0 = string(); ws()
            while st["i"] < n and text[st["i"]] == "+":
                st["i"] += 1; ws()
                if st["i"] < n and text[st["i"]] in "'\"`":
                    v2, _ = string(); val += v2; ws()
                else:
                    skip_value(); return
            m = re.compile(r"\s*(?:as\s+const\b|as\s+string\b)").match(text, st["i"])
            if m: st["i"] = m.end()
            out[full] = (val, line_at(p0))
        else:
            skip_value()
    def arr(prefix, out):
        st["i"] += 1; k = 0
        while True:
            ws()
            if st["i"] >= n or text[st["i"]] == "]":
                st["i"] += 1; return
            before = st["i"]
            value("%s[%d]" % (prefix, k), out); k += 1
            ws()
            if st["i"] < n and text[st["i"]] == ",": st["i"] += 1
            elif st["i"] == before: st["i"] += 1
    keyre = re.compile(r"[\w$]+(?:\.\d+)?")
    def obj(prefix, out):
        st["i"] += 1
        while True:
            ws(); i = st["i"]
            if i >= n or text[i] == "}":
                st["i"] = i + 1; return
            key = None
            if text.startswith("...", i):
                st["i"] = i + 3; skip_value()
            else:
                if text[i] in "'\"`":
                    key, _ = string()
                elif text[i] == "[":
                    st["i"] = i + 1; ws()
                    if st["i"] < n and text[st["i"]] in "'\"`":
                        key, _ = string(); ws()
                        if st["i"] < n and text[st["i"]] == "]":
                            st["i"] += 1
                            if "${" in key:      # template key: computed, skip its value
                                key = None; skip_value()
                            closed = True
                        else: key = None; closed = False
                    else: closed = False
                    if key is None and not closed:                # computed key: skip [ … ] and its value
                        depth = 1
                        while st["i"] < n and depth:
                            ws(); c = text[st["i"]] if st["i"] < n else ""
                            if c and c in "'\"`": string(); continue
                            if not c: break
                            depth += c == "["; depth -= c == "]"; st["i"] += 1
                        skip_value()
                else:
                    m = keyre.match(text, i)
                    if not m:
                        st["i"] = i + 1; continue
                    key = m.group(0); st["i"] = m.end()
                if key is not None:
                    ws()
                    if st["i"] < n and text[st["i"]] == ":":
                        st["i"] += 1
                        value("%s.%s" % (prefix, key) if prefix else key, out)
                    else:
                        skip_value()             # shorthand or method
            ws()
            if st["i"] < n and text[st["i"]] == ",": st["i"] += 1
            elif st["i"] == i: st["i"] += 1
    # Find the entry object on a copy with comments and string contents blanked out.
    mask, j = list(text), 0
    while j < n:
        if text.startswith("//", j) or text.startswith("/*", j):
            st["i"] = j; ws(); a, k = j, st["i"]; end = k
        elif text[j] in "'\"`":
            st["i"] = j; string(); end = min(st["i"], n); a, k = j + 1, end - 1
        else:
            j += 1; continue
        for x in range(a, k):
            if mask[x] != "\n": mask[x] = " "
        j = max(end, j + 1)
    mask = "".join(mask)
    def parse_at(brace):
        out = {}; st["i"] = brace; obj("", out)
        heads = {k.split(".")[0] for k in out}
        if len(heads) == 1 and LOCALE_RE.match(next(iter(heads))) and all("." in k for k in out):
            out = {k.split(".", 1)[1]: v for k, v in out.items()}   # { 'zh-TW': { … } }
        return out
    m = re.search(r"\bexport\s+default\s*(?:<[^>]*>\s*)?(?:[\w$.]+\s*(?:<[^>]*>)?\s*)?\(?\s*(?:<[^>]*>\s*)?\{"
                  r"|\bmodule\.exports\s*=\s*\{", mask)
    if m:
        return parse_at(m.end() - 1)
    m = re.search(r"\bexport\s+default\s+([\w$]+)|\bexport\s*\{\s*([\w$]+)\s+as\s+default\s*\}", mask)
    if m:
        name = m.group(1) or m.group(2)
        d = re.search(r"\b(?:const|let|var)\s+%s\b\s*(?::[^=]*?)?=\s*(?:<[^>]*>\s*)?\{" % re.escape(name), mask)
        if d:
            return parse_at(d.end() - 1)
    m = re.search(r"\bexports\.default\s*=\s*\{", mask)
    if m:
        return parse_at(m.end() - 1)
    best = {}
    for exported in (True, False):           # prefer `export const x = {…}`; else the largest object
        for d in re.finditer(r"\b%s(?:const|let|var)\s+[\w$]+\s*(?::[^=]*?)?=\s*(?:<[^>]*>\s*)?\{"
                             % (r"export\s+" if exported else ""), mask):
            got = parse_at(d.end() - 1)
            if len(got) > len(best): best = got
        if best: return best
    return best

EXT = {".json": "json", ".arb": "json", ".yml": "yaml", ".yaml": "yaml", ".strings": "strings",
       ".xcstrings": "xcstrings", ".po": "po", ".pot": "po", ".xml": "android",
       ".ts": "js", ".js": "js", ".mjs": "js", ".cjs": "js"}
LOADERS = {"json": load_json, "yaml": load_yaml, "strings": load_strings, "android": load_android, "js": load_js}

def find_line(lines, key, value):
    """Best-effort line lookup for formats whose parser has no positions."""
    first = value.strip().splitlines()[0][:24] if value.strip() else ""
    needles = [json.dumps(first, ensure_ascii=False)[1:-1], first] if first else []
    leaf = re.split(r"[.|]", key)[-1]
    for needle in needles + ['"%s"' % leaf, "%s:" % leaf]:
        for n, line in enumerate(lines, 1):
            if needle and needle in line:
                return n
    return None

# ---------------------------------------------------------------- checks

def check(src, tgt, tgt_lines, tgt_name):
    issues = []

    def add(level, cat, key, msg, line=None):
        if line is None and key in tgt:
            line = tgt[key][1] or find_line(tgt_lines, key, tgt[key][0])
        issues.append({"level": level, "category": cat, "key": key, "line": line, "message": msg})

    you, nin = [], []
    for key, (val, _) in tgt.items():
        if key not in src or not val.strip():
            continue          # empty value = untranslated (Crowdin exports ""); reported as missing below
        sval = src[key][0]
        sph, _ = placeholders(sval)
        tph, trest = placeholders(val)
        missing, extra = sorted(sph - tph), sorted(tph - sph)
        # Plural forms: English "one"/"zero" often spell the number out ("1 day"),
        # while Chinese reuses the count placeholder. That is fine, not an error.
        if re.search(r"(^|[._])(one|zero|two)$", key):
            extra = [p for p in extra if re.fullmatch(r"%\{count\}|\{\{count\}\}|\{count\}|%d|%lld|#", p) is None]
        if missing or extra:
            msg = "; ".join(p for p in ("missing " + " ".join(missing) if missing else "",
                                        "unexpected " + " ".join(extra) if extra else "") if p)
            add(E, "placeholder", key, msg)
        simp = "".join(dict.fromkeys(c for c in val if c in SIMPLIFIED))
        sw = list(dict.fromkeys(SIMP_WORDS_RE.findall(val)))
        if simp or sw:            # one error per string, as before SIMP_WORDS
            add(E, "simplified", key, "; ".join(p for p in (
                "Simplified characters: " + " ".join(simp) if simp else "",
                "Simplified spelling: " + ", ".join("%s → %s" % (w, SIMP_WORDS[w]) for w in sw) if sw else "") if p))
        seen = set()
        for m in TERM_RE.finditer(SAFE_RE.sub(lambda m: "\0" * len(m.group(0)), val)):
            if m.group(0) not in seen:
                seen.add(m.group(0))
                tw, level = TERMS[m.group(0)]
                add(level, "term", key, "「%s」→ Taiwan usually: %s" % (m.group(0), tw))
        if val == sval and len(re.findall(r"[A-Za-z]{2,}", trest)) >= 2 and not re.match(r"\s*(https?://|\S+@\S+$)", val):
            add(W, "untranslated", key, "identical to source: %r" % val[:60])
        for m in PUNCT_RE.finditer(val):
            add(W, "punct", key, "ASCII '%s' between Chinese characters; use full-width ，；：！？" % m.group(1))
        m = DASH_RE.search(val)
        if m:
            add(W, "punct", key, "spaced '%s' between Chinese characters: use —— for a dash, ～ or 至 for a range, "
                "or ，" % m.group(1))
        if QUOTE_RE.search(trest) and not re.search(r'\{"|\["|": "', trest):
            add(W, "punct", key, "ASCII \"…\" around Chinese text; Taiwan usually uses 「…」")
        if AMP_RE.search(trest):
            add(W, "punct", key, "'&' between Chinese words; use 與 or 和")
        (nin if "您" in val else you if "你" in val else []).append(key)

    for key in src:
        if key not in tgt or (not tgt[key][0].strip() and src[key][0].strip()):
            m = PLURAL_KEY.search(key)
            if m and PLURAL_KEY.sub("other", key) in tgt:
                continue          # Chinese has only the "other" plural category
            add(W, "missing", key, "not translated (missing in %s)" % tgt_name)
    for key in tgt:
        if key not in src:
            add(W, "extra", key, "key not in source (stale or misspelled?)")
    if you and nin:
        minority, word = (you, "你") if len(you) <= len(nin) else (nin, "您")
        add(W, "tone", minority[0], "mixed 您 (%d strings) and 你 (%d); %s used in: %s"
            % (len(nin), len(you), word, ", ".join(minority[:5]) + (" …" if len(minority) > 5 else "")))
    return issues

TRAIL = r"[\s.\u2026:!?\u3002\uff1a\uff01\uff1f\uff0e]+$"   # . … : ! ? 。 ： ！ ？ ．

def _norm_src(s):
    """Short UI label used for the consistency check: lower case, no trailing punctuation."""
    q = "?" if re.search(r"[?\uff1f]\s*$", s) else ""      # a question title is not the button with the same words
    t = re.sub(TRAIL, "", s.strip()).lower() + q
    return t if t and len(t.split()) <= 3 and not placeholders(t)[0] and re.search(r"[a-z]{2}", t) else None

def consistency(pairs):
    """pairs: [(name, src, tgt, lines, ctx)], pairs[0] is the main target; ctx(key) -> context or None.
    Reports a short English label translated two or more ways, only when the main target is involved."""
    seen = {}
    for i, (name, src, tgt, lines, ctx) in enumerate(pairs):
        for key, (val, line) in tgt.items():
            if key in src and val.strip() and val != src[key][0]:
                n = _norm_src(src[key][0])
                if n:
                    way = re.sub(TRAIL, "", val.strip())
                    locs = seen.setdefault((n, ctx(key)), {}).setdefault(way, [])
                    if (i, key) not in [(j, k) for j, k, _ in locs]:
                        locs.append((i, key, line or find_line(lines, key, val)))
    issues = []
    for (n, _), ways in sorted(seen.items()):
        if len(ways) < 2 or not any(j == 0 for locs in ways.values() for j, _, _ in locs):
            continue
        order = sorted(ways.items(), key=lambda kv: -len(kv[1]))
        # point at an entry of the main file, preferring one that uses a less common wording
        j, key, line = next(l for _, locs in reversed(order) for l in locs if l[0] == 0)
        msg = "「%s」 translated %d ways: " % (n, len(ways)) + "; ".join(
            "「%s」 (%s)" % (w, ", ".join("%s:%s" % (pairs[jj][0], k) if jj else k for jj, k, _ in locs[:3])
                           + (" …" if len(locs) > 3 else "")) for w, locs in order)
        issues.append({"level": W, "category": "consistency", "key": key, "line": line, "message": msg})
    return issues

def load_glossary(path):
    """One rule per line: `agent = 代理, 代理程式 ! 代理人, 智能體`
    (English = expected Chinese, any one is enough ! words to avoid). Full-width ＝ ！ ， 、 work too.
    A line starting with # is a comment, and so is ` # ` (space, #, space) and what follows."""
    try:
        text = read_text(path)
    except (OSError, UnicodeDecodeError) as x:
        raise ValueError("cannot read glossary %s: %s" % (path, x))
    rules = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.translate(str.maketrans({"＝": "=", "！": "!", "，": ",", "、": ","}))
        line = re.sub(r"\s#\s.*$", "", line).strip()
        if not line or line.startswith("#"):
            continue
        where = "%s:%d" % (path, n)
        if line.count("=") != 1:
            raise ValueError("%s: expected one `english = 中文` per line" % where)
        en, zh = (x.strip() for x in line.split("=", 1))
        want, _, avoid = zh.partition("!")
        want = [w.strip() for w in want.split(",") if w.strip()]
        avoid = [w.strip() for w in re.split(r"[,!]", avoid) if w.strip()]
        if not re.search(r"\w", en):
            raise ValueError("%s: the English side is empty" % where)
        if not want and not avoid:
            raise ValueError("%s: give the Chinese term, or words to avoid after !" % where)
        words = r"\s+".join(re.escape(w) for w in en.split())
        stem = words[:-1] + "(?:y|ies)" if re.search(r"[^aeiou]y$", en, re.I) else words + "(?:s|es)?"
        rules.append((re.compile(r"(?<![\w./-])" + stem + r"(?![\w/-]|\.\w)", re.I), en, want, avoid))
    return rules

def glossary_check(src, tgt, rules, tgt_lines):
    issues = []
    for key, (val, line) in tgt.items():
        if key not in src or not val.strip() or val == src[key][0]:
            continue
        text = re.sub(r"\{\s*[\w.]+\s*\}", " ", placeholders(src[key][0])[1])   # {agent} is a name, not the word
        for rx, en, want, avoid in rules:
            if not rx.search(text):
                continue
            bad = [w for w in avoid if w in val]
            if bad:
                msg = "「%s」 for 「%s」; glossary says %s" % ("」「".join(bad), en, "、".join("「%s」" % w for w in want) or "avoid it")
            elif want and not any(w in val for w in want):
                msg = "「%s」 without %s (glossary)" % (en, "、".join("「%s」" % w for w in want))
            else:
                continue
            issues.append({"level": W, "category": "glossary", "key": key,
                           "line": line or find_line(tgt_lines, key, val), "message": msg})
    return issues

ZH_TW_PATH = re.compile(r"(?<![A-Za-z])zh[-_]?(?:r?tw|hant(?:[-_]tw)?)(?![A-Za-z])", re.I)
MAJ_MIN, MAJ_RATIO = 3, 3    # warn only if the majority wording is used >= 3 times and >= 3x as often
FULLWIDTH = str.maketrans({"！": "!", "，": ",", "、": ",", "／": "/"})

def parse_group(spec, where="built-in"):
    """`金鑰, 密鑰 ! 通行密鑰` -> (members, phrases not to count). Separators: , ， 、 / ／."""
    terms, _, ign = spec.translate(FULLWIDTH).partition("!")
    split = lambda s: [w.strip() for w in re.split(r"[,/!]", s) if w.strip()]
    terms, ign = split(terms), split(ign)
    if len(terms) < 2:
        raise ValueError("%s: a group needs two or more wordings, e.g. `金鑰, 密鑰`" % where)
    if len({t.lower() for t in terms}) != len(terms):
        raise ValueError("%s: the same wording is listed twice" % where)
    def one(t):
        p = re.escape(t)
        if re.match(r"[A-Za-z0-9]", t):
            p = r"(?<![A-Za-z0-9])" + p
        if re.search(r"[A-Za-z0-9]$", t):
            p += r"(?![A-Za-z0-9])"
        return p
    longest = lambda ws: sorted(ws, key=len, reverse=True)
    return {"terms": terms, "lower": {t.lower(): t for t in terms},
            "rx": re.compile("|".join(map(one, longest(terms))), re.I),
            "ign": re.compile("|".join(map(re.escape, longest(ign))), re.I) if ign else None}

def load_majority_groups(path):
    """One group per line: `金鑰, 密鑰` (optionally `! phrases not to count`); # comments as in --glossary."""
    try:
        text = read_text(path)
    except (OSError, UnicodeDecodeError) as x:
        raise ValueError("cannot read %s: %s" % (path, x))
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"\s#\s.*$", "", line).strip()
        if line and not line.startswith("#"):
            out.append(parse_group(line, "%s:%d" % (path, n)))
    return out

def clean_text(text):
    """Text with placeholders and tags blanked out: {app_name}, %{app}, <a href="…"> are not words."""
    return re.sub(r"\{[^{}\s]*\}", " ", placeholders(text)[1])

def group_hits(text, g):
    """{member: count} in text already passed through clean_text. `!` phrases are masked first; where two
    members start at the same place the longer one counts. A member inside some other longer word still counts."""
    if g["ign"]:
        text = g["ign"].sub(lambda m: "\0" * len(m.group(0)), text)
    hits = {}
    for m in g["rx"].finditer(text):
        t = g["lower"][m.group(0).lower()]
        hits[t] = hits.get(t, 0) + 1
    return hits

def reference_strings(path, xc_lang):
    """All translated values of a reference file; a file of another kind (.md, .txt …) is one block of text."""
    text = read_text(path)
    if not text.strip():
        raise ValueError("the file is empty")
    fmt = EXT.get(os.path.splitext(path)[1].lower())
    if fmt == "po":
        vals = load_po(text)[1]
    elif fmt == "xcstrings":
        vals = load_xcstrings(text, xc_lang)[1]
    elif fmt in LOADERS:
        vals = LOADERS[fmt](text)
    else:
        return [text]
    return [v for v, _ in vals.values()]

def majority_check(src, tgt, groups, counts, tgt_lines):
    issues = []
    for key, (val, line) in tgt.items():
        if not val.strip() or (key in src and val == src[key][0]):
            continue
        cval, where = clean_text(val), []
        for g, c in zip(groups, counts):
            here = group_hits(cval, g)
            for used in here:
                others = {t: n for t, n in c.items() if t != used}
                top = max(others.values(), default=0)
                if top < MAJ_MIN or top < MAJ_RATIO * c.get(used, 0):
                    continue
                best = [t for t in g["terms"] if others.get(t) == top]
                if any(t in here for t in best):
                    continue          # 金鑰與密鑰: both in one string, probably two different things
                tally = ", ".join("%s %d" % (t, c.get(t, 0)) for t in g["terms"] if c.get(t) or t == used)
                if not where:                 # look the line up once per string, not once per group
                    where.append(line or find_line(tgt_lines, key, val))
                issues.append({"level": W, "category": "majority", "key": key, "line": where[0],
                               "used": used, "majority": best,
                               "message": "「%s」; reference mostly uses %s (%s)"
                                          % (used, "／".join("「%s」" % t for t in best), tally)})
    return issues

def main(argv=None):
    ap = argparse.ArgumentParser(description="Check zh-TW (Traditional Chinese, Taiwan) translation files.")
    ap.add_argument("files", nargs="+", help="SOURCE TARGET, or a single .po / .xcstrings file")
    ap.add_argument("--format", default="auto", choices=["auto"] + sorted(set(EXT.values())))
    ap.add_argument("--xcstrings-lang", default="zh-Hant", help="target language in .xcstrings (default zh-Hant)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--keys-as-source", action="store_true",
                    help="one JSON/YAML file whose keys are the English source text (gettext-style natural keys)")
    ap.add_argument("--context-sep", default=None,
                    help="with --keys-as-source: a key ending in SEP+word is a context suffix, e.g. '|' for 'Open|menu'")
    ap.add_argument("--also", nargs=2, action="append", default=[], metavar=("SOURCE", "TARGET"),
                    help="another SOURCE TARGET pair of the same format, used only for the cross-file "
                         "consistency check (same short English label translated two ways); repeatable")
    ap.add_argument("--glossary", metavar="FILE",
                    help="project word list, one `english = 中文 ! avoid1, avoid2` per line; warns when a string "
                         "with the English word lacks the Chinese, or uses a word to avoid")
    ap.add_argument("--majority", metavar="REFERENCE", action="append", default=[],
                    help="the project's existing zh-TW file (or a folder of them; repeatable). Counts competing "
                         "Taiwan wordings (金鑰/密鑰, 共享/共用, 供應商/提供者 …) there and warns when the target uses "
                         "the one the reference rarely uses")
    ap.add_argument("--majority-groups", metavar="FILE",
                    help="extra wording groups for --majority, one `金鑰, 密鑰` per line; a group replaces "
                         "any built-in group that shares a wording with it")
    ap.add_argument("--no-consistency", action="store_true", help="skip the consistency check")
    a = ap.parse_args(argv)
    if len(a.files) > 2:
        ap.error("give at most two files")
    fmt = a.format if a.format != "auto" else EXT.get(os.path.splitext(a.files[-1])[1].lower())
    if not fmt:
        ap.error("cannot guess format of %s; pass --format" % a.files[-1])
    tgt_path = a.files[-1]
    for f in a.files:
        if not os.path.isfile(f):
            ap.error("no such file: %s" % f)
    tgt_text = read_text(tgt_path)
    if fmt == "xcstrings":
        src, tgt = load_xcstrings(tgt_text, a.xcstrings_lang)
    elif fmt == "po":
        src, tgt = load_po(tgt_text)
    elif a.keys_as_source:
        if len(a.files) != 1:
            ap.error("--keys-as-source takes one file")
        tgt = LOADERS[fmt](tgt_text)
        def strip_ctx(k):
            if a.context_sep and a.context_sep in k:
                head, tail = k.rsplit(a.context_sep, 1)
                if tail and " " not in tail and len(tail) <= 40:
                    return head
            return k
        src = {k: (strip_ctx(k), None) for k in tgt}
    elif len(a.files) == 2:
        src, tgt = LOADERS[fmt](read_text(a.files[0])), LOADERS[fmt](tgt_text)
        if fmt == "js":
            for f, d in ((a.files[0], src), (tgt_path, tgt)):
                if not d:
                    ap.error("no strings found in %s (supported: export default {…} or defineX({…}), "
                             "const x = {…} with export default x, export const x = {…}, module.exports = {…})" % f)
    else:
        ap.error("%s format needs SOURCE and TARGET files" % fmt)
    issues = check(src, tgt, tgt_text.splitlines(), os.path.basename(tgt_path))
    ctx = lambda k: None
    if fmt == "po":
        ctx = lambda k: k.split(" | ", 1)[0] if " | " in k else None
    elif a.keys_as_source and a.context_sep:
        ctx = lambda k: k.rsplit(a.context_sep, 1)[1] if src[k][0] != k else None
    pairs = [(os.path.basename(tgt_path), src, tgt, tgt_text.splitlines(), ctx)]
    if a.also and (fmt not in LOADERS or a.keys_as_source):
        ap.error("--also works with two-file formats (json, yaml, strings, android xml, js/ts), not %s"
                 % ("--keys-as-source" if a.keys_as_source else fmt))
    for s2, t2 in a.also:
        for f in (s2, t2):
            if not os.path.isfile(f):
                ap.error("no such file: %s" % f)
            if EXT.get(os.path.splitext(f)[1].lower()) not in (fmt, None):
                ap.error("--also %s is not %s like the main files" % (f, fmt))
        t2_text = read_text(t2)
        try:
            rel = os.path.relpath(t2)
            pairs.append((rel if not rel.startswith('..') else os.path.join(os.path.basename(os.path.dirname(os.path.abspath(t2))), os.path.basename(t2)), LOADERS[fmt](read_text(s2)), LOADERS[fmt](t2_text),
                          t2_text.splitlines(), lambda k: None))
        except Exception as x:
            ap.error("cannot read --also %s %s as %s: %s" % (s2, t2, fmt, x))
    if not a.no_consistency:
        issues += consistency(pairs)
    if a.glossary:
        if not os.path.isfile(a.glossary):
            ap.error("no such file: %s" % a.glossary)
        try:
            rules = load_glossary(a.glossary)
        except ValueError as x:
            ap.error(str(x))
        issues += glossary_check(src, tgt, rules, tgt_text.splitlines())
    maj = None
    if a.majority_groups and not a.majority:
        ap.error("--majority-groups needs --majority REFERENCE")
    if a.majority:
        groups = [parse_group(s) for s in MAJORITY_GROUPS]
        if a.majority_groups:
            if not os.path.isfile(a.majority_groups):
                ap.error("no such file: %s" % a.majority_groups)
            try:
                extra = load_majority_groups(a.majority_groups)
            except ValueError as x:
                ap.error(str(x))
            mine = {t.lower() for g in extra for t in g["terms"]}
            groups = [g for g in groups if not mine & set(g["lower"])] + extra
        files, skipped, scanned, unreadable = [], [], set(), []
        for r in a.majority:
            if os.path.isdir(r):
                # inside a folder, only zh-TW / zh-Hant files count (and .xcstrings, read for --xcstrings-lang),
                # unless the folder itself is the zh-TW one (locales/zh-Hant/)
                all_ok = ZH_TW_PATH.search(os.path.basename(os.path.abspath(r)))
                for d, dirs, names in os.walk(r):
                    dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x != "node_modules")
                    for nm in sorted(names):
                        f = os.path.join(d, nm)
                        if nm.startswith(".") or os.path.splitext(nm)[1].lower() not in EXT:
                            continue
                        if not (all_ok or nm.endswith(".xcstrings") or ZH_TW_PATH.search(os.path.relpath(f, r))):
                            continue
                        if os.path.samefile(f, tgt_path):     # a folder scan never counts the target itself
                            skipped.append(f)
                        else:
                            files.append(f)
                            scanned.add(os.path.normpath(f))
            elif os.path.isfile(r):
                files.append(r)
            else:
                ap.error("no such file or folder: %s" % r)
        files = list(dict.fromkeys(os.path.normpath(f) for f in files))
        if not files:
            ap.error("--majority: no reference files found in %s" % ", ".join(a.majority))
        strings = []
        for f in list(files):
            try:
                strings += reference_strings(f, a.xcstrings_lang)
            except Exception as x:
                if f not in scanned:              # a file you named must be readable
                    ap.error("cannot read --majority %s: %s" % (f, x))
                files.remove(f)                   # one broken file in a folder scan: skip it, say so
                unreadable.append("%s (%s)" % (f, str(x).splitlines()[0][:80]))
        cleaned = [clean_text(s) for s in strings]
        counts = []
        for g in groups:
            c = {}
            for s in cleaned:
                for t, n in group_hits(s, g).items():
                    c[t] = c.get(t, 0) + n
            counts.append(c)
        for u in unreadable:
            print("zh-tw-l10n-check: warning: --majority skipped unreadable %s" % u, file=sys.stderr)
        if not strings:
            print("zh-tw-l10n-check: warning: --majority reference has no strings, nothing to compare "
                  "(is it the zh-TW file? for .xcstrings, is --xcstrings-lang right?)", file=sys.stderr)
        issues += majority_check(src, tgt, groups, counts, tgt_text.splitlines())
        maj = {"files": files, "skipped_target": skipped, "unreadable": unreadable, "strings": len(strings),
               "groups": [{t: c.get(t, 0) for t in g["terms"]} for g, c in zip(groups, counts) if c]}
    counts = {}
    for i in issues:
        counts[i["category"]] = counts.get(i["category"], 0) + 1
    errors = sum(i["level"] == E for i in issues)
    if a.json:
        json.dump({"source": a.files[0] if len(a.files) == 2 else None, "target": tgt_path, "format": fmt,
                   "keys": {"source": len(src), "target": len(tgt)}, "errors": errors,
                   "warnings": len(issues) - errors, "counts": counts, "issues": issues,
                   **({"majority": maj} if maj else {})},
                  sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        print("zh-tw-l10n-check: %s (%s, %d source keys, %d translated)" % (tgt_path, fmt, len(src), len(tgt)))
        if maj:
            print("  majority reference: %d file(s), %d strings%s%s%s" % (len(maj["files"]), maj["strings"],
                  "; skipped the target itself" if maj["skipped_target"] else "",
                  "; skipped %d unreadable file(s)" % len(maj["unreadable"]) if maj["unreadable"] else "",
                  " — nothing to compare" if not maj["strings"] else ""))
        for i in issues:
            where = "%s:%s" % (os.path.basename(tgt_path), i["line"]) if i["line"] else os.path.basename(tgt_path)
            key = i["key"] if len(i["key"]) <= 50 else i["key"][:47] + "..."
            print("  %-5s %-12s %s  %s — %s" % (i["level"].upper(), i["category"], where, key, i["message"]))
        print("Summary: %d error(s), %d warning(s)%s" % (errors, len(issues) - errors,
              "  [" + ", ".join("%s %d" % kv for kv in counts.items()) + "]" if counts else ""))
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
