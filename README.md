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

Either route serves the same `site/` folder.

**GitHub Pages (recommended).** `.github/workflows/pages.yml` runs `build.py` and
`linkcheck.py` on every push to `main` and publishes `site/`. A failing link check stops
the deploy, and the previous version stays live. One-time setup:

1. Push this repository to GitHub, then set Settings > Pages > Source to "GitHub Actions".
2. At the DNS provider (Epik), point `elthgar.com` at GitHub with A records
   `185.199.108.153`, `185.199.109.153`, `185.199.110.153` and `185.199.111.153`. Point
   `www` at `<user>.github.io` with a CNAME. Leave the MX (mail) records alone.
3. In Settings > Pages, enter `elthgar.com` as the custom domain (the build also writes
   `site/CNAME`), and tick "Enforce HTTPS" once the certificate is issued.
4. Retire the WordPress install once the site answers from GitHub.

Live setup (2026-12-11): the repository is `torial/elthgar-site`, Pages builds from
GitHub Actions, and the custom domain is `elthgar.com` with HTTPS enforced (Let's Encrypt
certificate, renewed by GitHub). DNS is in the Epik hosting control panel's Zone Editor (nameservers
`epsilon1/2.kc.epik.com`).

**Mail warning.** The MX record points at `mail.elthgar.com`, which has its own A record
pointing at the Epik hosting server (`66.223.49.32`). Changing the `elthgar.com` A
records does not touch mail. Cancelling the Epik hosting plan, or changing
`mail.elthgar.com`, would stop elthgar.com email.

The build writes `site/.nojekyll` so Pages serves the files as they are.

**Upload to the existing host instead.** Upload the **contents** of `site/` to the web
root, the folder that holds WordPress's `index.php`, `wp-content/` and so on.

- Back up and remove the WordPress files (PHP, `wp-admin/`, `wp-includes/`). A leftover
  `index.php` can take precedence over `index.html`.
- `site/.htaccess` replaces WordPress's own (the host is LiteSpeed, which reads Apache
  `.htaccess` files). It serves `404.html` for missing pages and redirects `/feed/` to
  `/feed.xml`.

**Either way:**

- Old image links keep working, because `site/wp-content/uploads/` reuses WordPress's
  image paths.
- Keep the database export as a backup; nothing reads it after the switch.

## Every old URL still works

- Posts: `/YYYY/MM/slug/`
- Pages: `/slug/` and `/parent/child/`
- Category listings: `/category/<slug>/`
- Monthly archives: `/YYYY/MM/`
- Home page: `/`, then `/page/2/` (20 posts per page, the WordPress setting)
- Author pages: `/author/admin/` and `/author/mckay_sean/`
- Feeds: `/feed/` and `/comments/feed/`, the same RSS as `/feed.xml`

Checked against WordPress's own sitemap (`/wp-sitemap.xml`, independent of the export
the build reads): all 58 of its URLs exist in `site/`.

Links written in posts as `?page_id=NN` or `?p=NN` are rewritten to the real paths.
`compare_live.py` checks every page's body text, images and links against the live
WordPress.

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

One image was in no capture at all: `2015/05/MapT-e1432086945139.jpg`, the Tuon Tribes
and Pyrr map, used on "Tuon Tribes", "Pyrr" and "About the Artist". It came from
`C:\Projects\writing\Stories\elthgar_com_excavation\MapT_2015.jpg`, at exactly the
2250x1500 size WordPress recorded for it.

To use a better original of any image, put it in `raw/uploads/` under its path and
rebuild; the stand-in stops applying.
