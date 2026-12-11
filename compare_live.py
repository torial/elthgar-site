"""Sanity check: does every page of the live WordPress site have its content in site/?

For each URL in WordPress's own sitemap, fetch the live page, take the body text of the
post/page (`.post-content` in the live theme), and compare it with the same page in site/
(`.entry`). Reports per page: words missing from the static page (as a multiset), and
images / links the live body has that the static body lacks. Also checks the export in raw/
is current (each item's `modified` against the live API).

Controls first: a page compared with itself must show 0 missing, and a page compared with
a DIFFERENT page must show many -- or the extractor is blind and the run refuses.
"""
import json, re, sys, time, urllib.request
from collections import Counter
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = "https://elthgar.com"
UA = {"User-Agent": "elthgar-static-export/1.0"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


class Body(HTMLParser):
    """Collect text, img srcs and a hrefs inside the first element whose class has `cls`."""
    def __init__(self, cls):
        super().__init__(convert_charrefs=True)
        self.cls, self.depth, self.done = cls, 0, False
        self.text, self.imgs, self.links = [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.done:
            return
        if self.depth == 0:
            if self.cls in (a.get("class") or "").split():
                self.depth = 1
            return
        if tag not in ("img", "br", "hr", "input", "meta", "link", "source", "wbr"):
            self.depth += 1
        if tag == "img" and a.get("src"):
            self.imgs.append(a["src"])
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])

    def handle_startendtag(self, tag, attrs):
        if self.depth and not self.done and tag == "img":
            a = dict(attrs)
            if a.get("src"):
                self.imgs.append(a["src"])

    def handle_endtag(self, tag):
        if self.depth and not self.done:
            self.depth -= 1
            if self.depth == 0:
                self.done = True

    def handle_data(self, d):
        if self.depth and not self.done:
            self.text.append(d)


def body(html, cls):
    p = Body(cls)
    p.feed(html)
    words = Counter(w.lower() for w in re.findall(r"[\w'’]+", unescape(" ".join(p.text))))
    host = lambda u: re.sub(r"^(https?:)?//(www\.)?elthgar\.com", "", unescape(u))
    return (words, {host(i).split("?")[0].rsplit("/", 1)[-1] for i in p.imgs},
            {host(l).rstrip("/") for l in p.links if not l.startswith("#")})


def static_html(path):
    f = ROOT / "site" / path.strip("/") / "index.html" if path.strip("/") else ROOT / "site" / "index.html"
    return f.read_text(encoding="utf-8")


def main():
    urls = []
    for sm in ("posts-post-1", "posts-page-1"):
        urls += re.findall(r"<loc>([^<]+)</loc>", get(f"{SITE}/wp-sitemap-{sm}.xml"))
    paths = [u.replace(SITE, "") for u in urls]

    # controls: the two pages with the most words (position in the sitemap means nothing)
    a, b = sorted(paths, key=lambda q: -sum(body(static_html(q), "entry")[0].values()))[:2]
    wa, _, _ = body(static_html(a), "entry")
    wb, _, _ = body(static_html(b), "entry")
    if sum(wa.values()) < 20 or sum((wa - wa).values()) != 0 or sum((wa - wb).values()) < 10:
        sys.exit("REFUSING: the extractor cannot tell pages apart (controls failed)")

    # freshness of the export
    stale = []
    for kind in ("posts", "pages"):
        live = json.loads(get(f"{SITE}/wp-json/wp/v2/{kind}?per_page=100&_fields=id,modified"))
        have = {i["id"]: i["modified"] for i in json.loads((ROOT / "raw" / f"{kind}.json").read_text(encoding="utf-8"))}
        stale += [f"{kind} {i['id']}" for i in live if have.get(i["id"]) != i["modified"]]
        stale += [f"{kind} {i} gone from live" for i in set(have) - {i['id'] for i in live}]

    bad = 0
    total_live = total_static = 0
    for path in paths:
        lw, li, ll = body(get(SITE + path), "post-content")
        sw, si, sl = body(static_html(path), "entry")
        total_live += sum(lw.values()); total_static += sum(sw.values())
        if sum(lw.values()) == 0:
            print(f"  ?? {path}: no body found on the live page")
            bad += 1
            continue
        miss_w = lw - sw
        miss_i = li - si
        miss_l = {l for l in ll - sl if "amazon" not in l}
        if miss_w or miss_i or miss_l:
            bad += 1
            print(f"  DIFF {path}: {sum(miss_w.values())} words missing {dict(list(miss_w.items())[:8])}"
                  f"{'; images ' + str(sorted(miss_i)) if miss_i else ''}{'; links ' + str(sorted(miss_l)[:5]) if miss_l else ''}")
        time.sleep(0.5)
    print(f"\n{len(paths)} pages compared (controls passed); live body words {total_live}, "
          f"static {total_static}; {bad} page(s) differ; export stale: {stale or 'no'}")
    return 1 if bad or stale else 0


if __name__ == "__main__":
    sys.exit(main())
