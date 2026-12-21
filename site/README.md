# Grünwald Lab website (Quarto)

New version of the lab website, built with [Quarto](https://quarto.org). The old Hugo/blogdown site in the repository root is untouched.

## Preview locally

```bash
cd site
quarto preview
```

Requires Quarto (≥ 1.5) and Python 3 (standard library only).

## Common edits

| To change… | Edit |
|---|---|
| Home page text, stats, research theme cards | `index.qmd` |
| Research themes | `research.qmd` (citations use keys from `data/lab-biblio.bib`) |
| Software cards | `tools.qmd` |
| Current members and alumni | `people.qmd` |
| Contact details, joining the lab | `contact.qmd` |
| Navigation, footer | `_quarto.yml` |
| Colors and fonts | `styles.scss` |

### Add a publication
Add the BibTeX entry to `data/lab-biblio.bib`. The Publications page is rebuilt from it on every render by `scripts/build_publications.py` (grouped by year, duplicate titles removed, APS style). Give entries without a year a `year` field, or they land under "In press".

### Automatic updates
Every Monday a GitHub job (`.github/workflows/update-publications.yml`) asks [OpenAlex](https://openalex.org) for all works linked to Nik's ORCID and adds any new ones to `data/lab-biblio.bib`. It opens a pull request titled "New publications found" listing them; check the entries and merge. Existing entries are never changed, so hand corrections are safe. To run it right away: Actions tab → *Update publications from OpenAlex* → *Run workflow*. To check from your own computer: `python3 scripts/update_from_openalex.py --dry-run`.

OpenAlex finds papers through ORCID, so keeping the ORCID record complete (ORCID can import from Crossref automatically) is what keeps this list complete. Google Scholar has no API and blocks automated access, so it can't be used for this.

### Post news
Create a folder `news/<short-name>/` with an `index.qmd`:

```yaml
---
title: "Congratulations, Dr. Smith!"
date: 2026-12-15
description: "One-sentence summary shown on the news cards."
image: featured.jpg   # optional; put the photo in the same folder
---
Text of the post.
```

The home page shows the three newest posts automatically; there is also an RSS feed at `news/index.xml`.

## Publishing
GitHub Pages serves the `docs/` folder on `main`. You don't need to render or commit `docs/` yourself: whenever a change to `site/` reaches `main`, the *Build website* workflow (`.github/workflows/build-site.yml`) renders the site into `docs/` and commits it. To rebuild by hand: Actions tab → *Build website* → *Run workflow*. To render locally: `cd site && quarto render` (writes to `../docs`).

Old addresses keep working: each news post redirects from its old `/post/...` URL, and the PDFs and images under `files/` and `img/` are kept at their old paths. The old Hugo/blogdown source in the repository root is no longer used to build the site.

`scripts/migrate_from_hugo.py` was a one-off script used to copy the old posts and images over.
