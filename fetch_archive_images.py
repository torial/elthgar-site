"""Recover uploads that are gone from the live server, from the Wayback Machine.

The live elthgar.com returns 404 for every file under wp-content/uploads (found
2026-12-11), so fetch.py cannot get them. For each referenced upload still missing in
raw/, ask the Wayback CDX index for the newest capture with status 200, and download its
original bytes (the `id_` form, no archive toolbar injected). Reports each file's fate.
"""
import json, re, sys, time, urllib.request, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
UA = {"User-Agent": "elthgar-static-export/1.0 (recovering the owner's own images)"}
UPLOAD = re.compile(r"""(?:https?:)?//(?:www\.)?elthgar\.com/wp-content/uploads/[^\s"'<>),]+""", re.I)


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def referenced():
    refs = set()
    for kind in ("posts", "pages"):
        for it in json.loads((RAW / f"{kind}.json").read_text(encoding="utf-8")):
            refs.update(UPLOAD.findall(it["content"]["rendered"]))
    for m in json.loads((RAW / "media.json").read_text(encoding="utf-8")):
        refs.add(m["source_url"])
    refs.add("https://elthgar.com/wp-content/uploads/2015/04/cropped-Tuon1.jpg")
    out = {}
    for u in refs:
        p = urllib.parse.urlparse(u if u.startswith("http") else "https:" + u).path
        out[urllib.parse.unquote(p)] = p
    return out


def main():
    dry = "--check" in sys.argv
    got = skipped = 0
    lost = []
    for local, remote in sorted(referenced().items()):
        dest = RAW / local.lstrip("/").replace("wp-content/", "", 1)
        if dest.exists():
            skipped += 1
            continue
        # `web/2024id_/<url>` redirects to the capture nearest 2024 and serves the original
        # bytes. (The CDX index refused this machine on 2026-12-11; this form did not.)
        url = f"https://web.archive.org/web/2024id_/http://elthgar.com{remote}"
        try:
            body = get(url, tries=2)
        except Exception as e:  # noqa: BLE001
            lost.append(remote)
            print(f"  NOT RECOVERED {remote}: {e}")
            time.sleep(3)
            continue
        if not body or body[:3] not in (b"\xff\xd8\xff", b"\x89PN", b"GIF"):
            lost.append(remote)
            print(f"  NOT AN IMAGE  {remote} ({body[:40]!r})")
            time.sleep(3)
            continue
        if dry:
            print(f"  available  {remote}")
            got += 1
            time.sleep(3)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        got += 1
        print(f"  recovered  {remote}  ({len(body)//1024} KB)")
        time.sleep(3)
    print(f"\nalready present {skipped}, {'available' if dry else 'recovered'} {got}, not archived {len(lost)}")


if __name__ == "__main__":
    main()
