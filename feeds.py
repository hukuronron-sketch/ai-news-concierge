"""ニュースを集めるRSSの一覧。行を足したり消したりすれば、取得先を変えられます。"""

from urllib.parse import quote


def _gn(query: str) -> str:
    """Google Newsの検索RSSのURLを作る（日本語や空白をURL用に変換）。"""
    return "https://news.google.com/rss/search?hl=ja&gl=JP&ceid=JP:ja&q=" + quote(query)


FEEDS = [
    # NHK（カテゴリ別）
    ("NHK 主要", "https://www.nhk.or.jp/rss/news/cat0.xml"),
    ("NHK 社会", "https://www.nhk.or.jp/rss/news/cat1.xml"),
    ("NHK 科学・医療", "https://www.nhk.or.jp/rss/news/cat3.xml"),
    ("NHK 政治", "https://www.nhk.or.jp/rss/news/cat4.xml"),
    ("NHK 経済", "https://www.nhk.or.jp/rss/news/cat5.xml"),
    ("NHK 国際", "https://www.nhk.or.jp/rss/news/cat6.xml"),
    # Google News（トップと、学生・就活に関係するキーワード）
    ("Google News トップ", "https://news.google.com/rss?hl=ja&gl=JP&ceid=JP:ja"),
    ("Google News 大学生", _gn("大学生 when:2d")),
    ("Google News 就活", _gn("就活 OR 新卒採用 when:2d")),
    ("Google News 奨学金・学費", _gn("奨学金 OR 学費 when:3d")),
]

# 1日に集める記事の上限
MAX_ARTICLES = 100
