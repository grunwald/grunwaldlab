"""One-off migration: copy Hugo posts and images into the Quarto site.

Converts content/post/*/index.md to news/<slug>/index.qmd with a slim
front matter, and saves web-sized copies of images (max 1600 px).
"""
import re
import shutil
from pathlib import Path

import yaml
from PIL import Image, ImageOps

REPO = Path(__file__).resolve().parents[2]
SITE = REPO / "site"


def resize(src, dst, max_px=1600):
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = ImageOps.exif_transpose(Image.open(src))
    im.thumbnail((max_px, max_px))
    if dst.suffix.lower() in (".jpg", ".jpeg"):
        im.convert("RGB").save(dst, quality=82)
    else:
        im.save(dst)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


for post in sorted((REPO / "content/post").iterdir()):
    md = post / "index.md"
    if not md.exists():
        continue
    text = md.read_text(encoding="utf-8")
    _, fm, body = text.split("---", 2)
    meta = yaml.safe_load(fm)
    new = {
        "title": meta.get("title", "").strip(),
        "date": str(meta.get("date", ""))[:10],
    }
    if meta.get("subtitle"):
        new["subtitle"] = meta["subtitle"]
    if meta.get("summary"):
        new["description"] = re.sub(r"\s+", " ", meta["summary"]).strip()
    out_dir = SITE / "news" / slug(post.name)
    out_dir.mkdir(parents=True, exist_ok=True)
    feats = sorted(p for p in post.iterdir() if p.stem.lower() == "featured")
    if feats:
        f = feats[0]
        dst = out_dir / ("featured.jpg" if f.suffix.lower() in (".jpg", ".jpeg") else "featured.png")
        resize(f, dst)
        new["image"] = dst.name
        cap = (meta.get("image") or {}).get("caption")
        if cap:
            body = body.rstrip() + f"\n\n![]({dst.name})\n\n*{cap}*\n"
        else:
            body = body.rstrip() + f"\n\n![]({dst.name})\n"
    (out_dir / "index.qmd").write_text(
        "---\n" + yaml.safe_dump(new, allow_unicode=True, sort_keys=False)
        + "---\n" + body.strip() + "\n", encoding="utf-8")

img = REPO / "static/img"
for src, name in [
    (img / "headers/bolinas2.cropped.jpg", "hero-sod.jpg"),
    (img / "ramorum emergence.png", "ramorum-emergence.png"),
    (img / "journal.pcbi.1005404.g005.PNG", "heat-tree.jpg"),
    (img / "Goss2014PNAS-figure2.jpg", "infestans-origin.jpg"),
    (img / "nf-core-logo.png", "nf-core-logo.png"),
    (img / "ars_logo.png", "ars-logo.png"),
    (img / "osu_logo.jpg", "osu-logo.jpg"),
    (REPO / "content/authors/admin/avatar.jpg", "grunwald.jpg"),
]:
    resize(src, SITE / "images" / name)

(SITE / "data").mkdir(exist_ok=True)
shutil.copy(REPO / "static/files/lab-biblio.bib", SITE / "data/lab-biblio.bib")
print("done")
