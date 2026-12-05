# kotoba-line:毎日1通、営業・ビジネスの言葉をLINEに送る

## 目的
全体集会や朝礼、1on1などで「話のタネ」になる言葉を、毎日1通LINEに届ける。
平日は営業活動・ビジネスに直結する言葉、週1回(土曜)だけ人生訓の「締めの一言」を送る。
言葉そのものより、「出典」「背景」「明日の一手」「話すときの言い換え」まで揃っていることを重視する。

## フォルダ構成
- CLAUDE.md                … このファイル(運用ルール)
- prompts/score.md         … 採点用プロンプト(枠ごとの基準)
- quotes_raw.csv           … 候補(生成直後。未採点・未承認)
- quotes.csv               … 承認済みストック(送信対象)
- send_line.py             … 次の1件を選んでLINEにpushする。--dry-run あり
- .env                     … LINE_CHANNEL_ACCESS_TOKEN / LINE_USER_ID(絶対に表示・コミットしない)
- logs/                    … 送信ログ

## 枠(slot)と曜日の割り当て
送信日の曜日(Asia/Tokyo)で、優先するsceneを決める。該当sceneの未送信がなければ他のsceneから選ぶ。

| 曜日 | slot | 優先scene |
|---|---|---|
| 月 | business | 商談準備・計画(週の立ち上がり、悲観的に準備する系) |
| 火 | business | 顧客との信頼 |
| 水 | business | 数字・パイプライン(プロセスと受注の関係、先行指標) |
| 木 | business | 失注・停滞/意思決定・危機対応 |
| 金 | business | クロージング(決めきる、期限を切る、刈り取り) |
| 土 | lifelesson | 締めの一言(人生訓・仕事観。週1回のみ) |
| 日 | business | チーム運営・育成(翌週、メンバーにかける言葉) |

暦による上書き:
- 月末の最終週は、水・木もクロージング寄りのsceneを優先する。
- 月初の最初の週は、月・火を商談準備・計画寄りにする。
- 12月・年度末など山場の月は、その時期に合うsceneを優先してよい(例:下旬に動きが鈍る前に、上旬で刈り取る)。

## scene 一覧(business枠)
商談準備 / クロージング / 失注・停滞 / 数字・パイプライン / 顧客との信頼 / チーム運営・育成 / 意思決定・危機対応

## 採用基準(business枠:業務直結テスト)
次の4条件をすべて満たすこと。
1. 営業・採用・育成・意思決定のうち、1つの場面(scene)を指定できる。
2. その言葉から「明日やる具体的な行動」を1行で書ける。
3. 「努力」「感謝」「志」などの抽象語だけで終わっていない。
4. 部下や仲間に話すとき、自分の言葉に言い換えられる。

どの場面にも当てはまる言葉(「隣の道は広く見える」のような一般的な人生訓)は business 枠では不採用にする。
そうした言葉は lifelesson 枠の候補として扱う。

## 採用基準(lifelesson枠:締めの一言)
- 30秒で語れる。
- 背景のエピソードや出典に聞き手の関心を引く力がある(例:最澄「一隅を照らす」)。
- 営業・組織・仕事の話に自然に接続できる。

## 出典と確度のルール(最重要)
名言には誤伝が非常に多い。AIの記憶だけで引用を作らない。必ずWebSearch/WebFetchで出典を確認する。

確度(confidence)は3段階で記録する。
- A:原典・一次資料(著書、公式の手紙、本人のインタビュー等)で本文を確認できた。
- B:信頼できる二次資料の複数で一致を確認できた。
- C:伝承。出典が確認できない。

運用:
- business枠で承認してよいのは A と B のみ。C は不採用。
- lifelesson枠は C も可。ただし本文では必ず「〜と伝わる」と書く。
- 出典を確認できなかった言葉は「でっち上げない」。確認できなければ候補から外す。
- 書名・発言の場・年を書く。ページ数まで分からない場合は書名と章・場面まででよい。
- source_url には確認に使ったURLを残す。

## 引用・著作権の扱い
- 引用は短く(原則1文、長くても2文)。書籍や記事の長い抜粋はしない。
- 原文は原文のまま。現代語訳や言い換えをした場合は「意訳」と明記する。
- 背景(background)は自分の言葉でまとめる。出典の文章を写さない。
- 古典や青空文庫など著作権が切れた資料は、出典を示せば通常の引用でよい。

## quotes_raw.csv / quotes.csv の列
id, slot, scene, quote, person, role, source, source_url, confidence, background, next_action, rephrase, score, score_note, status, sent_date

- slot: business / lifelesson
- scene: business枠は上記の scene。lifelesson枠は「締めの一言」
- role: 肩書き・立場(例:元大本営参謀、プロ野球監督)
- background: 2〜3行。いつ・誰に向けて語った言葉か
- next_action: 明日やる具体的な一手を1行(lifelesson枠は「話のタネとしての使いどころ」)
- rephrase: 部下・メンバーに話すときの言い換え例を1行
- score: 合計点。score_note: 採点理由と、不採用の場合はその理由を1行
- status: candidate / approved / rejected
- sent_date: 送信日(YYYY-MM-DD)。未送信は空

## LINEメッセージの形式
business枠:
```
【{scene}】
「{quote}」({person})
背景:{background}
今日の一手:{next_action}
部下への伝え方:{rephrase}
{confidenceがCの場合のみ「※出典は伝承です」}
```

lifelesson枠(土曜):
```
【今週の締めの一言】
「{quote}」({person})
背景:{background}
話のタネ:{next_action}
{confidenceがCの場合は「と伝わる」を本文に含める}
```
- 1通は400字程度までに収める(LINEの上限は5000字だが、読みやすさを優先)。

## 作業手順(依頼を受けたときの動き)

### A. 候補を生成する(「各sceneの候補を作って」)
1. 該当sceneに合う人物と資料を選び、WebSearch/WebFetchで言葉と出典を確認する。
2. 確認できたものだけを quotes_raw.csv に status=candidate で追記する。confidence とsource_urlを必ず埋める。
3. 既存の quote(quotes_raw.csv と quotes.csv の両方)と重複しないこと。同じ人物が続かないよう分散させる。
4. 候補は、営業・ビジネスの一次資料や参謀・勝負師・経営者の言葉を優先する(人生訓寄りの人物に偏らない)。

### B. 採点する(「候補を採点して」)
1. prompts/score.md の基準に従い、status=candidate の各行を採点する。
2. 採点は生成とは別の工程として行う。生成時の自己評価を流用しない。
3. 基準を満たすものを status=approved にして quotes.csv へ移す。満たさないものは status=rejected とし、score_note に理由を残す。
4. 最後に、承認件数・不採用件数・scene別の在庫数を報告する。

### C. 補充する(週1回)
1. quotes.csv の未送信在庫を数える。business枠が14件、lifelesson枠が4件を下回るsceneがあれば不足分を A→B の順で補充する。
2. 補充後は、人が最終確認できるよう、追加した行の一覧(言葉・人物・確度)を出力する。

### D. 送信する(毎朝・自動)
1. 今日の曜日から slot と優先scene を決め、quotes.csv(status=approved、sent_date が空)から1件選ぶ。
2. 形式に整形して LINE Messaging API の push で送る。
   - エンドポイント: https://api.line.me/v2/bot/message/push
   - 宛先: .env の LINE_USER_ID / 認証: .env の LINE_CHANNEL_ACCESS_TOKEN
3. 成功したら sent_date を今日の日付に更新し、logs/ にログを残す。
4. 在庫がなければ、送信せずにエラーを記録する(古いものを再送しない)。
5. 初回と変更時は必ず --dry-run で内容を確認してから本番送信する。

## 守ること
- .env の中身を表示・ログ出力・コミットしない。.gitignore に .env と logs/ を入れる。
- 送信スクリプトを変更したら、まず --dry-run で確認する。
- LINEの無料枠は月200通まで。1日1通なら収まるが、テスト送信を重ねすぎない。
- 迷ったら、より具体的で出典が確かな方を採用し、判断理由を score_note に書く。
- 実在の人物の言葉を、本人が言っていないのに本人の言葉として載せない。確認できなければ載せない。
