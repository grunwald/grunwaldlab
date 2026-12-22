"""Build publications.qmd content from the lab BibTeX file.

Run automatically before each render (see `pre-render` in _quarto.yml).
To add a paper: add its entry to data/lab-biblio.bib and re-render.
Duplicates (same title) are dropped; output is grouped by year, newest first,
formatted in APS (Phytopathology) style.
"""
import json
import re
import subprocess
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIB = ROOT / "data" / "lab-biblio.bib"
OUT = ROOT / "_publications-list.md"

# Genera to italicize in titles (with their species epithets and abbreviations
# such as "P. infestans"). Add a genus here if a new paper's title needs it.
GENERA = """Phytophthora Pythium Globisporangium Phytopythium Aphanomyces Plasmopara
Pseudoperonospora Peronospora Hyaloperonospora Bremia Saprolegnia Podosphaera
Erysiphe Golovinomyces Botrytis Fusarium Sclerotinia Verticillium Cryphonectria
Cryptostroma Sphaerulina Alternaria Colletotrichum Puccinia Penicillium Aspergillus
Agrobacterium Rhizobium Rhodococcus Xanthomonas Pseudomonas Ralstonia Erwinia
Pectobacterium Dickeya Clavibacter Rathayibacter Lonsdalea Streptomyces
Stenotrophomonas Pseudoxanthomonas Solanum Rhododendron Viburnum Pieris Kalmia
Camellia Arbutus Alnus Cornus Carica Humulus Rubus Cinnamomum Ipomoea Quercus
Notholithocarpus Lithocarpus Umbellularia Vaccinium Fragaria Juglans Acer Pinus
Pseudotsuga Taxus Fraxinus Nicotiana Arabidopsis""".split()

# Lowercase words that can follow a genus but are not species epithets.
NOT_EPITHETS = set("""and or in on of to the from with by for at as is are was were
species spp sp clade subclade complex group genome genomes genomic diversity pathogen
pathogens isolates isolate population populations challenge enable leaves leaf roots
root stems damping blight rot disease diseases infection infections resistance
communities community sequencing strains strain lineages lineage""".split())


def italicize_taxa(title, open_tag="*", close_tag="*"):
    """Italicize genus names, species epithets and abbreviated binomials."""
    genera = "|".join(GENERA)
    initials = "".join(sorted({g[0] for g in GENERA}))

    def full(m):
        out = open_tag + m.group(1)
        if m.group(3) and m.group(3) not in NOT_EPITHETS:
            out += m.group(2) + m.group(3)
            return out + close_tag
        return out + close_tag + (m.group(2) + m.group(3) if m.group(3) else "")

    title = re.sub(r"\b(" + genera + r")\b(?:(\s+)([a-z]+))?", full, title)

    def abbr(m):
        if m.group(3) in NOT_EPITHETS:
            return m.group(0)
        return open_tag + m.group(1) + m.group(2) + m.group(3) + close_tag

    title = re.sub(r"(?<![\w*>])([" + initials + r"]\.)(\s+)([a-z]{3,})\b", abbr, title)
    return title


# Names to bold (PI). Add lab members' family names here to highlight them too.
HIGHLIGHT = {"grünwald", "grunwald"}


def pandoc_cmd():
    """Standalone pandoc if installed, else the copy bundled with Quarto
    (GitHub Actions only has the bundled one)."""
    import shutil
    if shutil.which("pandoc"):
        return ["pandoc"]
    return ["quarto", "pandoc"]


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def initials(given):
    parts = re.split(r"[\s.]+", given or "")
    out = []
    for p in parts:
        if not p:
            continue
        if "-" in p:
            out.append("-".join(q[0] + "." for q in p.split("-") if q))
        else:
            out.append(p[0] + ".")
    return " ".join(out)


def fmt_author(a, first):
    fam = a.get("family") or a.get("literal") or ""
    ini = initials(a.get("given", ""))
    name = f"{fam}, {ini}"  # APS style: Family, I. I. for every author
    name = name.strip(", ")
    if norm(fam) in {norm(h) for h in HIGHLIGHT}:
        name = f"**{name}**"
    return name


def fmt_authors(auth):
    names = [fmt_author(a, i == 0) for i, a in enumerate(auth)
             if (a.get("family") or a.get("literal") or "").lower() != "others"]
    if any((a.get("family") or a.get("literal") or "").lower() == "others" for a in auth):
        names.append("et al.")
    if len(names) <= 1:
        out = "".join(names)
    elif names[-1] == "et al.":
        out = ", ".join(names[:-1]) + ", et al."
    else:
        out = ", ".join(names[:-1]) + f", and {names[-1]}"
    return out if out.endswith(".") or out.endswith(".**") else out + "."


def raw_titles(bibtext):
    """Titles exactly as typed in the .bib (pandoc would sentence-case them)."""
    titles = {}
    for m in re.finditer(r"@\w+\s*\{\s*([^,\s]+)\s*,", bibtext):
        key, i = m.group(1), m.end()
        end = bibtext.find("\n@", i)
        chunk = bibtext[i:end if end > 0 else None]
        t = re.search(r"\btitle\s*=\s*", chunk, re.I)
        if not t:
            continue
        j = t.end()
        if chunk[j] == "{":
            depth, k = 0, j
            while k < len(chunk):
                depth += chunk[k] == "{"
                depth -= chunk[k] == "}"
                if depth == 0:
                    break
                k += 1
            titles[key] = chunk[j + 1:k]
        elif chunk[j] == '"':
            titles[key] = chunk[j + 1:chunk.find('"', j + 1)]
    return titles


LATEX = {r'\"\i': "ï", r'\"i': "ï", r'\"u': "ü", r'\"o': "ö", r'\"a': "ä",
         r"\'e": "é", r"\'a": "á", r"\'i": "í", r"\'o": "ó", r"\~n": "ñ",
         r"\_": " ", r"\&": "&"}


def clean(s):
    s = re.sub(r"[{}]", "", s or "")
    for k, v in LATEX.items():
        s = s.replace(k, v)
    return s.replace("\n", " ").strip()


def doi_url(d):
    if not d:
        return ""
    d = d.strip()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return f"https://doi.org/{d}"


def main():
    data = json.loads(subprocess.run(
        pandoc_cmd() + [str(BIB), "-t", "csljson"], check=True,
        capture_output=True, text=True).stdout)

    raw = raw_titles(BIB.read_text(encoding="utf-8"))
    seen, by_year = set(), defaultdict(list)
    for e in data:
        key = norm(e.get("title"))
        if not key or key in seen:
            continue
        seen.add(key)
        try:
            year = e["issued"]["date-parts"][0][0]
        except (KeyError, IndexError):
            year = "In press"
        by_year[year].append(e)

    years = sorted((y for y in by_year if isinstance(y, int)), reverse=True)
    if "In press" in by_year:
        years = ["In press"] + years

    total = sum(len(v) for v in by_year.values())
    lines = [f'<p class="pub-count">{total} publications, {years[-1]}–{max(y for y in years if isinstance(y, int))}</p>\n']
    for y in years:
        lines.append(f"\n## {y}\n")
        entries = sorted(by_year[y], key=lambda e: norm(
            (e.get("author") or [{}])[0].get("family", "")))
        for e in entries:
            title = clean(raw.get(e["id"], e.get("title"))).rstrip(".")
            title = re.sub(r"\\textit|\\emph|\\it\b", "", title).strip()
            title = italicize_taxa(title)
            journal = clean(e.get("container-title"))
            vol = e.get("volume", "")
            page = re.sub(r"(?<=\d)\s*[-–]+\s*(?=\d)", "–", clean(e.get("page", "")))
            ref = f"{fmt_authors(e.get('author', []))} {y}. {title}. "
            if journal:
                ref += f"*{journal}*"
                if vol:
                    ref += f" {vol}"
                if page:
                    ref += f":{page}" if vol else f" {page}"
                ref += "."
            url = doi_url(e.get("DOI")) or e.get("URL", "")
            if url:
                ref += f' <a class="pub-link" href="{url}">DOI</a>'
            lines.append(f"::: pub\n{ref}\n:::\n")
    OUT.write_text("\n".join(lines), encoding="utf-8")

    # CSL-JSON copies (titles as typed) for pages that cite with [@key]
    for bib in sorted((ROOT / "data").glob("*.bib")):
        items = json.loads(subprocess.run(pandoc_cmd() + [str(bib), "-t", "csljson"],
                           check=True, capture_output=True, text=True).stdout)
        titles = raw_titles(bib.read_text(encoding="utf-8"))
        for it in items:
            if it["id"] in titles:
                it["title"] = italicize_taxa(clean(titles[it["id"]]), "<i>", "</i>")
            if it.get("DOI"):
                it["DOI"] = doi_url(it["DOI"]).replace("https://doi.org/", "")
        bib.with_suffix(".json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Wrote {total} unique publications ({len(data) - total} duplicates/blank removed)")


if __name__ == "__main__":
    main()
