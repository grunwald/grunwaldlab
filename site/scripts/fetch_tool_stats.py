#!/usr/bin/env python3
"""Fetch usage statistics for the lab's software and write files/tool-stats.json.

Run by the GitHub Action that builds the site (on every site change and weekly).
Sources: CRAN download logs and package metadata, PyPI (pypistats), GitHub
stars and releases, and OpenAlex citation counts for each tool's paper(s).

Any value that cannot be fetched keeps its previous value, so a flaky API never
blanks the Software page. To add a tool, add an entry to TOOLS and a
<div class="stats" data-tool="KEY"></div> line to that tool's card in tools.qmd.

Optional: set the OPENALEX_MAILTO environment variable (e.g. as a repository
variable) to a contact address; OpenAlex then serves requests from its faster
"polite pool".
"""
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "files" / "tool-stats.json"

TOOLS = {
    "pathogensurveillance": {"github": "nf-core/pathogensurveillance", "release": True,
                             "dois": ["10.1101/2025.10.31.685798"]},
    "heat-tree": {"github": "grunwaldlab/heat-tree", "dois": ["10.1094/PHYTOFR-05-26-0055-SC"]},
    "msnwidget": {"github": "grunwaldlab/msnwidget"},
    "meta-map-widget": {"github": "grunwaldlab/meta-map-widget"},
    "poppr": {"github": "grunwaldlab/poppr", "cran": "poppr",
              "dois": ["10.7717/peerj.281", "10.3389/fgene.2015.00208"]},
    "vcfR": {"github": "knausb/vcfR", "cran": "vcfR", "dois": ["10.1111/1755-0998.12549"]},
    "metacoder": {"github": "grunwaldlab/metacoder", "cran": "metacoder",
                  "dois": ["10.1371/journal.pcbi.1005404"]},
    "heattree": {"github": "grunwaldlab/heattree", "cran": "heattree",
                 "dois": ["10.1094/PHYTOFR-05-26-0055-SC"]},
    "heattree_py": {"github": "grunwaldlab/heattree_py", "pypi": "heattree_py",
                    "dois": ["10.1094/PHYTOFR-05-26-0055-SC"]},
    "krisp": {"github": "grunwaldlab/krisp", "pypi": "KRISP",
              "dois": ["10.1371/journal.pcbi.1012139"]},
    "demulticoder": {"github": "grunwaldlab/demulticoder", "cran": "demulticoder",
                     "dois": ["10.1094/PHYTO-02-25-0043-FI"]},
    "taxa": {"github": "ropensci/taxa", "cran": "taxa", "dois": ["10.12688/f1000research.14013.1"]},
    "effectR": {"github": "grunwaldlab/effectR", "cran": "effectR",
                "dois": ["10.1094/MPMI-10-18-0279-TA"]},
    "popprxl": {"github": "grunwaldlab/popprxl", "cran": "popprxl"},
}


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "grunwaldlab-website-stats",
                                               **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        print(f"  ! {url}: {e}", file=sys.stderr)
        return None


def gh_headers():
    tok = os.environ.get("GITHUB_TOKEN")
    return {"Authorization": f"Bearer {tok}"} if tok else {}


def openalex_suffix():
    m = os.environ.get("OPENALEX_MAILTO")
    return "?" + urllib.parse.urlencode({"mailto": m}) if m else ""


def fetch(cfg):
    s = {}
    if "github" in cfg:
        d = get_json(f"https://api.github.com/repos/{cfg['github']}", gh_headers())
        if d and "stargazers_count" in d:
            s["stars"] = d["stargazers_count"]
        if cfg.get("release"):
            d = get_json(f"https://api.github.com/repos/{cfg['github']}/releases/latest", gh_headers())
            if d and d.get("tag_name"):
                s["version"] = d["tag_name"].lstrip("v")
    if "cran" in cfg:
        pkg = cfg["cran"]
        d = get_json(f"https://cranlogs.r-pkg.org/downloads/total/1990-01-01:last-day/{pkg}")
        if d and isinstance(d, list) and d[0].get("downloads"):
            s["downloads"] = d[0]["downloads"]
            s["downloads_note"] = "CRAN downloads, all time"
        d = get_json(f"https://crandb.r-pkg.org/{pkg}")
        if d and d.get("Version") and not d.get("archived"):
            s["version"] = d["Version"]
    if "pypi" in cfg:
        pkg = cfg["pypi"]
        d = get_json(f"https://pypi.org/pypi/{pkg}/json")
        if d and d.get("info", {}).get("version"):
            s["version"] = d["info"]["version"]
        d = get_json(f"https://pypistats.org/api/packages/{pkg.lower()}/overall?mirrors=false")
        if d and d.get("data"):
            s["downloads"] = sum(x["downloads"] for x in d["data"])
            s["downloads_note"] = "PyPI downloads, last 6 months"
    if cfg.get("dois"):
        total, ok = 0, False
        for doi in cfg["dois"]:
            d = get_json(f"https://api.openalex.org/works/https://doi.org/{doi}{openalex_suffix()}")
            if d and "cited_by_count" in d:
                total += d["cited_by_count"]
                ok = True
        if ok:
            s["citations"] = total
    return s


def main():
    old = json.loads(OUT.read_text()).get("tools", {}) if OUT.exists() else {}
    tools = {}
    for key, cfg in TOOLS.items():
        print(key)
        tools[key] = {**old.get(key, {}), **fetch(cfg)}
    if not any(tools.values()):
        print("No statistics could be fetched; keeping the existing file.")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = {"updated": dt.date.today().isoformat(), "tools": tools}
    OUT.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
