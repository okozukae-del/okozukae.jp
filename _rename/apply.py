"""okozukae → としつなぎ の名前の切り替えを、いまの main にそのままかける道具。

  python3 _rename/apply.py name     … 名前・ワードマーク・SNS画像・PDF を切り替える（ドメインはそのまま）
  python3 _rename/apply.py domain   … URL と CNAME を toshitsunagi.jp に切り替える（ドメインを取って DNS を設定してから）
  python3 _rename/apply.py check    … 古い名前の取り残しがないか調べる

変えないもの：料金（開業記念価格を含む）、規約の中身、公式LINE・インスタのリンク、
運営者の名前・住所・電話番号、メールアドレス。くわしくは _rename/README.md。
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEW = "としつなぎ"
KANJI = "歳つなぎ"
NEW_DOMAIN = "toshitsunagi.jp"
PAGES = ["index.html", "terms.html", "tokushoho.html", "privacy.html"]

# ワードマーク：ひらがなを大きく、漢字を小さく。Zen Maru Gothic のかなは全角幅なので字詰めする。
MARK = ('<b><i class="k1">と</i><i class="k2">し</i><i class="k3">つ</i><i class="k4">な</i>ぎ</b>'
        f'<span>{KANJI}</span>')
KERN_CSS = (".mark b i{font-style:normal}.mark b .k1{margin-right:-.24em}.mark b .k2{margin-right:-.08em}"
            ".mark b .k3{margin-right:-.08em}.mark b .k4{margin-right:-.15em}")

# 名前が変わったことのお知らせ（旧名のチラシを見て来た人が、別の会社と思わないように）
NOTICE = ('<p class="renamed"><b>okozukae（おこづかえ）は、「としつなぎ」に名前が変わりました。</b>'
          'サービスの内容と運営者は、これまでと同じです。</p>')
NOTICE_CSS = (".renamed{margin:14px 0 0;padding:10px 16px;background:var(--card);border:1px solid var(--line);"
              "border-left:5px solid var(--green);border-radius:12px;font-size:15px;line-height:1.7;color:var(--ink2)}"
              ".renamed b{color:var(--head)}")

# メール・インスタ・ドメインの「okozukae」はそのまま残す
KEEP = r"(?!@|\.0614|\.jp)"


def sub(text, pattern, repl, count_min=1, label=""):
    new, n = re.subn(pattern, repl, text)
    if n < count_min:
        raise SystemExit(f"見つかりません（{label or pattern}）。main の形が変わっていないか確認してください。")
    return new


def rename_html(path):
    s = path.read_text(encoding="utf-8")
    if 'class="k1"' in s:
        print(f"  {path.name}: もう切り替え済み")
        return
    # 1. ワードマーク
    s = sub(s, r"<b>okozukae</b><span>おこづかえ</span>", MARK, label="ワードマーク")
    s = sub(s, r"(\.mark span\{[^}]*\})", lambda m: m.group(1) + KERN_CSS, label=".mark span の CSS")
    # 2. 決まった言い回し
    s = s.replace("okozukae（おこづかえ）", f"{NEW}（{KANJI}）")
    s = s.replace("okozukae公式LINEの友だち追加用QRコード", "公式LINEの友だち追加用QRコード")
    s = s.replace("← okozukae のトップへ", f"← {NEW}のトップへ")
    # 3. のこりの「okozukae」（メール・インスタ・ドメインを除く）
    s = re.sub(r"okozukae" + KEEP, NEW, s)
    s = s.replace("おこづかえ", NEW)
    # 4. トップページだけ：検索・SNS の説明、お知らせ
    if path.name == "index.html":
        s = sub(s, r'(<meta name="description" content=")地域の若い人が、',
                lambda m: m.group(1) + f"{NEW}では、地域の若い人が、", label="description")
        s = sub(s, r'(<meta property="og:description" content=")',
                lambda m: m.group(1) + f"堺市北区の見守り・話し相手サービス「{NEW}」。", label="og:description")
        s = sub(s, r'(<meta property="og:type" content="website">)',
                lambda m: m.group(1) + f'\n<meta property="og:site_name" content="{NEW}">', label="og:type")
        s = sub(s, r"(\.mark span\{[^}]*\}[^\n]*)", lambda m: m.group(1) + "\n" + NOTICE_CSS, label="notice css")
        s = sub(s, r'(<div class="top">.*?</div>)', lambda m: m.group(1) + "\n" + NOTICE, label="お知らせの位置")
    path.write_text(s, encoding="utf-8")
    print(f"  {path.name}: 切り替えました")


def render_og():
    """SNS 用の画像（og.png）を _rename/og.html から作る。"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        pg.goto((ROOT / "_rename" / "og.html").as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(400)
        over = pg.evaluate("""() => { const l=document.querySelector('.left');
            return l.scrollHeight > l.clientHeight || document.querySelector('h1').scrollWidth > l.clientWidth; }""")
        if over:
            raise SystemExit("og.png の文字がはみ出しています")
        pg.screenshot(path=str(ROOT / "og.png"))
        b.close()
    print("  og.png: 作り直しました")


def rename_pdfs():
    sys.path.insert(0, str(ROOT / "_rename"))
    import pdfname
    for name, title in (("guide.pdf", f"{NEW} ご利用ガイド"), ("flyer.pdf", f"{NEW} 説明書")):
        n = pdfname.patch(str(ROOT / name), str(ROOT / name), NEW, KANJI, title=title)
        print(f"  {name}: {n} か所を差し替えました")


def switch_domain():
    idx = ROOT / "index.html"
    s = idx.read_text(encoding="utf-8")
    s = s.replace("https://okozukae.jp/", f"https://{NEW_DOMAIN}/")
    if 'rel="canonical"' not in s:
        s = sub(s, r'(<meta property="og:url" content="[^"]*">)',
                lambda m: m.group(1) + f'\n<link rel="canonical" href="https://{NEW_DOMAIN}/">', label="og:url")
    idx.write_text(s, encoding="utf-8")
    (ROOT / "CNAME").write_text(NEW_DOMAIN + "\n", encoding="utf-8")
    print(f"  URL と CNAME を {NEW_DOMAIN} にしました")


def check():
    bad = 0
    for name in PAGES:
        s = (ROOT / name).read_text(encoding="utf-8").replace(NOTICE, "")
        for m in re.finditer(r"okozukae" + KEEP + r"|おこづかえ", s):
            bad += 1
            print(f"  のこり {name}: …{s[max(0, m.start() - 30):m.end() + 30]}…")
    for name in ("guide.pdf", "flyer.pdf"):
        t = subprocess.run(["pdftotext", str(ROOT / name), "-"], capture_output=True, text=True).stdout
        for m in re.finditer(r"okozukae" + KEEP + r"|おこづかえ", t):
            bad += 1
            print(f"  のこり {name}: …{t[max(0, m.start() - 20):m.end() + 20]}…")
    print("  古い名前の取り残しはありません" if not bad else f"  {bad} か所のこっています")
    return bad


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    if step == "name":
        for n in PAGES:
            rename_html(ROOT / n)
        render_og()
        rename_pdfs()
        check()
    elif step == "domain":
        switch_domain()
    elif step == "check":
        sys.exit(1 if check() else 0)
    else:
        print(__doc__)
