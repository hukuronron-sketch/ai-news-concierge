"""ニュースを集めるRSSの一覧と、取得のルール。行を足したり消したりすれば、取得先を変えられます。"""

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
    # Google News（トップと、学生・就活の生活やお金に関わるキーワード）
    ("Google News トップ", "https://news.google.com/rss?hl=ja&gl=JP&ceid=JP:ja"),
    ("Google News 学費・奨学金", _gn("奨学金 OR 授業料 OR 学費 OR 修学支援 when:3d")),
    ("Google News 大学・教育政策", _gn("大学生 文部科学省 OR 大学入試 OR 大学 制度 when:3d")),
    ("Google News 若者の生活", _gn("最低賃金 OR アルバイト 時給 OR 年収の壁 OR 若者 物価 when:3d")),
    ("Google News 就活・採用", _gn("新卒採用 OR 就活 OR 初任給 OR インターンシップ when:3d")),
    ("Google News 業界動向", _gn("業績 OR 賃上げ OR 春闘 OR 利上げ OR 業界再編 when:2d")),
]

# 1日に集める記事の上限と、1つのRSSから取る上限（特定の配信元にかたよらないように）
MAX_ARTICLES = 100
PER_FEED = 15
# これより古い記事は使わない（日数）
MAX_AGE_DAYS = 3

# 宣伝・お知らせが中心の配信元（含まれていたら除外）
BLOCKED_SOURCES = [
    "PR TIMES", "@Press", "ValuePress", "共同通信PRワイヤー", "Digital PR Platform",
    "ドリームニューズ", "NEWSCAST", "BCN+R", "区報",
]
# タイトルにこの言葉があれば除外（宣伝・告知・イベント案内など）
BLOCKED_TITLE_WORDS = [
    "プレスリリース", "キャンペーン", "のお知らせ", "開催決定", "参加者募集", "応募受付",
    "プレゼント", "セール", "クーポン", "【PR】", "PR：",
    # ニュースではない株価ページ・定型の記事
    "株価・株式情報", "株価・株主優待", "短期シナリオ", "先読み株式相場", "午前終値", "午後終値",
    "【動画】", "首相動静", "天気予報", "【漫画】",
]
