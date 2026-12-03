"""公開用のフォルダ（site/）を作る。GitHub Pagesにはこの site フォルダを載せる。

中身: web/ の画面ファイル ＋ data/ に溜まったニュースのJSON（要約とリンクだけ。記事の全文は入っていない）
使い方: python generate.py のあとに  python build_static.py
"""

import shutil

from generate import DATA_DIR, ROOT

OUT = ROOT / "site"


def build():
    if not (DATA_DIR / "index.json").exists():
        raise SystemExit(f"{DATA_DIR.name}/index.json がありません。先に python generate.py を実行してください。")
    # 前回の中身を消す（OneDriveではフォルダ自体を消せないことがあるので、中身だけ消す）
    OUT.mkdir(exist_ok=True)
    for child in OUT.iterdir():
        shutil.rmtree(child) if child.is_dir() else child.unlink()
    shutil.copytree(ROOT / "web", OUT, dirs_exist_ok=True)
    shutil.copytree(DATA_DIR, OUT / "data", dirs_exist_ok=True)
    return OUT


if __name__ == "__main__":
    print("作成しました:", build())
