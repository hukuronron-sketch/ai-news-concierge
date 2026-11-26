"""公開用のページ（site/index.html）を作る。GitHub Pagesにはこの site フォルダを載せる。

使い方: python generate.py のあとに  python build_static.py
"""

import shutil
from pathlib import Path

from app import CATEGORIES, app
from generate import load_latest

ROOT = Path(__file__).parent
OUT = ROOT / "site"


def build() -> Path:
    data = load_latest()
    if data is None:
        raise SystemExit("data/latest.json がありません。先に python generate.py を実行してください。")

    OUT.mkdir(exist_ok=True)
    with app.app_context():
        html = app.jinja_env.get_template("index.html").render(
            data=data, categories=CATEGORIES, public=True, messages=[],
            css_href="style.css", refresh_url="",
        )
    (OUT / "index.html").write_text(html, encoding="utf-8")
    shutil.copy(ROOT / "static" / "style.css", OUT / "style.css")
    return OUT / "index.html"


if __name__ == "__main__":
    print("作成しました:", build())
