"""Check that every internal href/src in site/ resolves to a file.

Plants one broken link in a scratch copy first and refuses to report clean unless that
control is caught (a checker that cannot see a broken link reports zero broken links).
Images under /wp-content/uploads/ are reported separately: they are expected to be
missing until recovered (the live server lost them), and must not hide a broken page link.
"""
import re, shutil, sys, tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
REF = re.compile(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""", re.I)


def resolves(site, url):
    p = unquote(urlparse(url).path)
    target = site / p.lstrip("/")
    return target.is_file() or (target / "index.html").is_file()


def scan(site):
    broken, images, pages = [], set(), 0
    for f in site.rglob("*.html"):
        pages += 1
        for url in REF.findall(f.read_text(encoding="utf-8")):
            if not url.startswith("/") or url.startswith("//"):
                continue
            if resolves(site, url):
                continue
            if url.startswith("/wp-content/uploads/"):
                images.add(url)
            else:
                broken.append((f.relative_to(site).as_posix(), url))
    return pages, broken, images


def main():
    site = ROOT / "site"
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "site"
        shutil.copytree(site, copy)
        idx = copy / "index.html"
        idx.write_text(idx.read_text(encoding="utf-8").replace(
            "</main>", '<a href="/no-such-page-control/">x</a></main>'), encoding="utf-8")
        _, b, _ = scan(copy)
        if not any(u == "/no-such-page-control/" for _, u in b):
            sys.exit("REFUSING: the planted broken link was not detected -- the checker is blind")
    pages, broken, images = scan(site)
    print(f"{pages} html files scanned; control caught; {len(broken)} broken internal link(s); "
          f"{len(images)} image(s) not yet present")
    for f, u in broken:
        print(f"  BROKEN {u}   (in {f})")
    for u in sorted(images):
        print(f"  IMAGE  {u}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
