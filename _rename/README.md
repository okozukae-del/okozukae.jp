# 「としつなぎ」への名前の切り替え（準備）

2026-12-29 準備。**公開は 2027年6月30日の判定で「続ける」と決まってから。** それまで main（今の okozukae のサイト）には入れない。

## 名前の書き方
- 大きく出すのは、ひらがなの **としつなぎ**。漢字の **歳つなぎ** は小さく添える。
- 文章や規約の中では「としつなぎ（歳つなぎ）」。
- 「歳番」「としつがい」は使わない。
- ワードマークは Zen Maru Gothic の太字。かなは全角の幅で並ぶので、字詰めしている（と −0.24／し −0.08／つ −0.08／な −0.15 文字ぶん）。サイト・SNS画像・PDF で同じ値。

## 変えるもの（apply.py name がやる）
1. サイト名、ワードマーク、ページの見出し（index / terms / tokushoho / privacy）
2. ページのタイトル、説明文、SNS で出る名前と説明（og:title / og:description / og:site_name / og.png）
3. 利用規約・特商法の表記・プライバシーポリシーの事業名
4. ご利用ガイド（guide.pdf）と説明書（flyer.pdf）の名前と PDF のタイトル
5. フッターとお問い合わせの表記
6. トップに「okozukae（おこづかえ）は、「としつなぎ」に名前が変わりました。」のお知らせ（浅香さんに確認中の追加）

## 変えないもの
- 料金（2027年6月30日までの開業記念価格を含む）と、規約の中身
- 公式LINE・インスタのリンク（アカウント名を変えるまでは今のまま）
- 運営者の名前、住所、電話番号、メールアドレス（okozukae@gmail.com）

## PDF について（大事）
ご利用ガイドとチラシの**元の HTML が残っていない**。そのため pdfname.py で、PDF の中の「okozukae」「おこづかえ」の行だけを消し、同じ位置に新しい文字を重ねている。料金などほかの行には触らない。
PDF を作り直した場合でも、名前の入った行があれば同じように差し替えられる。

## 公開する日の手順
### 浅香さん
1. toshitsunagi.jp を取る（ムームードメイン）。
2. DNS に GitHub Pages の設定を入れる：
   - A レコード（@）：185.199.108.153 / 185.199.109.153 / 185.199.110.153 / 185.199.111.153
   - CNAME（www）：okozukae-del.github.io
3. 同じ日に、公式LINEの表示名・インスタの名前（と、あれば Google のお店の情報）も「としつなぎ」に変える。サイトとLINEの名前がちがう期間を作らない。

### アプリ開発係（Claude）
1. main を最新にして、新しいブランチを切る（このブランチは 2026-12 時点の main がもと。半年で main が変わっているはずなので、**そのまま merge しない**）。
2. `python3 _rename/apply.py name` を流す。最後に「古い名前の取り残しはありません」と出ることを確かめる。
3. 下の「公開前に見ること」を直し、見本（スクリーンショット）を浅香さんに見せる。OK が出るまで main に入れない。
4. ドメインの DNS が通っていたら `python3 _rename/apply.py domain`（URL と CNAME を toshitsunagi.jp に）。
5. main に入れて push。GitHub の Settings → Pages の Custom domain が toshitsunagi.jp になり、HTTPS が有効になるのを確かめる。
6. okozukae.jp の転送：`_rename/okozukae-redirect/` の中身（index.html・404.html・CNAME）で新しいリポジトリ（例：okozukae-del/okozukae-redirect）を作り、GitHub Pages を有効にして Custom domain を okozukae.jp にする。okozukae.jp の DNS は今のまま（GitHub Pages）。
   - 先に 5 を終えてから 6（okozukae.jp を外してから、転送用につける）。
   - okozukae.jp/terms.html などを開くと、toshitsunagi.jp/terms.html へ移動する。

### 公開前に見ること（名前以外で古くなっていそうなところ）
- 開業記念価格は 2027年6月30日で終わる。7月からの料金の出し方を浅香さんに確認する。
- 「12月中に受付を始める予定です」などの、受付開始前の言い回し。
- 運営者紹介の年齢（18歳）。
- 特商法の表記・規約の日付。

## 元に戻すとき
`git checkout main -- index.html terms.html tokushoho.html privacy.html og.png guide.pdf flyer.pdf CNAME`
