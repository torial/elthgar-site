"""Fetch the live WordPress content once into raw/ (JSON) and raw/uploads/ (images).

build.py reads only raw/, so rebuilding never touches the server. Re-run this only to
pick up a change made in WordPress.
"""
import json, re, sys, urllib.request, urllib.parse
from pathlib import Path

SITE = "https://elthgar.com"
ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
UA = {"User-Agent": "elthgar-static-export/1.0"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), dict(r.headers)


def fetch_all(kind):
    items, page = [], 1
    while True:
        body, hdr = get(f"{SITE}/wp-json/wp/v2/{kind}?per_page=100&page={page}&context=view")
        items.extend(json.loads(body))
        pages = int(hdr.get("X-WP-TotalPages") or hdr.get("x-wp-totalpages") or 1)
        total = int(hdr.get("X-WP-Total") or hdr.get("x-wp-total") or len(items))
        if page >= pages:
            break
        page += 1
    if len(items) != total:
        sys.exit(f"{kind}: fetched {len(items)} but the server says {total} -- refusing")
    return items


UPLOAD = re.compile(r"""(?:https?:)?//(?:www\.)?elthgar\.com/wp-content/uploads/[^\s"'<>),]+""", re.I)


def main():
    RAW.mkdir(exist_ok=True)
    data = {}
    for kind in ("posts", "pages", "media", "categories"):
        data[kind] = fetch_all(kind)
        (RAW / f"{kind}.json").write_text(json.dumps(data[kind], indent=1, ensure_ascii=False),
                                          encoding="utf-8", newline="\n")
        print(f"{kind}: {len(data[kind])}")

    # Every upload referenced by any content (incl. srcset variants), every media item's
    # original, and the header image.
    refs = set()
    for kind in ("posts", "pages"):
        for it in data[kind]:
            refs.update(UPLOAD.findall(it["content"]["rendered"]))
            refs.update(UPLOAD.findall(it.get("excerpt", {}).get("rendered", "")))
    for m in data["media"]:
        refs.add(m["source_url"])
    refs.add(f"{SITE}/wp-content/uploads/2015/04/cropped-Tuon1.jpg")

    paths = {}
    for u in refs:
        p = urllib.parse.urlparse(u if u.startswith("http") else "https:" + u)
        paths[urllib.parse.unquote(p.path)] = p.path
    ok, missing, size = 0, [], 0
    for local, remote in sorted(paths.items()):
        dest = RAW / local.lstrip("/").replace("wp-content/", "", 1)
        if dest.exists():
            ok += 1; size += dest.stat().st_size; continue
        try:
            body, _ = get(SITE + remote)
        except Exception as e:  # noqa: BLE001 -- report, do not stop
            missing.append(f"{remote}: {e}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        ok += 1; size += len(body)
    print(f"uploads: {len(paths)} referenced, {ok} downloaded ({size/1e6:.1f} MB)")
    for m in missing:
        print("  MISSING", m)


if __name__ == "__main__":
    main()
