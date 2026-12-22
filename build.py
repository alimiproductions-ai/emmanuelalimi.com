"""Construit le site pour GitHub Pages.

Les œuvres sont lues dans les dossiers oeuvres/<dossier>/ : le nom du fichier
donne l'ordre et le titre ("03 Baba Sali.jpg" -> 3e position, titre "Baba Sali" ;
"07.jpg" -> sans titre). Les séries affichées et leurs textes sont dans contenu.json.
Les images du site (logo, accueil, portrait...) sont dans site/.
Chaque image est convertie en WebP 800 px et 1600 px dans dist/img/.
"""
import io, json, os, re, shutil, sys, unicodedata
from PIL import Image, ImageOps

EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif")
OUT = "dist"


def slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "image"


def title_of(stem):
    return re.sub(r"^\s*\d+[a-z]?\s*[-_.)]*\s*", "", stem).strip()


def natural(name):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


def convert(path, base):
    """Écrit base-800.webp et base-1600.webp, renvoie (largeur, hauteur) d'origine."""
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    size = im.size
    im = im.convert("RGBA") if im.mode in ("P", "LA", "RGBA") else im.convert("RGB")
    os.makedirs(os.path.dirname(f"{OUT}/{base}"), exist_ok=True)
    for w in (800, 1600):
        c = im.copy()
        c.thumbnail((w, w * 2))
        c.save(f"{OUT}/{base}-{w}.webp", "WEBP", quality=84, method=6)
    return size


def folder(name):
    d = os.path.join("oeuvres", name)
    if not os.path.isdir(d):
        return []
    works, used = [], set()
    for f in sorted(os.listdir(d), key=natural):
        if not f.lower().endswith(EXT) or f.startswith("."):
            continue
        stem = os.path.splitext(f)[0]
        s = slug(stem)
        while s in used:
            s += "-b"
        used.add(s)
        base = f"img/{slug(name)}/{s}"
        try:
            w, h = convert(os.path.join(d, f), base)
        except Exception as e:
            print("FAIL", d, f, e, file=sys.stderr)
            continue
        works.append([base, title_of(stem), w, h, f])
    print(name, len(works), "images")
    return works


if os.path.exists(OUT):
    shutil.rmtree(OUT)
os.makedirs(OUT)

contenu = json.load(open("contenu.json", encoding="utf-8"))
galeries = {}
# seuls les dossiers utilisés sont convertis (les anciens dossiers de séries restent dans le dépôt sans ralentir le build)
used = {"catalogue", "live-painting", "atelier", "graphic-design"}
for s in contenu.get("series", []):
    used |= {s.get("dossier"), s.get("bannieres")}
for name in sorted(os.listdir("oeuvres")) if os.path.isdir("oeuvres") else []:
    if name in used and os.path.isdir(os.path.join("oeuvres", name)):
        galeries[name] = folder(name)

# Catalogue : oeuvres/catalogue/ contient "NNN Titre.jpg" (vue principale) et "NNNb Titre.jpg",
# "NNNc …" (autres vues du même tableau, affichées en carrousel). catalogue.json donne pour chaque
# numéro ses étiquettes (une lettre par série : R Respire, M MeOuman, S Spiritualité, P Pop-Art,
# O Portraits, D Digital). Une œuvre apparaît dans chaque série dont elle porte l'étiquette.
tags = json.load(open("catalogue.json", encoding="utf-8")) if os.path.exists("catalogue.json") else {}
catalogue = []
for w in galeries.get("catalogue", []):
    m = re.match(r"\s*(\d+)([a-z]?)", w[4])
    if not m:
        continue
    if m.group(2) and catalogue and catalogue[-1]["n"] == m.group(1):
        catalogue[-1]["extra"].append(w[:4])
    else:
        catalogue.append({"n": m.group(1), "w": w, "extra": []})

series = []
for s in contenu.get("series", []):
    if s.get("etiquette"):
        sel = [c for c in catalogue if s["etiquette"] in tags.get(c["n"], "")]
        works = [c["w"][:4] + ([c["extra"]] if c["extra"] else []) for c in sel]
        if not works:
            continue
        cover = next((c["w"][0] for c in sel if c["n"] == str(s.get("couverture", ""))), works[0][0])
        series.append({"dossier": s.get("slug") or s["dossier"], "nom": s["nom"], "code": s.get("code", ""),
            "label": s.get("label", ""), "intro": s.get("intro", ""), "couverture": cover,
            "bannieres": [w[:4] for w in galeries.get(s.get("bannieres") or "", [])] or None, "works": works})
        continue
    works = galeries.get(s["dossier"], [])
    if not works:
        continue
    cover = next((w[0] for w in works if w[4] == s.get("couverture")), works[0][0])
    series.append({
        "dossier": s.get("slug") or s["dossier"], "nom": s["nom"], "code": s.get("code", ""),
        "label": s.get("label", ""),
        "intro": s.get("intro", ""), "couverture": cover,
        "bannieres": [w[:4] for w in galeries.get(s.get("bannieres") or "", [])] or None,
        "works": [w[:4] for w in works],
    })

site = {}
if os.path.isdir("site"):
    for f in os.listdir("site"):
        if f.lower().endswith(EXT):
            stem = os.path.splitext(f)[0]
            base = f"img/site/{slug(stem)}"
            convert(os.path.join("site", f), base)
            site[stem] = base

# Boutique : boutique.json (textes, prix, liens de paiement) et photos dans boutique/.
# Un print sans photo n'est pas affiché.
boutique = None
if os.path.exists("boutique.json"):
    b = json.load(open("boutique.json", encoding="utf-8"))
    prints = []
    for p in b.get("prints", []):
        img = os.path.basename(str(p.get("image") or "").strip())
        path = os.path.join("boutique", img)
        if not img or not os.path.isfile(path):
            print("boutique : pas de photo pour", p.get("titre"), file=sys.stderr)
            continue
        base = f"img/boutique/{slug(os.path.splitext(img)[0])}"
        try:
            w, h = convert(path, base)
        except Exception as e:
            print("FAIL", path, e, file=sys.stderr)
            continue
        # Version JPEG pour les e-mails (les messageries ne lisent pas toutes le WebP).
        try:
            im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
            im.thumbnail((600, 1200))
            im.save(f"{OUT}/{base}-600.jpg", "JPEG", quality=82, optimize=True, progressive=True)
        except Exception as e:
            print("FAIL jpg", path, e, file=sys.stderr)
        prints.append({**p, "image": base, "w": w, "h": h})
    # Gros plans : boutique/<nom>-detail.(jpg|png|webp), montrés au survol et dans la visionneuse.
    details = {}
    for f in sorted(os.listdir("boutique")):
        stem, ext = os.path.splitext(f)
        if stem.endswith("-detail") and ext.lower() in EXT:
            dbase = f"img/boutique/{slug(stem)}"
            try:
                convert(os.path.join("boutique", f), dbase)
                details[f"img/boutique/{slug(stem[:-7])}"] = dbase
            except Exception as e:
                print("FAIL", f, e, file=sys.stderr)
    boutique = {**b, "prints": prints, "details": details}
    print("boutique", len(prints), "prints")

data = {"series": series, "galeries": {k: [w[:4] for w in v] for k, v in galeries.items()}, "site": site, "boutique": boutique}
# Boutique en ligne (Supabase + Grow) : boutique-config.json, vide tant que ce n'est pas configuré.
shop = json.load(open("boutique-config.json", encoding="utf-8")) if os.path.exists("boutique-config.json") else None
shop_js = json.dumps(shop) if shop else "null"

html = open("index.html", encoding="utf-8").read()
html = html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False)).replace("/*__SHOP__*/null", shop_js)
open(f"{OUT}/index.html", "w", encoding="utf-8").write(html)
open(f"{OUT}/404.html", "w", encoding="utf-8").write(html)
if os.path.exists("admin.html"):
    adm = open("admin.html", encoding="utf-8").read().replace("/*__SHOP__*/null", shop_js)
    open(f"{OUT}/admin.html", "w", encoding="utf-8").write(adm)
if os.path.isdir("videos"):  # vidéos de l'atelier (mp4 + vignette jpg)
    shutil.copytree("videos", f"{OUT}/videos")
for f in ("CNAME", "og-image.jpg"):  # og-image.jpg : aperçu du lien (WhatsApp, Facebook...)
    if os.path.exists(f):
        shutil.copy(f, f"{OUT}/{f}")
print(len(series), "séries,", sum(len(v) for v in galeries.values()), "images")


# Favicon : site/favicon.(png|jpg) si présent, sinon la signature (site/logo), centrée sur fond blanc.
fav = next((os.path.join("site", f) for f in sorted(os.listdir("site")) if os.path.splitext(f)[0] == "favicon"), None) if os.path.isdir("site") else None
fav = fav or next((os.path.join("site", f) for f in sorted(os.listdir("site")) if os.path.splitext(f)[0] == "logo"), None) if os.path.isdir("site") else fav
if fav:
    im = ImageOps.exif_transpose(Image.open(fav)).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    for size, name in ((32, "favicon-32.png"), (192, "favicon-192.png"), (180, "apple-touch-icon.png")):
        canvas = Image.new("RGBA", (size, size), (255, 255, 255, 255))
        pad = max(2, size // 10)
        c = im.copy()
        c.thumbnail((size - 2 * pad, size - 2 * pad), Image.LANCZOS)
        canvas.alpha_composite(c, ((size - c.width) // 2, (size - c.height) // 2))
        canvas.convert("RGB").save(f"{OUT}/{name}")
    Image.open(f"{OUT}/favicon-32.png").save(f"{OUT}/favicon.ico")
    # Logo des e-mails : la signature, noire sur fond transparent.
    m = im.copy()
    m.thumbnail((240, 120), Image.LANCZOS)
    m.save(f"{OUT}/img/mail-logo.png")
    print("favicon depuis", fav)
