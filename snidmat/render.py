"""17 sortir: dagleg keyrsla sniðmátsins „Dúkur + innsigli“ (C).
Kakan í fullri hæð, litaleiðrétt; blúndudúkur yfir brúninni og lógóið sem innsigli á pappírsspjaldi.

1. Sækir allar birtar vörur úr opnu vöruviðmóti WooCommerce.
2. Teiknar 1080x1080 mynd fyrir hverja vöru sem er með mynd á hæðina.
   Ferningar og breiðar myndir (oftast hönnuð grafík með texta) eru látnar óbreyttar.
3. Skrifar viðbótarstraum (docs/feed.csv) fyrir Meta og yfirlitssíðu (docs/index.html).
Aðeins nýjar eða breyttar vörur eru teiknaðar aftur.
"""
import base64, csv, hashlib, html, io, json, os, re, sys, time, urllib.request
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
from grade import grade

HERE = Path(__file__).parent
ROOT = HERE.parent
DOCS = ROOT / 'docs'
IMG = DOCS / 'img'
CFG = json.loads((HERE / 'config.json').read_text())
W = H = 1080
PHOTO_W = 810           # kakan fær alla hæðina, spjaldið er 270 px
BAND = '#FBF6F3'; ROSE = '#DFBDB1'; INK = '#8E6B60'; LOGO_INK = '#D2A494'
UA = {'User-Agent': 'Velora-17sortir-snidmat/1.0 (+https://velora.is)'}


# ---------- gögn ----------
def fetch(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def products():
    local = os.environ.get('SNIDMAT_PRODUCTS')  # til prófunar án nets
    if local:
        return json.loads(Path(local).read_text())
    out, page = [], 1
    while True:
        batch = json.loads(fetch(f"{CFG['shop']}/wp-json/wc/store/v1/products?per_page=100&page={page}"))
        if not batch:
            return out
        out += batch
        page += 1


def load_image(src):
    if src.startswith('file://'):
        return Image.open(src[7:]).convert('RGB')
    return Image.open(io.BytesIO(fetch(src))).convert('RGB')


def tilefni(p):
    import datetime
    today = datetime.date.today().isoformat()
    for o in CFG.get('tilefni_timabundid', []):
        if p['id'] in o['ids'] and today <= o['til']:
            return o['tilefni']
    name = html.unescape(p['name']).lower()
    for key, label in CFG['tilefni_ur_nafni']:
        if key in name:
            return label
    cats = [html.unescape(c['name']) for c in p.get('categories', [])]
    md = today[5:]
    def in_season(label):
        s = CFG.get('arstidir', {}).get(label)
        if not s:
            return True
        a, b = s
        return a <= md <= b if a <= b else (md >= a or md <= b)
    for cat, label in CFG['tilefni_ur_flokki']:
        if cat in cats and in_season(label):
            return label
    return ''


def is_persona(p):
    name = html.unescape(p['name']).lower()
    # orðið þarf að byrja á orðaskilum; stutt orð (3 stafir eða færri) þurfa líka að enda á orðaskilum
    return any(re.search(r'(?<!\w)' + re.escape(k) + (r'(?!\w)' if len(k) <= 3 else ''), name) for k in CFG['personur'])


def retailer_ids(p):
    """Í vörulista Meta er hver stærð sér vara með auðkenni afbrigðisins."""
    vs = [v['id'] for v in p.get('variations', [])]
    return vs or [p['id']]


# ---------- teikning ----------
def photo_column(img, shift=0):
    """Kakan í fullri hæð. Breiðari myndir: veggurinn skorinn til hliðanna.
    Mjórri myndir: hliðarnar framlengdar úr ystu dálkum myndarinnar."""
    nat = round(img.width * H / img.height)
    r = img.resize((nat, H), Image.LANCZOS)
    if nat >= PHOTO_W:
        left = max(0, min(nat - PHOTO_W, (nat - PHOTO_W) // 2 + shift))   # hlidrun í config færir skurðinn
        return r.crop((left, 0, left + PHOTO_W, H))
    from PIL import ImageFilter
    col = Image.new('RGB', (PHOTO_W, H))
    side = (PHOTO_W - nat) // 2 + 50
    for x0, pos in ((0, 0), (nat - 6, PHOTO_W - side)):
        strip = r.crop((x0, 0, x0 + 6, H)).resize((1, H), Image.BOX)
        col.paste(strip.filter(ImageFilter.GaussianBlur(55)).resize((side, H)), (pos, 0))
    mask = Image.new('L', (nat, H), 255)
    px = mask.load()
    for x in range(50):
        a = round(255 * (x / 50) ** 1.6)
        for y in range(H):
            px[x, y] = a; px[nat - 1 - x, y] = a
    col.paste(r, ((PHOTO_W - nat) // 2, 0), mask)
    return col


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


FONTS = (
    "@font-face{font-family:Playfair;font-style:italic;font-weight:400;"
    f"src:url(data:font/woff2;base64,{b64(HERE / 'assets/playfair-display-latin-400-italic.woff2')})}}"
    "@font-face{font-family:Poppins;font-weight:400;"
    f"src:url(data:font/woff2;base64,{b64(HERE / 'assets/poppins-latin-400-normal.woff2')})}}"
    "@font-face{font-family:Poppins;font-weight:500;"
    f"src:url(data:font/woff2;base64,{b64(HERE / 'assets/poppins-latin-500-normal.woff2')})}}"
)
PAPER_URL = 'data:image/jpeg;base64,' + b64(HERE / 'assets/paper_panel.jpg')
PAPER = '#FBF6F3'


def season_on(rng, today=None):
    import datetime
    md = (today or datetime.date.today().isoformat())[5:]
    a, b = rng
    return a <= md <= b if a <= b else (md >= a or md <= b)


def doily_motif():
    for name, rng in CFG.get('dukamynstur', {}).items():
        if season_on(rng):
            return name
    return 'blom'


def doily_svg(motif, P=108, Wd=130):
    """Blúndubrún teiknuð sem vektor: hálfhringir eins og hringir lógósins."""
    import math
    R = P / 2; CX = R + 2; Hd = 1080
    parts, holes = [], []
    sc = R / 54
    for k in range(-1, Hd // int(P) + 2):
        cy = P / 2 + k * P
        parts.append(f'<circle cx="{CX}" cy="{cy}" r="{R}"/>')
        # mynstrið situr allt vinstra megin við skilin, svo götin sýna alltaf myndina undir
        fx, fy = CX - 21 * sc, cy
        if motif == 'flugeldur':
            # áramót: tíu mjóir geislar, neisti á enda annars hvers
            for i in range(10):
                a = i * 36 - 90
                ln = (7.2 if i % 2 == 0 else 5.4) * sc
                off = 4.2 * sc + ln
                x, y = fx + off * math.cos(math.radians(a)), fy + off * math.sin(math.radians(a))
                holes.append(f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="{1.15 * sc:.2f}" ry="{ln:.2f}" transform="rotate({a + 90:.1f} {x:.2f} {y:.2f})"/>')
                if i % 2 == 0:
                    d = off + ln + 3.4 * sc
                    holes.append(f'<circle cx="{fx + d * math.cos(math.radians(a)):.2f}" cy="{fy + d * math.sin(math.radians(a)):.2f}" r="{1.3 * sc:.2f}"/>')
            holes.append(f'<circle cx="{fx:.2f}" cy="{fy}" r="{2.6 * sc:.2f}"/>')
            n = 0
        elif motif == 'stjarna':
            n, off, rx, ry = 6, 10 * sc, 3.6 * sc, 7.4 * sc
        else:
            n, off, rx, ry = 5, 8.5 * sc, 4.8 * sc, 6.2 * sc
        for i in range(n):
            a = i * 360 / n - 90
            x, y = fx + off * math.cos(math.radians(a)), fy + off * math.sin(math.radians(a))
            holes.append(f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" transform="rotate({a + 90:.1f} {x:.2f} {y:.2f})"/>')
        if motif != 'flugeldur':
            holes.append(f'<circle cx="{fx:.2f}" cy="{fy}" r="{3 * sc:.2f}"/>')
        nd = CFG.get('perlur', 17)   # sautján perlur í hverjum boga: ein fyrir hverja sort
        for i in range(nd):
            a = math.radians(100 + i * 160 / (nd - 1))
            holes.append(f'<circle cx="{CX + (R - 11) * math.cos(a):.2f}" cy="{cy + (R - 11) * math.sin(a):.2f}" r="2.1"/>')
        holes.append(f'<circle cx="{CX + 10}" cy="{cy + P / 2}" r="3.2"/>')
    if CFG.get('gull') != 'saumur':
        for y in range(4, Hd, 10):
            holes.append(f'<circle cx="{CX + 40}" cy="{y}" r="1.6"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wd}" height="{Hd}" viewBox="0 0 {Wd} {Hd}"><defs><mask id="m">'
           f'<g fill="#fff"><rect x="{CX}" y="0" width="{Wd - CX}" height="{Hd}"/>{"".join(parts)}</g>'
           f'<g fill="#000">{"".join(holes)}</g></mask></defs><rect width="{Wd}" height="{Hd}" fill="#fff" mask="url(#m)"/></svg>')
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode(), CX


GULL = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#E6D29A"/>'
        '<stop offset=".38" stop-color="#B48E43"/><stop offset=".55" stop-color="#EFE0B2"/>'
        '<stop offset=".8" stop-color="#A9853B"/><stop offset="1" stop-color="#D6BA78"/></linearGradient>')


def gull_svg(kind, P, Wd):
    """Gylling eins og gullbrún á sparistelli: fylgir bogunum eða saumnum, aldrei lógóinu."""
    R = P / 2; CX = R + 2; Hd = 1080; out = []
    if kind in ('brun', 'baedi'):
        r = R - 4.5
        for k in range(-1, Hd // int(P) + 2):
            cy = P / 2 + k * P
            out.append(f'<path d="M{CX:.2f} {cy - r:.2f} A{r:.2f} {r:.2f} 0 0 0 {CX:.2f} {cy + r:.2f}" fill="none" stroke="url(#g)" stroke-width="1.6"/>')
    if kind in ('saumur', 'baedi'):
        for y in range(4, Hd, 10):
            out.append(f'<circle cx="{CX + 40}" cy="{y}" r="1.5" fill="#B8954A"/>')
    if not out:
        return ''
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wd}" height="{Hd}" viewBox="0 0 {Wd} {Hd}"><defs>{GULL}</defs>{"".join(out)}</svg>')
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode()


def aramot_artal(today=None):
    """Ártalið á áramótaspjöldum: komandi ár, aðeins innan gluggans í config (sjálfgefið 1. des. til 6. jan.)."""
    import datetime
    a = CFG.get('aramot', {})
    if not a.get('virkt'):
        return ''
    d = datetime.date.fromisoformat(today) if today else datetime.date.today()
    if not season_on([a.get('artal_fra', '12-01'), a.get('artal_til', '01-06')], d.isoformat()):
        return ''
    return str(d.year + 1 if d.month == 12 else d.year)


def neisti(cx, cy, r, op=1):
    """Fjögurra arma gullneisti, eins og stjörnuljós."""
    k = r * .22
    d = (f'M{cx} {cy - r} Q{cx + k} {cy - k} {cx + r} {cy} Q{cx + k} {cy + k} {cx} {cy + r} '
         f'Q{cx - k} {cy + k} {cx - r} {cy} Q{cx - k} {cy - k} {cx} {cy - r}Z')
    return f'<path d="{d}" fill="url(#g)" opacity="{op}"/>'


LOGO_RAW = (HERE / 'assets/logo.svg').read_text()


def logo_svg(size, color):
    return LOGO_RAW.replace('width="805" height="805"', f'width="{size}" height="{size}"').replace('#DFBDB1', color)


def card_html(photo_jpg_b64, tag, motif):
    pan = W - PHOTO_W
    pre, big = CFG.get('ordalag', {}).get(tag, ['fyrir', tag.lower()]) if tag else CFG['ordalag']['']
    avail = pan - 90
    size = min(52, round(avail / (max(len(big), 1) * 0.53)))
    pre_html = f'<span class="pre">{html.escape(pre)}</span>' if pre else ''
    artal = aramot_artal() if tag == 'Áramót' else ''
    if artal:
        motif = 'flugeldur'
    P = CFG.get('duka_bil', 120)
    L = PHOTO_W - round(P / 2 + 2)
    DW = W - L   # pappír blúndunnar nær alla leið út að hægri brún, svo engin skil sjást á spjaldinu
    dv, _ = doily_svg(motif, P, DW)
    gv = gull_svg(CFG.get('gull', ''), P, DW)
    gull_div = f'<div class="gl" style="position:absolute;left:{L}px;top:0;width:{DW}px;height:{H}px;background:url({gv}) 0 0/{DW}px {H}px no-repeat"></div>' if gv else ''
    SD = CFG.get('innsigli_staerd', 200); LS = SD - 24; LC = CFG.get('logo_litur', '#A06D5E')
    SEAL_TOP = CFG.get('innsigli_top', 96); TAG_TOP = SEAL_TOP + SD + 56
    ar_html = spark = ''
    if artal:
        cx0 = PHOTO_W + 40 + (pan - 40) / 2
        sp = [(cx0 - 78, TAG_TOP + 4, 9, .9), (cx0 + 84, TAG_TOP + 30, 6, .8), (cx0 + 66, TAG_TOP - 18, 4, .6),
              (cx0 - 64, TAG_TOP + 108, 5, .7), (cx0 + 30, TAG_TOP + 150, 7, .85), (cx0 - 22, TAG_TOP + 176, 3.5, .55)]
        spark = (f'<svg style="position:absolute;left:0;top:0" width="{W}" height="{H}"><defs>{GULL}</defs>'
                 + ''.join(neisti(*q) for q in sp) + '</svg>')
        ar_html = f'<span class="ar">{artal}</span>'
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{FONTS}
*{{margin:0;box-sizing:border-box}}
body{{width:{W}px;height:{H}px;overflow:hidden;background:{PAPER};position:relative}}
.ph{{position:absolute;left:0;top:0;width:{PHOTO_W}px;height:{H}px;background:url(data:image/jpeg;base64,{photo_jpg_b64}) center/cover}}
.pan{{position:absolute;left:{PHOTO_W}px;top:0;width:{pan}px;height:{H}px;background:url({PAPER_URL}) center/cover}}
.dw{{position:absolute;left:{L}px;top:0;width:{DW}px;height:{H}px;filter:drop-shadow(-1.5px 1.5px 2px rgba(90,55,45,.24))}}
.dm{{width:{DW}px;height:{H}px;background:url({PAPER_URL}) center/{DW}px {H}px no-repeat;-webkit-mask:url({dv}) 0 0/{DW}px {H}px no-repeat;mask:url({dv}) 0 0/{DW}px {H}px no-repeat}}
.tag{{position:absolute;left:{PHOTO_W + 40}px;top:{TAG_TOP}px;width:{pan - 40}px;text-align:center;color:{INK}}}
.pre{{display:block;font:400 26px/1 Poppins,sans-serif;letter-spacing:.03em;margin-bottom:10px}}
.big{{display:block;font-family:Playfair,serif;font-style:italic;line-height:1.05;font-size:{size}px}}
.seal{{position:absolute;left:{PHOTO_W + 40 + (pan - 40) / 2 - SD / 2}px;top:{SEAL_TOP}px;width:{SD}px;height:{SD}px;border-radius:50%;background:#FDFAF7;box-shadow:0 2px 6px rgba(90,55,45,.16),0 0 0 1px rgba(160,112,95,.22);display:grid;place-items:center}}
.rule{{display:block;width:64px;height:2px;margin:20px auto 0;border-radius:1px;background:linear-gradient(90deg,rgba(214,186,120,0),#C9A85F 18%,#EFE0B2 50%,#B48E43 82%,rgba(180,142,67,0))}}
.ar{{display:block;margin-top:18px;font:italic 400 58px/1 Playfair,serif;letter-spacing:.04em;background:linear-gradient(135deg,#E6D29A,#B48E43 38%,#EFE0B2 55%,#A9853B 80%,#D6BA78);-webkit-background-clip:text;background-clip:text;color:transparent}}
.url{{position:absolute;left:{PHOTO_W + 40}px;width:{pan - 40}px;bottom:92px;text-align:center;font:500 27px/1 Poppins,sans-serif;letter-spacing:.02em;color:{INK}}}
</style></head><body><div class="ph"></div><div class="pan"></div><div class="dw"><div class="dm"></div></div>{gull_div}
<div class="tag">{pre_html}<span class="big">{html.escape(big)}</span><span class="rule"></span>{ar_html}</div>{spark}<div class="seal">{logo_svg(LS, LC)}</div></body></html>"""


# ---------- yfirlit ----------
def overview(rows, skipped, stats):
    def card(r):
        badge = '<span class="b">persóna</span>' if r['persona'] else ''
        return (f'<figure><a href="img/{r["file"]}"><img loading="lazy" src="img/{r["file"]}?v={r["hash"][:8]}" alt=""></a>'
                f'<figcaption><b>{html.escape(r["name"])}</b>{badge}<small>{html.escape(r["tag"] or "ekkert tilefni")} · id {r["pid"]}</small></figcaption></figure>')
    def skip(s):
        img = f'<a href="{html.escape(s["src"])}">mynd</a>' if s.get('src') else ''
        return f'<tr><td>{html.escape(s["name"])}</td><td>{s["pid"]}</td><td>{html.escape(s["why"])}</td><td>{img}</td></tr>'
    return f"""<!DOCTYPE html><html lang="is"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>17 sortir: sniðmát, yfirlit</title><style>
body{{margin:0;font:15px/1.5 system-ui,sans-serif;background:#FBF6F3;color:#4a3a35}}
.w{{max-width:1200px;margin:0 auto;padding:32px 16px}}h1{{font:500 32px/1.1 Georgia,serif;margin:0 0 8px}}
.s{{color:#8E6B60;margin:0 0 24px}}.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}}
figure{{margin:0;background:#fff;border:1px solid #ecdcd5;border-radius:8px;overflow:hidden}}
figure img{{width:100%;display:block;aspect-ratio:1}}figcaption{{padding:8px 10px;font-size:13px}}
figcaption b{{display:block;font-weight:600}}small{{color:#8E6B60}}.b{{background:#f6d9cf;border-radius:4px;padding:0 6px;font-size:11px;margin-left:6px}}
table{{border-collapse:collapse;width:100%;background:#fff;margin-top:12px}}td,th{{border-bottom:1px solid #ecdcd5;padding:6px 8px;text-align:left;font-size:13px}}
h2{{font:500 22px Georgia,serif;margin:36px 0 4px}}
</style></head><body><div class="w"><h1>Sniðmát B: allar vörur</h1>
<p class="s">{stats}</p><div class="g">{''.join(card(r) for r in rows)}</div>
<h2>Látnar óbreyttar ({len(skipped)})</h2><p class="s">Þessar fá ekki sniðmát. Myndin í Meta helst eins og hún er.</p>
<table><tr><th>Vara</th><th>id</th><th>Ástæða</th><th></th></tr>{''.join(skip(s) for s in skipped)}</table>
<p class="s" style="margin-top:24px">Straumur fyrir Meta: <a href="feed.csv">feed.csv</a></p></div></body></html>"""


# ---------- keyrsla ----------
def main():
    IMG.mkdir(parents=True, exist_ok=True)
    man_path = DOCS / 'manifest.json'
    manifest = json.loads(man_path.read_text()) if man_path.exists() else {}
    items = products()
    print(f'{len(items)} vörur sóttar')

    from playwright.sync_api import sync_playwright
    motif = doily_motif()
    print('mynstur í blúndu:', motif)
    rows, skipped, feed, new_manifest = [], [], [], {}
    rendered = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(**({'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}),
                                    args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': W, 'height': H})
        for it in items:
            name = html.unescape(it['name']); pid = it['id']
            imgs = it.get('images') or []
            src = imgs[0]['src'] if imgs else ''
            persona = is_persona(it)
            label = 'persona' if persona else 'eigin'
            ids = retailer_ids(it)
            if not src or 'woocommerce-placeholder' in src:
                skipped.append({'name': name, 'pid': pid, 'why': 'engin vörumynd', 'src': src})
                continue
            tag = tilefni(it)
            allowed = pid in CFG.get('leyfa_ferning', [])
            ar = aramot_artal() if tag == 'Áramót' else ''
            hl = CFG.get('hlidrun', {}).get(str(pid), 0)
            h = hashlib.sha1((f"{src}|{tag}|{CFG['template_version']}|{motif}" + ('|L' if allowed else '') + (f'|s{hl}' if hl else '') + (f'|ar{ar}' if ar else '')).encode()).hexdigest()
            old = manifest.get(str(pid))
            out = IMG / f'{pid}.jpg'
            if old and old['hash'] == h and out.exists() and old.get('status') == 'ok':
                status = 'ok'
            elif old and old['hash'] == h and old.get('status') == 'skip':
                status = 'skip'
            else:
                try:
                    img = load_image(src)
                except Exception as e:
                    skipped.append({'name': name, 'pid': pid, 'why': f'gat ekki sótt mynd ({e.__class__.__name__})', 'src': src})
                    continue
                if img.height / img.width < CFG['min_portrait_ratio'] and not allowed:
                    status = 'skip'
                else:
                    buf = io.BytesIO(); photo_column(grade(img), CFG.get('hlidrun', {}).get(str(pid), 0)).save(buf, 'JPEG', quality=92)
                    page.set_content(card_html(base64.b64encode(buf.getvalue()).decode(), tag, motif))
                    page.wait_for_timeout(150)
                    png = page.screenshot(type='png')
                    Image.open(io.BytesIO(png)).convert('RGB').save(out, 'JPEG', quality=88, optimize=True)
                    status = 'ok'; rendered += 1
            new_manifest[str(pid)] = {'hash': h, 'status': status, 'name': name}
            if status == 'skip':
                skipped.append({'name': name, 'pid': pid, 'why': 'ferningur eða breið mynd (oft hönnuð grafík með texta)', 'src': src})
                link = src
            else:
                link = f"{CFG['pages_base']}/img/{pid}.jpg?v={h[:8]}"
                rows.append({'name': name, 'pid': pid, 'tag': tag, 'persona': persona, 'file': f'{pid}.jpg', 'hash': h})
            for rid in ids:
                feed.append({'id': rid, 'image_link': link, CFG['label_field']: label, '_pid': pid})
        browser.close()

    # hreinsa myndir af vörum sem eru horfnar eða fá ekki lengur sniðmát
    keep = {f"{r['pid']}.jpg" for r in rows}
    for f in IMG.glob('*.jpg'):
        if f.name not in keep:
            f.unlink()

    fixed = CFG.get('fast_gildi', {})
    for f in feed:
        f.update(fixed)
    cols = ['id', 'image_link', CFG['label_field']] + list(fixed)
    def write(name, rows_):
        with open(DOCS / name, 'w', newline='', encoding='utf-8') as fh:
            wr = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
            wr.writeheader(); wr.writerows(rows_)
    write('feed.csv', feed)
    prufa = set(CFG.get('prufa', []))
    write('feed-prufa.csv', [f for f in feed if f['_pid'] in prufa])
    man_path.write_text(json.dumps(new_manifest, ensure_ascii=False, indent=1))
    personas = sum(1 for r in rows if r['persona'])
    stats = (f"{len(items)} vörur í búðinni. {len(rows)} með sniðmáti, þar af {personas} merktar „persóna“. "
             f"{len(skipped)} látnar óbreyttar. {len(feed)} línur í straumnum (ein á hverja stærð). "
             f"Teiknað í þessari keyrslu: {rendered}. Útgáfa sniðmáts: {CFG['template_version']}.")
    (DOCS / 'index.html').write_text(overview(rows, skipped, stats), encoding='utf-8')
    (DOCS / '.nojekyll').write_text('')
    # GitHub slekkur á tímasettum keyrslum í opnum repo-um eftir 60 daga án virkni.
    # Þessi skrá breytist í hverri keyrslu svo alltaf verður til commit.
    import datetime
    (DOCS / 'sidasta-keyrsla.txt').write_text(datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC') + '\n' + stats + '\n', encoding='utf-8')
    print(stats)


if __name__ == '__main__':
    main()
