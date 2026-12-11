# elthgar.com as a static site

elthgar.com ran on WordPress with the ZeeStyle theme (ThemeZee, green colour scheme). A
WordPress update broke the theme, and nothing on the site needs a backend: it has no
comments, no forms, and no logged-in users. This project turns it into plain HTML files
that any web host can serve, styled like the site was until 2024.

## Layout

| path | what it is |
|---|---|
| `raw/*.json` | the content, exported from the live WordPress REST API (posts, pages, media, categories) |
| `raw/uploads/` | the images, under their original `YYYY/MM/` paths |
| `assets/style.css` | the theme: a re-creation of ZeeStyle's green scheme, not the theme's own file |
| `fetch.py` | re-exports the content from WordPress into `raw/` (only needed if WordPress changes) |
| `fetch_archive_images.py` | recovers images from the Wayback Machine (see "Images" below) |
| `build.py` | builds `site/` from `raw/` + `assets/`; never touches the network |
| `linkcheck.py` | checks every internal link and image in `site/` |
| `site/` | the output: upload this folder's contents to the web root |

## Build

```
python build.py
python linkcheck.py
```

`linkcheck.py` first plants a broken link in a scratch copy and refuses to report "clean"
unless it catches it. It then prints the pages scanned, the broken internal links (which
should be 0), and any images still missing.

To preview locally, run `python -m http.server 8766 --directory site` and open
http://localhost:8766/. The pages use root-relative links, so opening the files directly
from disk does not work.

## Deploy

Upload the **contents** of `site/` to the domain's web root, the folder that holds
WordPress's `index.php`, `wp-content/` and so on.

- `site/wp-content/uploads/` reuses WordPress's own image paths, so old image links keep
  working.
- Back up and remove the WordPress files (PHP, `wp-admin/`, `wp-includes/`). A leftover
  `index.php` can take precedence over `index.html` on some hosts.
- Keep the database export as a backup; nothing reads it after the switch.
- The build writes `site/.htaccess`, which replaces WordPress's own (the host is
  LiteSpeed, which reads Apache `.htaccess` files). It serves `404.html` for missing
  pages, sends `/feed/` and `/comments/feed/` to `/feed.xml`, and sends `/author/<name>/`
  (WordPress's author pages) to the home page.

## Every old URL still works

- Posts: `/YYYY/MM/slug/`
- Pages: `/slug/` and `/parent/child/`
- Category listings: `/category/<slug>/`
- Monthly archives: `/YYYY/MM/`
- Home page: `/`, then `/page/2/` (20 posts per page, the WordPress setting)

Checked against WordPress's own sitemap (`/wp-sitemap.xml`, independent of the export
the build reads): all 58 of its URLs exist in `site/`.

Links written in posts as `?page_id=NN` or `?p=NN` are rewritten to the real paths. The
feed moved from `/feed/` to `/feed.xml`; a static host cannot serve a feed at a
directory URL.

## Decisions

- **The menu** is the WordPress menu as captured from the 2024 page, including the
  dropdowns. It is hard-coded in `build.py` (`MENU`). On screens narrower than 900 px it
  collapses behind a "Menu" button. The original was a fixed 1250 px layout with no phone
  layout.
- **The sidebar** keeps the Episodes, Recent Posts, Archives and Categories widgets. It
  drops Search, Meta/Log in and Recent Comments, which all need a backend (there were no
  comments).
- **Amazon:** the "Scourge of Torial Episodes" widget and four posts used Amazon's ad
  widgets (`ws-na` / `ir-na.amazon-adsystem.com`), which Amazon has retired; they render as
  broken boxes.
  - Each widget is now a plain "View on Amazon" link to the same product, keeping the
    `elthgar-20` associate tag.
  - The 1x1 tracking images are removed.
- **Authors:** WordPress's user list is private, so the two author IDs are mapped in
  `build.py` (`AUTHORS`) to the names the site displayed.
- **Removed:** the StatCounter snippet, the "Comments Off" labels, and the Google font.
  The theme named "Jockey One", but after Verdana, so it never displayed.

## Images: the concern a maintainer most needs to know

On 2026-12-11 the live server returned 404 for every file under `wp-content/uploads/`,
28 of 28. The WordPress database still lists the images, but the files are gone.

`fetch_archive_images.py` recovered 13 of them from the Wayback Machine, which holds what
the pages show. Two sizes the archive never captured are drawn from a smaller size of the
same image (`STAND_INS` in `build.py`):

| missing | drawn from |
|---|---|
| `finaltuon-e1430892629467.jpg` | `finaltuon-225x300.jpg` |
| `torial_map-scaled.jpg` | `torial_map-683x1024.jpg` |

One image is in no capture: **`2015/05/MapT-e1432086945139.jpg`**, used on "Tuon Tribes",
"Pyrr" and "About the Artist". It shows as a broken image until the original is put in
`raw/uploads/2015/05/` and the site is rebuilt. The same goes for any better original:
drop it into `raw/uploads/` under its path and rebuild, and the stand-in stops applying.
