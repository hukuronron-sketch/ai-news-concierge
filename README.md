# AIニュースコンシェルジュ（MVP）

## ファイルの役割
| ファイル | やっていること |
|---|---|
| `feeds.py` | ニュースを集めるRSSの一覧（ここを編集すると取得先が変わる） |
| `fetch_news.py` | RSSから見出し・紹介文・リンクを集める（全文は取らない） |
| `summarize.py` | Claudeに3分類・要約・「なぜ重要か」を作ってもらう |
| `generate.py` | 上の2つを順に動かして `data/` に保存する（1日1回用） |
| `app.py` + `templates/` + `static/` | 画面を表示する |
| `.env` | APIキーを書く場所（自分で作る・人に見せない） |

## 動かし方（PowerShell、このフォルダで）
```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python generate.py --dummy   # 無料の練習モード
python app.py                # → ブラウザで http://localhost:5000
```
本番は `.env.example` を `.env` にコピーしてAPIキーを書き、`python generate.py` か画面の「更新する」ボタン。
