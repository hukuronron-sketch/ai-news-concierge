"""自分のパソコンで画面を確かめるための小さなWebサーバー。
起動: python app.py → ブラウザで http://localhost:5000
公開版と同じ web/ の画面を使い、データは data-local/ から読みます。
"""

from datetime import datetime, timedelta

from flask import Flask, jsonify, send_from_directory

from fetch_news import JST
from generate import DATA_DIR, ROOT, load_day, run

app = Flask(__name__)
WEB_DIR = ROOT / "web"
COOLDOWN = timedelta(minutes=10)  # 押しすぎによる無料枠の使いすぎを防ぐ


@app.get("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.get("/data/<path:name>")
def data(name):
    return send_from_directory(DATA_DIR, name, max_age=0)


@app.get("/<path:name>")
def web_files(name):
    return send_from_directory(WEB_DIR, name, max_age=0)


@app.post("/refresh")
def refresh():
    today = load_day(f"{datetime.now(JST):%Y-%m-%d}")
    if today and today.get("model") != "dummy":
        if datetime.now(JST) - datetime.fromisoformat(today["generated_at"]) < COOLDOWN:
            return jsonify(ok=False, message="さっき更新したばかりです。10分ほどあけてからもう一度押してください。")
    try:
        run()
        return jsonify(ok=True, message="最新のニュースに更新しました。")
    except Exception as e:  # 初心者向けに、原因を画面に出す
        return jsonify(ok=False, message=f"更新に失敗しました: {e}")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
