# AIニュースコンシェルジュ

## ファイルの役割
| ファイル | やっていること |
|---|---|
| `feeds.py` | ニュースを集めるRSSの一覧と、除外する言葉・配信元 |
| `fetch_news.py` | RSSから見出し・紹介文・リンクを集める（全文は取らない） |
| `summarize.py` | AI（Gemini）に3分類・要約・「なぜ重要か」を作ってもらう |
| `generate.py` | 上の2つを動かして、日付ごとのファイル（`2026-12-03.json`）と日付一覧（`index.json`）を保存 |
| `weekly.py` | 週1回、その週（月〜日）の保存済みニュースをAIで「今週のまとめ」にして `data/weekly/` に保存 |
| `.github/workflows/` | `daily.yml`＝毎朝6時、`weekly.yml`＝日曜21時に自動で動く設定 |
| `web/` | 画面（`index.html`・`app.js`・`style.css`）。JSONを読んで表示する |
| `web/tags.json` | 学年・業界・趣味の一覧。AIが付けるタグと設定画面の選択肢は、どちらもこのファイルを使う |
| `build_static.py` | 公開用の `site/` を作る（`web/` ＋ `data/`） |
| `app.py` | 自分のパソコンで画面を確かめるためのサーバー |
| `data/` | GitHubの自動実行が毎朝記録するニュース（要約とリンクだけ） |
| `data-local/` | 自分のパソコンで試したときの保存先（GitHubには上げない） |
| `.env` | APIキーを書く場所（自分で作る・人に見せない） |

## 動かし方（PowerShell、このフォルダで）
```
.venv\Scripts\python.exe generate.py --dummy                  # 無料の練習モード（今日の日付）
.venv\Scripts\python.exe generate.py --dummy --date 2026-12-01 # 日付を指定して練習データを作る
.venv\Scripts\python.exe app.py                               # → ブラウザで http://localhost:5000
```
