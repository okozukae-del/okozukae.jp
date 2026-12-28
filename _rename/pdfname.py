"""ご利用ガイド・チラシ（PDF）の名前だけを差し替える道具。

元のHTMLが残っていないため、PDFの中から「okozukae」「おこづかえ」を含む行を探して消し、
同じ位置・同じ大きさ・同じ色で新しい行を重ねる。料金や本文のほかの行には触らない。

  python3 _rename/pdfname.py dump guide.pdf        … 名前を含む行の一覧を出す
  （差し替えは apply.py から patch() を呼ぶ）
"""
import io
import re
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, NameObject, TextStringObject

KEEP = re.compile(r"okozukae(@|\.0614|\.jp)")  # メール・インスタ・ドメインはそのまま
# ワードマーク「としつなぎ」の字詰め（その文字のうしろを何文字ぶん詰めるか）。サイトの .mark と同じ値。
KERN = {"と": -0.24, "し": -0.08, "つ": -0.08, "な": -0.15}


def mat_mul(a, b):
    """2x3 行列（PDF の a b c d e f）の積 a×b。"""
    return [
        a[0] * b[0] + a[1] * b[2],
        a[0] * b[1] + a[1] * b[3],
        a[2] * b[0] + a[3] * b[2],
        a[2] * b[1] + a[3] * b[3],
        a[4] * b[0] + a[5] * b[2] + b[4],
        a[4] * b[1] + a[5] * b[3] + b[5],
    ]


def apply(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def parse_tounicode(font):
    cmap = {}
    tu = font.get("/ToUnicode")
    if tu is None:
        return cmap
    data = tu.get_object().get_data().decode("latin1")
    for block in re.findall(r"beginbfchar(.*?)endbfchar", data, re.S):
        for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            cmap[int(src, 16)] = bytes.fromhex(dst).decode("utf-16-be")
    for block in re.findall(r"beginbfrange(.*?)endbfrange", data, re.S):
        for lo, hi, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            lo, hi, d = int(lo, 16), int(hi, 16), int(dst, 16)
            for i in range(lo, hi + 1):
                cmap[i] = chr(d + i - lo)
    return cmap


def parse_widths(font):
    w = {}
    desc = font["/DescendantFonts"][0].get_object()
    dw = float(desc.get("/DW", 1000))
    arr = desc.get("/W", [])
    i = 0
    while i < len(arr):
        first = int(arr[i])
        nxt = arr[i + 1]
        if isinstance(nxt, list) or hasattr(nxt, "__iter__") and not isinstance(nxt, (int, float)):
            for k, val in enumerate(nxt):
                w[first + k] = float(val)
            i += 2
        else:
            last = int(nxt)
            val = float(arr[i + 2])
            for g in range(first, last + 1):
                w[g] = val
            i += 3
    return w, dw


class FontInfo:
    def __init__(self, font):
        self.name = str(font.get("/BaseFont", ""))
        self.bold = "Bold" in self.name or "Black" in self.name
        self.cmap = parse_tounicode(font)
        self.widths, self.dw = parse_widths(font)

    def width(self, gid):
        return self.widths.get(gid, self.dw) / 1000.0


def lines_of(page):
    """ページの BT…ET（Skia は1行＝1ブロック）を、位置・文字・色つきで返す。"""
    res = page["/Resources"]
    fonts = {k: FontInfo(v.get_object()) for k, v in res.get("/Font", {}).items()
             if "/DescendantFonts" in v.get_object()}
    cs = ContentStream(page.get_contents(), page.pdf)
    ops = cs.operations
    ctm = [1, 0, 0, 1, 0, 0]
    stack = []
    fill = (0, 0, 0)
    out = []
    cur = None
    for idx, (operands, op) in enumerate(ops):
        if op == b"q":
            stack.append((ctm[:], fill))
        elif op == b"Q":
            ctm, fill = stack.pop()
        elif op == b"cm":
            ctm = mat_mul([float(v) for v in operands], ctm)
        elif op == b"rg":
            fill = tuple(float(v) for v in operands)
        elif op == b"BT":
            cur = {"start": idx, "glyphs": [], "fill": fill, "tm": [1, 0, 0, 1, 0, 0], "lm": [1, 0, 0, 1, 0, 0]}
        elif cur is not None and op == b"Tf":
            cur["font"] = str(operands[0])
            cur["size"] = float(operands[1])
        elif cur is not None and op == b"Tm":
            cur["tm"] = [float(v) for v in operands]
            cur["lm"] = cur["tm"][:]
        elif cur is not None and op == b"Td":
            tx, ty = float(operands[0]), float(operands[1])
            cur["lm"] = mat_mul([1, 0, 0, 1, tx, ty], cur["lm"])
            cur["tm"] = cur["lm"][:]
        elif cur is not None and op == b"Tj" and cur.get("font") in fonts:
            f = fonts[cur["font"]]
            raw = operands[0]
            raw = raw.original_bytes if hasattr(raw, "original_bytes") else bytes(raw)
            for k in range(0, len(raw), 2):
                gid = int.from_bytes(raw[k:k + 2], "big")
                trm = mat_mul(cur["tm"], ctm)
                x0, y0 = apply(trm, 0, 0)
                adv = f.width(gid) * cur["size"]
                x1, _ = apply(trm, adv, 0)
                cur["glyphs"].append((f.cmap.get(gid, "?"), x0, y0, x1))
                cur["tm"] = mat_mul([1, 0, 0, 1, adv, 0], cur["tm"])
            cur["fill"] = fill
        elif cur is not None and op == b"ET":
            cur["end"] = idx
            if cur["glyphs"] and cur.get("font") in fonts:
                f = fonts[cur["font"]]
                trm0 = mat_mul([cur["size"], 0, 0, cur["size"], 0, 0], mat_mul(cur["lm"], ctm))
                cur["pt"] = abs(trm0[3]) or abs(trm0[0])
                cur["text"] = "".join(g[0] for g in cur["glyphs"])
                cur["x0"] = cur["glyphs"][0][1]
                cur["y"] = cur["glyphs"][0][2]
                cur["x1"] = cur["glyphs"][-1][3]
                cur["bold"] = f.bold
                out.append(cur)
            cur = None
    return out, cs


def has_name(text):
    t = KEEP.sub("", text)
    return "okozukae" in t or "おこづかえ" in t


def dump(path):
    r = PdfReader(path)
    for pi, page in enumerate(r.pages, 1):
        lines, _ = lines_of(page)
        for ln in lines:
            if has_name(ln["text"]) or "okozukae" in ln["text"]:
                print(f"p{pi} x={ln['x0']:.1f}-{ln['x1']:.1f} y={ln['y']:.1f} {ln['pt']:.2f}pt "
                      f"{'B' if ln['bold'] else 'R'} rgb{tuple(round(c, 3) for c in ln['fill'])} | {ln['text']}")


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(round(c * 255) for c in rgb)


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def plan_page(lines, page_w, page_h, newname, kanji):
    """消すブロックの番号と、重ねる SVG の text 要素を決める。"""
    remove, svg = [], []
    used = set()
    for i, ln in enumerate(lines):
        if i in used or not has_name(ln["text"]):
            continue
        y_svg = page_h - ln["y"]
        # ワードマーク：「okozukae」の大きい行と、すぐ後ろの「おこづかえ」の小さい行
        if ln["text"].strip() == "okozukae":
            small = None
            for j in range(i + 1, min(i + 4, len(lines))):
                if lines[j]["text"].strip() == "おこづかえ" and abs(lines[j]["y"] - ln["y"]) < 2:
                    small = lines[j]
                    used.add(j)
                    remove.append(j)
                    break
            remove.append(i)
            gap = (small["x0"] - ln["x1"]) if small else ln["pt"] * 0.4
            big = ln["pt"]
            sm = small["pt"] if small else big * 0.46
            col_big, col_sm = _hex(ln["fill"]), _hex(small["fill"] if small else ln["fill"])
            right = small["x1"] if small else ln["x1"]
            right_aligned = ln["x0"] > page_w / 2
            # 「としつなぎ」を大きく、「歳つなぎ」を小さく添える。
            # ワードマークはサイトと同じ Zen Maru Gothic。かなは全角の幅で並ぶので、サイトと同じ字詰めをする。
            chars = []
            for k, c in enumerate(newname):
                dx = f' dx="{KERN.get(newname[k - 1], 0) * big:.3f}"' if k else ""
                chars.append(f"<tspan{dx}>{_esc(c)}</tspan>")
            big_t = (f'<tspan class="mk" font-weight="700" font-size="{big:.3f}" fill="{col_big}">'
                     f'{"".join(chars)}</tspan>')
            sm_t = (f'<tspan dx="{gap:.3f}" font-weight="700" font-size="{sm:.3f}" '
                    f'fill="{col_sm}">{_esc(kanji)}</tspan>')
            if right_aligned:
                svg.append(f'<text x="{right:.3f}" y="{y_svg:.3f}" text-anchor="end">{big_t}{sm_t}</text>')
            else:
                svg.append(f'<text x="{ln["x0"]:.3f}" y="{y_svg:.3f}">{big_t}{sm_t}</text>')
            continue
        if ln["text"].strip() == "おこづかえ":
            # 相方の「okozukae」が見つからない場合は、ふりがなだけの行として消す
            remove.append(i)
            continue
        # ふつうの行：名前だけ置きかえて、同じ書き出し位置に、元の行の幅に収めて描き直す
        new = KEEP.sub(lambda m: "\0" + m.group(1), ln["text"])
        new = new.replace("okozukae（おこづかえ）", f"{newname}（{kanji}）")
        new = new.replace("おこづかえ", newname).replace("okozukae", newname).replace("\0", "okozukae")
        remove.append(i)
        orig_w = ln["x1"] - ln["x0"]
        weight = "700" if ln["bold"] else "400"
        fit = f' data-fit="{orig_w:.3f}"'
        svg.append(f'<text x="{ln["x0"]:.3f}" y="{y_svg:.3f}" font-weight="{weight}" '
                   f'font-size="{ln["pt"]:.3f}" fill="{_hex(ln["fill"])}"{fit}>{_esc(new)}</text>')
    return remove, svg


NOTO = {"400": "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "700": "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"}
ZEN = "/root/.fonts/ZenMaruGothic-Bold.ttf"


def _otf_to_ttf(font):
    """CFF（.otf）の字形を TrueType に変える。Chromium が Type 3 ではなくふつうの埋め込みフォントで出せるように。"""
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import newTable
    order = font.getGlyphOrder()
    gs = font.getGlyphSet()
    glyphs = {}
    for name in order:
        pen = TTGlyphPen(gs)
        gs[name].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
        glyphs[name] = pen.glyph()
    font["loca"] = newTable("loca")
    font["glyf"] = glyf = newTable("glyf")
    glyf.glyphOrder = order
    glyf.glyphs = glyphs
    del font["CFF "]
    for t in ("VORG",):
        if t in font:
            del font[t]
    glyf.compile(font)
    maxp = newTable("maxp")
    maxp.tableVersion = 0x00010000
    for k in ("maxZones",):
        setattr(maxp, k, 1)
    for k in ("maxTwilightPoints", "maxStorage", "maxFunctionDefs", "maxInstructionDefs",
              "maxStackElements", "maxSizeOfInstructions", "maxComponentElements"):
        setattr(maxp, k, 0)
    font["maxp"] = maxp
    post = font["post"]
    post.formatType = 2.0
    post.extraNames = []
    post.mapping = {}
    post.glyphOrder = order
    font.sfntVersion = "\000\001\000\000"


def font_faces(text):
    """差し替える行に使う文字だけを入れたフォントを作り、@font-face にして返す。"""
    import base64
    from fontTools import subset
    from fontTools.ttLib import TTCollection, TTFont
    chars = set(text) | set(" 0123456789")
    css = []
    for weight, path in NOTO.items():
        coll = TTCollection(path)
        jp = next(f for f in coll.fonts if "JP" in f["name"].getDebugName(1))
        opts = subset.Options()
        opts.layout_features = ["palt", "kern", "liga"]
        opts.name_IDs = ["*"]
        opts.notdef_outline = True
        sub = subset.Subsetter(opts)
        sub.populate(unicodes=[ord(c) for c in chars])
        sub.subset(jp)
        _otf_to_ttf(jp)
        buf = io.BytesIO()
        jp.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode()
        css.append(f"@font-face{{font-family:'PdfNoto';font-weight:{weight};"
                   f"src:url(data:font/ttf;base64,{b64}) format('truetype')}}")
    zen = TTFont(ZEN)
    opts = subset.Options()
    opts.layout_features = ["palt", "kern"]
    opts.name_IDs = ["*"]
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=[ord(c) for c in chars])
    sub.subset(zen)
    buf = io.BytesIO()
    zen.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    css.append(f"@font-face{{font-family:'PdfMark';font-weight:700;"
               f"src:url(data:font/ttf;base64,{b64}) format('truetype')}}")
    return "\n".join(css)


OVERLAY_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
{faces}
@page{{size:{w}pt {h}pt;margin:0}}
html,body{{margin:0;padding:0;background:transparent}}
svg{{display:block;width:{w}pt;height:{h}pt}}
text{{font-family:'PdfNoto';font-feature-settings:'palt' 1;font-kerning:normal}}
.mk{{font-family:'PdfMark'}}
</style></head><body><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{body}</svg>
</body></html>"""
# 元の行より長くなった行だけ、フォントを読み込んだあとで元の幅に収める（render_overlays の中）


def render_overlays(pages_svg, sizes):
    """ページごとの SVG を、背景が透明な PDF にする（Chromium）。"""
    from playwright.sync_api import sync_playwright
    alltext = re.sub(r"<[^>]+>", "", "".join("".join(s) for s in pages_svg))
    faces = font_faces(alltext.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
    outs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        for svg, (w, h) in zip(pages_svg, sizes):
            if not svg:
                outs.append(None)
                continue
            w, h = round(w, 3), round(h, 3)
            pg.set_content(OVERLAY_HTML.format(w=w, h=h, body="".join(svg), faces=faces))
            missing = pg.evaluate("""async () => {
                const want = ['400 12px PdfNoto', '700 12px PdfNoto', '700 12px PdfMark'];
                const bad = [];
                for (const f of want) { const l = await document.fonts.load(f, 'と'); if (!l.length) bad.push(f); }
                await document.fonts.ready;
                document.querySelectorAll('text[data-fit]').forEach(function (t) {
                  var want = parseFloat(t.getAttribute('data-fit')); var got = t.getComputedTextLength();
                  if (got > want + 0.3) { t.setAttribute('textLength', want); t.setAttribute('lengthAdjust', 'spacing'); }
                });
                return bad; }""")
            if missing:
                raise RuntimeError(f"フォントが読み込めません: {missing}")
            pdf = pg.pdf(width=f"{w / 72:.5f}in", height=f"{h / 72:.5f}in", print_background=False,
                         margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
                         prefer_css_page_size=True)
            outs.append(PdfReader(io.BytesIO(pdf)).pages[0])
        b.close()
    return outs


def patch(src, dst, newname, kanji, title=None):
    r = PdfReader(src)
    w = PdfWriter()
    w.append(r)
    plans, sizes = [], []
    for page in w.pages:
        lines, cs = lines_of(page)
        pw, ph = float(page.mediabox.width), float(page.mediabox.height)
        remove, svg = plan_page(lines, pw, ph, newname, kanji)
        if remove:
            kill = set()
            for i in remove:
                kill.update(range(lines[i]["start"], lines[i]["end"] + 1))
            cs.operations = [o for k, o in enumerate(cs.operations) if k not in kill]
            page.replace_contents(cs)
        plans.append(svg)
        sizes.append((pw, ph))
    overlays = render_overlays(plans, sizes)
    for page, ov in zip(w.pages, overlays):
        if ov is not None:
            page.merge_page(ov)
    if title:
        w.add_metadata({"/Title": title})
    with open(dst, "wb") as f:
        w.write(f)
    return sum(len(s) for s in plans)


if __name__ == "__main__":
    if sys.argv[1] == "dump":
        for pth in sys.argv[2:]:
            print("==", pth)
            dump(pth)
