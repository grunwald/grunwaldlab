"""Add new publications to data/lab-biblio.bib from OpenAlex.

OpenAlex (https://openalex.org) is a free, open index of scholarly works. It
links papers to authors by ORCID, so new papers usually show up within days
of publication with no manual entry.

What this does:
  1. Fetches every work linked to the ORCID below.
  2. Skips anything already in the .bib (same DOI or same title), plus
     errata, retractions, datasets and other non-paper records.
  3. Appends the rest to the .bib as new entries tagged
     `note = {Added automatically from OpenAlex}` so they are easy to spot.

Existing entries are never changed or removed, so hand-made corrections stay.

Usage:  python3 scripts/update_from_openalex.py [--dry-run] [--from-file works.json]
Runs weekly in GitHub Actions (.github/workflows/update-publications.yml),
which opens a pull request when it finds something new.
"""
import argparse
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ORCID = "0000-0003-1656-7602"  # Niklaus J. Grünwald
ROOT = Path(__file__).resolve().parent.parent
BIB = ROOT / "data" / "lab-biblio.bib"

KEEP_TYPES = {"article", "review", "book-chapter", "letter", "preprint", "book"}
SKIP_TITLE = re.compile(r"^(erratum|correction|corrigendum|retraction|author correction)\b", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def existing(bibtext):
    dois = {d.lower().strip() for d in re.findall(
        r"doi\s*=\s*[{\"]\s*(?:https?://(?:dx\.)?doi\.org/)?([^}\"]+)", bibtext, re.I)}
    titles = set()
    for m in re.finditer(r"\btitle\s*=\s*", bibtext, re.I):
        i = m.end()
        if bibtext[i] == "{":
            depth, k = 0, i
            while k < len(bibtext):
                depth += bibtext[k] == "{"
                depth -= bibtext[k] == "}"
                if depth == 0:
                    break
                k += 1
            titles.add(norm(bibtext[i + 1:k]))
        elif bibtext[i] == '"':
            titles.add(norm(bibtext[i + 1:bibtext.find('"', i + 1)]))
    keys = set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", bibtext))
    return dois, titles, keys


def fetch_works():
    mailto = os.environ.get("OPENALEX_MAILTO", "")
    works, cursor = [], "*"
    while cursor:
        q = {
            "filter": f"author.orcid:{ORCID}",
            "per-page": "200",
            "cursor": cursor,
            "select": "id,doi,title,publication_year,type,authorships,"
                      "primary_location,biblio,is_retracted,is_paratext",
        }
        if mailto:
            q["mailto"] = mailto
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode(q)
        with urllib.request.urlopen(url, timeout=60) as r:
            data = json.load(r)
        works += data.get("results", [])
        cursor = data.get("meta", {}).get("next_cursor")
        if not data.get("results"):
            break
    return works


def bib_escape(s):
    return (s or "").replace("&", r"\&").replace("%", r"\%").replace("\n", " ").strip()


def make_key(work, keys):
    first = (work.get("authorships") or [{}])[0].get("author", {}).get("display_name", "anon")
    family = norm(first.split()[-1]) if first.split() else "anon"
    word = next((norm(w) for w in re.findall(r"[A-Za-z]{4,}", work.get("title") or "")
                 if w.lower() not in {"with", "from", "that", "using", "into", "their", "this"}), "work")
    base = f"{family}{work.get('publication_year') or ''}{word}"
    key, n = base, 1
    while key in keys:
        n += 1
        key = f"{base}{chr(96 + n)}"
    keys.add(key)
    return key


def to_bibtex(work, key):
    loc = work.get("primary_location") or {}
    src = re.sub(r"[®™]", "", (loc.get("source") or {}).get("display_name", "")).strip()
    b = work.get("biblio") or {}
    pages = "--".join(p for p in (b.get("first_page"), b.get("last_page")) if p)
    authors = " and ".join(bib_escape(a.get("author", {}).get("display_name", ""))
                           for a in work.get("authorships", []))
    doi = re.sub(r"^https?://doi\.org/", "", work.get("doi") or "")
    entry = "incollection" if work.get("type") == "book-chapter" else "article"
    fields = [
        ("title", "{" + bib_escape(work.get("title")) + "}"),  # double braces keep capitalization
        ("author", authors),
        ("journal" if entry == "article" else "booktitle", bib_escape(src)),
        ("volume", b.get("volume")),
        ("number", b.get("issue")),
        ("pages", pages),
        ("year", work.get("publication_year")),
        ("doi", doi),
        ("note", "Added automatically from OpenAlex"),
    ]
    body = ",\n".join(f"  {k}={{{v}}}" for k, v in fields if v)
    return f"@{entry}{{{key},\n{body}\n}}\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="list new works, change nothing")
    ap.add_argument("--from-file", help="read OpenAlex results from a JSON file (for testing)")
    args = ap.parse_args()

    bibtext = BIB.read_text(encoding="utf-8")
    dois, titles, keys = existing(bibtext)
    if args.from_file:
        works = json.loads(Path(args.from_file).read_text())["results"]
    else:
        works = fetch_works()

    new = []
    for w in works:
        title = w.get("title") or ""
        doi = re.sub(r"^https?://doi\.org/", "", w.get("doi") or "").lower()
        if (w.get("type") not in KEEP_TYPES or w.get("is_retracted") or w.get("is_paratext")
                or SKIP_TITLE.search(title) or not title):
            continue
        if (doi and doi in dois) or norm(title) in titles:
            continue
        dois.add(doi)
        titles.add(norm(title))
        new.append(w)

    new.sort(key=lambda w: -(w.get("publication_year") or 0))
    print(f"OpenAlex returned {len(works)} works; {len(new)} not yet in {BIB.name}.")
    for w in new:
        print(f"  + {w.get('publication_year')}  {w.get('title')}")
    if args.dry_run or not new:
        return 0
    entries = "".join("\n" + to_bibtex(w, make_key(w, keys)) for w in new)
    BIB.write_text(entries.lstrip("\n") + "\n" + bibtext, encoding="utf-8")
    # Summary for the pull request body
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    lines = [f"- {w.get('publication_year')}: {w.get('title')} (https://doi.org/"
             f"{re.sub(r'^https?://doi.org/', '', w.get('doi') or '')})" for w in new]
    Path(ROOT / "new-publications.md").write_text(
        "New publications found in OpenAlex:\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    if summary:
        Path(summary).write_text("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
