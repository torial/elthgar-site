"""Build the static elthgar.com into site/ from raw/ (no network).

Every URL the WordPress site served keeps working:
  posts      /YYYY/MM/slug/            pages     /slug/ and /parent/child/
  home       /  /page/2/ ...           category  /category/<slug>/ (+ /page/N/)
  archives   /YYYY/MM/                 images    /wp-content/uploads/... (same paths)
  feed       /feed.xml (RSS 2.0)
The look follows the ZeeStyle theme (ThemeZee, GPL) with its green colour scheme, as the
site wore it until 2024; the CSS is a re-creation in assets/style.css, not the theme's file.
"""
import html, json, re, shutil
from collections import defaultdict
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW, OUT = ROOT / "raw", ROOT / "site"
SITE_URL = "https://elthgar.com"
TITLE, TAGLINE = "Elthgar", "the dark land"
PER_PAGE = 20                               # the WordPress setting (20 on the home page)
AUTHORS = {1: "Sean (Author)", 3229: "Sean McKay"}   # as the site displayed them
AUTHOR_SLUGS = {1: "admin", 3229: "mckay_sean"}       # /author/<slug>/ as the live site links them

# The menu as the site had it (Appearance > Menus), captured from the 2024 page.
MENU = [
    ("Home", "/", []),
    ("Maps", "/sample-page/", [("The Continent of Elthgar", "/the-continent-of-elthgar/"),
        ("Torial", "/torial/"), ("Tuon Tribes", "/tuon-tribes/"), ("Pyrr", "/pyrr/"),
        ("Muza", "/muze/"), ("Senas", "/senas/")]),
    ("Races of Elthgar", "/races/", [("Barel", "/barel/"), ("Daalus", "/daalus/"),
        ("Human", "/human/"), ("Tuon", "/tuon/"), ("Poleysez", "/poleysez/"),
        ("Maeuw", "/mauew/"), ("Nanae", "/nanae/")]),
    ("Art", "/art/", [("About the Artist", "/art/about-the-artist/")]),
    ("Friends of Elthgar", "/friends-of-elthgar/",
        [("Hugo 2015 Reviews", "/friends-of-elthgar/hugo-2015-reviews/")]),
    ("Glossary", "/glossary/", [
        ("Distances, Timeline, and Misc measurements", "/glossary/distances-timeline-and-misc-measurements/"),
        ("Episode 1 Cast", "/glossary/episode-1-cast/"), ("Episode 2 Cast", "/glossary/episode-2-cast/"),
        ("Gods", "/glossary/gods/"),
        ("Prophets, Priests and Servants of the Gods", "/glossary/prophets-priests-and-servants-of-the-gods/"),
        ("Kings, Royalty, Rulers, and Officials", "/glossary/kings-royalty-and-officials/"),
        ("Military", "/glossary/military/"), ("Minor Characters", "/glossary/minor-characters/"),
        ("Old List", "/glossary-and-cast-of-characters/")]),
]

# The "Scourge of Torial Episodes" sidebar widget held two Amazon iframe ads (a widget
# Amazon has retired). Plain links to the same products, same associate tag.
BOOKS = [
    ("Tears of the Tuon", "Episode I &middot; Kindle", "https://www.amazon.com/dp/B00XVI8QVI?tag=elthgar-20"),
    ("Tears of the Tuon", "Episode I &middot; paperback", "https://www.amazon.com/dp/151190514X?tag=elthgar-20"),
]

# The live server lost wp-content/uploads; images came back from the Wayback Machine,
# which never captured these sizes. Each is shown by a smaller size of the SAME image
# that was captured. Put the original in raw/uploads/ and the stand-in stops applying.
STAND_INS = {
    "2015/05/finaltuon-e1430892629467.jpg": "2015/05/finaltuon-225x300.jpg",
    "2021/05/torial_map-scaled.jpg": "2021/05/torial_map-683x1024.jpg",
}

SITE_HOST = re.compile(r"https?://(?:www\.)?elthgar\.com(?=[/?\"'#]|$)", re.I)


def load(kind):
    return json.loads((RAW / f"{kind}.json").read_text(encoding="utf-8"))


def path_of(link):
    return SITE_HOST.sub("", link) or "/"


def when(item):
    return datetime.fromisoformat(item["date"])


def nice(d):
    return f"{d:%B} {d.day}, {d.year}"


def esc(s):
    return html.escape(s, quote=True)


class Site:
    def __init__(self):
        self.posts = sorted(load("posts"), key=when, reverse=True)
        self.pages = load("pages")
        self.cats = {c["id"]: c for c in load("categories")}
        self.by_id = {}
        for it in self.posts + self.pages:
            self.by_id[it["id"]] = path_of(it["link"])
        self.written = []

    # -- content ---------------------------------------------------------------
    def fix(self, content):
        """Point the site's own links at the static paths."""
        def qid(m):
            target = self.by_id.get(int(m.group(2)))
            return target if target else m.group(0)
        content = re.sub(r"https?://(?:www\.)?elthgar\.com/?\?(page_id|p)=(\d+)", qid, content)
        # srcset/sizes list WordPress's resized variants; only the files a page's `src`
        # names were kept, and a browser may pick a missing variant over a present src.
        content = re.sub(r'\s(?:srcset|sizes)="[^"]*"', "", content)
        content = SITE_HOST.sub("", content)
        content = self.amazon(content)
        for lost, kept in STAND_INS.items():
            if not (RAW / "uploads" / lost).exists():
                content = content.replace(f"/wp-content/uploads/{lost}", f"/wp-content/uploads/{kept}")
        return content

    @staticmethod
    def amazon(content):
        """Amazon's ad widgets (ws-na / ir-na.amazon-adsystem.com) are retired: the iframes
        and product images render as broken boxes, and the ir-na images are 1x1 trackers.
        Trackers go; each widget becomes a plain link to the same product and tag."""
        content = re.sub(r'<img[^>]*ir-na\.amazon-adsystem\.com[^>]*>', "", content)
        content = re.sub(r'<img[^>]*ws-na\.amazon-adsystem\.com[^>]*>',
                         '<span class="amazon-link">View on Amazon</span>', content)

        def frame(m):
            q = html.unescape(m.group(0))
            asin = re.search(r"asins=([A-Z0-9]{10})", q)
            tag = re.search(r"tracking_id=([\w-]+)", q)
            if not asin:
                return ""
            href = f"https://www.amazon.com/dp/{asin.group(1)}" + (f"?tag={tag.group(1)}" if tag else "")
            return f'<a class="amazon-link" href="{href}" rel="sponsored noopener" target="_blank">View on Amazon</a>'
        return re.sub(r'<iframe[^>]*amazon-adsystem\.com.*?</iframe>', frame, content, flags=re.S)

    # -- chrome ----------------------------------------------------------------
    def menu(self, here):
        out = ['<ul class="menu">']
        for label, href, kids in MENU:
            cur = ' class="current"' if href == here or any(k[1] == here for k in kids) else ""
            out.append(f'<li{cur}><a href="{href}">{esc(label)}</a>')
            if kids:
                out.append('<ul class="sub-menu">' + "".join(
                    f'<li><a href="{h}">{esc(l)}</a></li>' for l, h in kids) + "</ul>")
            out.append("</li>")
        out.append("</ul>")
        return "".join(out)

    def sidebar(self):
        books = "".join(f'<li class="book"><a href="{u}" rel="sponsored noopener" target="_blank">'
                        f'<strong>{t}</strong><span>{sub}</span></a></li>' for t, sub, u in BOOKS)
        recent = "".join(f'<li><a href="{path_of(p["link"])}">{p["title"]["rendered"]}</a></li>'
                         for p in self.posts[:5])
        months = []
        for (y, m), ps in sorted(self.by_month().items(), reverse=True):
            months.append(f'<li><a href="/{y:04d}/{m:02d}/">{nice(datetime(y, m, 1)).split(" ")[0]} {y}</a></li>')
        cats = "".join(f'<li><a href="/category/{c["slug"]}/">{esc(c["name"])}</a></li>'
                       for c in sorted(self.cats.values(), key=lambda c: c["name"]) if c["count"])
        w = lambda title, body: f'<li class="widget"><h2 class="widgettitle">{title}</h2><ul>{body}</ul></li>'
        return ('<ul id="sidebar">' + w("Scourge of Torial Episodes", books) + w("Recent Posts", recent)
                + w("Archives", "".join(months)) + w("Categories", cats) + "</ul>")

    def page(self, url, title, body, desc=""):
        doc_title = f"{title} | {TITLE}" if title else f"{TITLE} - {TAGLINE}"
        out = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(html.unescape(re.sub('<[^>]+>', '', doc_title)))}</title>
{f'<meta name="description" content="{esc(desc)}">' if desc else ''}
<link rel="stylesheet" href="/assets/style.css">
<link rel="alternate" type="application/rss+xml" title="{TITLE} feed" href="/feed.xml">
<link rel="canonical" href="{SITE_URL}{url}">
</head>
<body>
<div id="wrapper">
  <header id="header">
    <div id="logo"><a href="/"><h1>{TITLE}</h1></a><p class="tagline">{TAGLINE}</p></div>
    <details id="menu-toggle" open><summary>Menu</summary><nav id="navi" aria-label="Main">{self.menu(url)}</nav></details>
    <script>if (matchMedia("(max-width: 900px)").matches) document.getElementById("menu-toggle").removeAttribute("open");</script>
  </header>
  <div id="custom_header"><img src="/wp-content/uploads/2015/04/cropped-Tuon1.jpg" alt="" width="950" height="250"></div>
  <div id="wrap">
    <main id="content">
{body}
    </main>
    {self.sidebar()}
  </div>
  <footer id="footer">Thank you for visiting!<span class="credit">Design after ZeeStyle by ThemeZee</span></footer>
</div>
</body>
</html>
"""
        dest = OUT / url.strip("/") / "index.html" if url != "/" else OUT / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(out, encoding="utf-8", newline="\n")
        self.written.append(url)

    # -- pieces ----------------------------------------------------------------
    def post_html(self, p, single=False):
        d = when(p)
        cats = ", ".join(f'<a href="/category/{self.cats[c]["slug"]}/">{esc(self.cats[c]["name"])}</a>'
                         for c in p["categories"] if c in self.cats)
        link = path_of(p["link"])
        head = (f'<h2 class="post-title">{p["title"]["rendered"]}</h2>' if single else
                f'<h2 class="post-title"><a href="{link}">{p["title"]["rendered"]}</a></h2>')
        return f"""<article class="post">
  {head}
  <div class="postmeta"><a class="date" href="{link}"><time datetime="{p['date']}">{nice(d)}</time></a><a class="author" href="/author/{AUTHOR_SLUGS.get(p['author'], 'admin')}/">{esc(AUTHORS.get(p['author'], 'Sean'))}</a><span class="cats">{cats}</span></div>
  <div class="entry">{self.fix(p['content']['rendered'])}</div>
</article>"""

    def listing(self, base, title, posts, heading=None):
        chunks = [posts[i:i + PER_PAGE] for i in range(0, len(posts), PER_PAGE)] or [[]]
        for n, chunk in enumerate(chunks, 1):
            url = base if n == 1 else f"{base}page/{n}/"
            nav = []
            if n < len(chunks):
                nav.append(f'<a class="older" href="{base}page/{n + 1}/">&laquo; Older Entries</a>')
            if n > 1:
                nav.append(f'<a class="newer" href="{base if n == 2 else f"{base}page/{n - 1}/"}">Newer Entries &raquo;</a>')
            top = f'<h2 class="archive-title">{heading}</h2>' if heading else ""
            body = top + "\n".join(self.post_html(p) for p in chunk) + \
                (f'<nav class="navigation">{"".join(nav)}</nav>' if nav else "")
            self.page(url, title, body)

    def by_month(self):
        g = defaultdict(list)
        for p in self.posts:
            d = when(p)
            g[(d.year, d.month)].append(p)
        return g

    # -- build -----------------------------------------------------------------
    def build(self):
        if OUT.exists():
            shutil.rmtree(OUT)
        OUT.mkdir()
        shutil.copytree(ROOT / "assets", OUT / "assets")
        if (RAW / "uploads").exists():
            shutil.copytree(RAW / "uploads", OUT / "wp-content" / "uploads")

        self.listing("/", "", self.posts)
        for p in self.posts:
            self.page(path_of(p["link"]), p["title"]["rendered"], self.post_html(p, single=True))
        for pg in self.pages:
            body = (f'<article class="post page"><h2 class="post-title">{pg["title"]["rendered"]}</h2>'
                    f'<div class="entry">{self.fix(pg["content"]["rendered"])}</div></article>')
            self.page(path_of(pg["link"]), pg["title"]["rendered"], body)
        for c in self.cats.values():
            ps = [p for p in self.posts if c["id"] in p["categories"]]
            if ps:
                self.listing(f'/category/{c["slug"]}/', c["name"], ps,
                             f'Category: {esc(c["name"])}')
        for (y, m), ps in self.by_month().items():
            label = f'{datetime(y, m, 1):%B} {y}'
            self.listing(f"/{y:04d}/{m:02d}/", label, ps, f"Archive: {label}")
        self.page("/404/", "Not found", '<article class="post"><h2 class="post-title">Not found</h2>'
                  '<div class="entry"><p>That page is not here. Try the menu above, or the '
                  '<a href="/">home page</a>.</p></div></article>')
        # Author archives at WordPress's own addresses (slugs as the live site links them).
        for aid, slug in AUTHOR_SLUGS.items():
            ps = [p for p in self.posts if p["author"] == aid]
            if ps:
                self.listing(f"/author/{slug}/", AUTHORS[aid], ps, f"Posts by {esc(AUTHORS[aid])}")
        shutil.copy(OUT / "404" / "index.html", OUT / "404.html")
        self.feed()
        # Works on any host, GitHub Pages included (which serves 404.html itself and ignores
        # .htaccess): the feed is ALSO written at /feed/ and /comments/feed/ as index.html,
        # so an old subscription keeps resolving without a redirect.
        (OUT / ".htaccess").write_text(
            "ErrorDocument 404 /404.html\n"
            "RedirectMatch 301 ^/feed/?$ /feed.xml\n"
            "RedirectMatch 301 ^/comments/feed/?$ /feed.xml\n", encoding="utf-8", newline="\n")
        for d in ("feed", "comments/feed"):
            (OUT / d).mkdir(parents=True, exist_ok=True)
            shutil.copy(OUT / "feed.xml", OUT / d / "index.html")
        (OUT / ".nojekyll").write_text("", encoding="utf-8")        # GitHub Pages: serve as-is
        (OUT / "CNAME").write_text("elthgar.com\n", encoding="utf-8", newline="\n")
        print(f"{len(self.written)} pages written: {len(self.posts)} posts, {len(self.pages)} pages, "
              f"the rest listings/archives/404")

    def feed(self):
        items = "".join(f"""<item><title>{esc(html.unescape(p['title']['rendered']))}</title>
<link>{SITE_URL}{path_of(p['link'])}</link><guid>{SITE_URL}{path_of(p['link'])}</guid>
<pubDate>{format_datetime(when(p))}</pubDate>
<description>{esc(self.fix(p['content']['rendered']))}</description></item>
""" for p in self.posts[:10])
        (OUT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{TITLE}</title><link>{SITE_URL}/</link>
<description>{TAGLINE}</description>
{items}</channel></rss>
""", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    Site().build()
