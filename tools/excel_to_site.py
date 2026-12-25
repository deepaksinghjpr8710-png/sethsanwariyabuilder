"""Reads SS-Builders-Data.xlsx and writes the website data.

Writes: content/properties/properties.json, content/contact.json,
        images/properties/*.jpg, images/pages/*.jpg and the words inside the *.html pages,
        one page for each live property (property-P001.html), 404.html, sitemap.xml and robots.txt.
In the pages, data-text="T004" is filled from the sheet "Page text", data-photo="F01"
from "Page photos", and the parts between <!--sheet:...--> and <!--/sheet--> are lists.
Nothing is written if the Excel file has a mistake. The message says which row to fix.
Run it through update-site.sh. Needs only Python and Pillow.
"""
import hashlib, html, io, json, posixpath, re, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
EXCEL = ROOT / 'SS-Builders-Data.xlsx'
PHOTOS = ROOT / 'photos'                 # optional: photos/P001/any-name.jpg
OUT = ROOT / 'images' / 'properties'
PAGE_OUT = ROOT / 'images' / 'pages'
STATUSES = {'live', 'sold', 'hidden'}
SITE = 'https://deepaksinghjpr8710-png.github.io/sethsanwariyabuilder/'  # the live address; a CNAME file (own domain) replaces it
MAX_SIDE = 1600                          # pixels, large enough for any screen


class Problem(Exception):
    pass


# ---------- Reading the .xlsx file (a zip of XML files) ----------
def tag(e):
    return e.tag.rsplit('}', 1)[-1]

def find(e, name):
    return [x for x in e.iter() if tag(x) == name]

def attr(e, name):  # attribute by name, whatever its namespace
    return next((v for k, v in e.attrib.items() if k.rsplit('}', 1)[-1] == name), None)

class Book:
    def __init__(self, data):
        self.zip = zipfile.ZipFile(io.BytesIO(data))
        self.names = set(self.zip.namelist())
        self.strings = []
        if 'xl/sharedStrings.xml' in self.names:
            for si in self.xml('xl/sharedStrings.xml'):
                self.strings.append(self.text(si))
        rels = self.rels('xl/workbook.xml')
        self.sheets = {s.get('name').strip().lower(): rels[attr(s, 'id')] for s in find(self.xml('xl/workbook.xml'), 'sheet')}

    def xml(self, path):
        return ET.fromstring(self.zip.read(path))

    def rels(self, path):
        folder, name = posixpath.split(path)
        rel = f'{folder}/_rels/{name}.rels'
        if rel not in self.names:
            return {}
        return {r.get('Id'): r.get('Target').lstrip('/') if r.get('Target').startswith('/') else posixpath.normpath(posixpath.join(folder, r.get('Target')))
                for r in self.xml(rel) if r.get('TargetMode') != 'External'}

    @staticmethod
    def text(e):  # joins text, leaves out phonetic hints
        if tag(e) == 'rPh':
            return ''
        return (e.text or '' if tag(e) == 't' else '') + ''.join(Book.text(c) for c in e)

    def sheet(self, name):
        """{row: {column: text}} and {row: [(column, picture bytes)]}, both counted from 0"""
        path = self.sheets.get(name.lower())
        if not path:
            raise Problem(f'The Excel file has no sheet called "{name}".')
        root, rows, pics, heights = self.xml(path), {}, {}, {}
        default = next((float(f.get('defaultRowHeight', 15)) for f in find(root, 'sheetFormatPr')), 15.0)
        in_cell = None
        for row in find(root, 'row'):
            r = int(row.get('r')) - 1
            heights[r] = float(row.get('ht', default))
            for c in row:
                if tag(c) != 'c':
                    continue
                col = 0
                for ch in re.match('[A-Z]+', c.get('r')).group():
                    col = col * 26 + ord(ch) - 64
                col -= 1
                if c.get('vm'):  # a picture placed inside the cell
                    in_cell = self.cell_pictures() if in_cell is None else in_cell
                    media = in_cell.get(int(c.get('vm')))
                    if media:
                        pics.setdefault(r, []).append((col, 0, self.zip.read(media)))
                        continue
                v, kind = next((x.text or '' for x in c if tag(x) == 'v'), ''), c.get('t')
                if kind == 's':
                    v = self.strings[int(v)] if v else ''
                elif kind == 'inlineStr':
                    v = self.text(c)
                elif kind == 'e':
                    v = ''
                elif kind in (None, 'n') and v:
                    n = float(v)
                    v = str(int(n)) if n == int(n) else repr(round(n, 6))
                if v.strip():
                    rows.setdefault(r, {})[col] = v.strip()
        rels = self.rels(path)
        for d in [x for x in root if tag(x) == 'drawing']:  # pictures lying over the cells
            drawing = rels[attr(d, 'id')]
            media = self.rels(drawing)
            for a in self.xml(drawing):
                start = next((x for x in a if tag(x) == 'from'), None)
                blip = next(iter(find(a, 'blip')), None)
                if start is None or blip is None or attr(blip, 'embed') not in media:
                    continue
                pos = {tag(x): int(x.text) for x in start}
                r = pos['row']
                if pos['rowOff'] / 12700 > heights.get(r, default) * .6:  # starts at the very bottom of a row: belongs to the next
                    r += 1
                pics.setdefault(r, []).append((pos['col'], pos['colOff'], self.zip.read(media[attr(blip, 'embed')])))
        return rows, {r: [p[2] for p in sorted(l, key=lambda p: p[:2])] for r, l in pics.items()}

    def cell_pictures(self):
        """{vm number: media path} for Excel's "Place in Cell" pictures"""
        need = ['xl/metadata.xml', 'xl/richData/rdrichvalue.xml', 'xl/richData/rdrichvaluestructure.xml', 'xl/richData/richValueRel.xml']
        if not all(n in self.names for n in need):
            return {}
        meta, values, shapes, rel = (self.xml(n) for n in need)
        media = self.rels(need[3])
        links = [media.get(attr(x, 'id')) for x in find(rel, 'rel')]
        keys = [[k.get('n') for k in find(s, 'k')] for s in find(shapes, 's')]
        values = [(int(rv.get('s')), [v.text for v in find(rv, 'v')]) for rv in find(values, 'rv')]
        types = [t.get('name') for t in find(meta, 'metadataType')]
        future = [[int(x.get('i')) for x in find(bk, 'rvb')] for f in find(meta, 'futureMetadata') if f.get('name') == 'XLRICHVALUE' for bk in f if tag(bk) == 'bk']
        out = {}
        for vm, bk in enumerate((b for m in find(meta, 'valueMetadata') for b in m if tag(b) == 'bk'), 1):
            for rc in find(bk, 'rc'):
                if types[int(rc.get('t')) - 1] != 'XLRICHVALUE':
                    continue
                shape, vals = values[future[int(rc.get('v'))][0]]
                if '_rvRel:LocalImageIdentifier' in keys[shape]:
                    out[vm] = links[int(vals[keys[shape].index('_rvRel:LocalImageIdentifier')])]
        return out


# ---------- Checking and preparing the values ----------
def key(t):
    return re.sub('[^a-z0-9]', '', t.lower())

def number(t):
    try:
        n = float(t.replace(',', ''))
    except ValueError:
        return None
    return int(n) if n == int(n) else n

def price(t):
    """"95 lakh", "₹1.25 Cr" or 9500000 -> "₹95 Lakh", "₹1.25 Crore" """
    n = number(re.sub(r'(₹|rs\.?|inr)\s*', '', t, flags=re.I))
    if n is None:
        m = re.fullmatch(r'\s*(?:₹|rs\.?|inr)?\s*([\d,]*\.?\d+)\s*(lakhs?|lacs?|l|crores?|cr)\.?\s*', t, flags=re.I)
        if not m:
            return None
        n = float(m[1].replace(',', '')) * (1e7 if m[2].lower().startswith('c') else 1e5)
    if n < 1e5:
        return None
    return '₹' + (f'{n / 1e7:.2f}'.rstrip('0').rstrip('.') + ' Crore' if n >= 1e7 else f'{n / 1e5:.2f}'.rstrip('0').rstrip('.') + ' Lakh')

def photo(data, where):
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        im = im.convert('RGBA')
    except Exception:
        raise Problem(f'{where}: a photo could not be read. Use JPG or PNG.')
    flat = Image.new('RGB', im.size, 'white')
    flat.paste(im, mask=im.getchannel('A'))
    flat.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    flat.save(out, 'JPEG', quality=82, optimize=True)  # location and camera details are not copied
    return out.getvalue(), max(flat.size)


# ---------- Words, lists and photos inside the pages ----------
def table(book, name, columns):
    """Rows of a sheet as dictionaries, plus the row number and pictures"""
    rows, pics = book.sheet(name)
    head = {key(v): c for c, v in rows.get(0, {}).items()}
    missing = [c for c in columns if key(c) not in head]
    if missing:
        raise Problem(f'{name} sheet: do not rename the headings in row 1. Missing: ' + ', '.join(missing))
    for r in sorted((set(rows) | set(pics)) - {0}):
        d = {c: rows.get(r, {}).get(head[key(c)], '') for c in columns}
        if any(d.values()) or r in pics:
            yield f'{name} sheet, row {r + 1}', d, pics.get(r, [])

def rich(t):
    """Excel text to HTML: **bold** and [words](contact) or [words](contact.html)"""
    def link(m):
        ok = re.match(r'(https?://|tel:|mailto:|#|[\w-]+(\.html)?([?#]|$))', m[2])
        return f'<a href="{m[2].replace(chr(34), "")}">{m[1]}</a>' if ok else m[1]
    t = html.escape(t, quote=False)
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, t)
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t).replace('\n', '<br>')

def read_pages():
    """The pages people edit. The pages made for each property are left out, they are written again every time."""
    pages = {p: p.read_text(encoding='utf-8') for p in sorted(ROOT.glob('*.html'))}
    return {p: t for p, t in pages.items() if 'data-text="' in t and MADE not in t}

def build_pages(book, props, contact, errors, notes):
    """Returns {page path: new HTML}, {photo name: bytes}"""
    pages = read_pages()
    everything, files = '\n'.join(pages.values()), {}

    def save(data, name, where, smallest):
        try:
            jpg, side = photo(data, where)
        except Problem as e:
            errors.append(str(e))
            return ''
        if side < smallest:
            notes.append(f'{where}: the photo is small ({side} pixels) and may look blurry.')
        name = f'{name}-1-{hashlib.sha1(jpg).hexdigest()[:8]}.jpg'
        files[name] = jpg
        return f'images/pages/{name}'

    texts = {}
    for where, d, _ in table(book, 'Page text', ['ID', 'Place', 'Text']):
        if not d['ID']:
            errors.append(f'{where}: ID is empty.')
        elif d['ID'] in texts:
            errors.append(f'{where}: ID {d["ID"]} is used twice.')
        elif not d['Text'] and d['Place'] in ('Main heading', 'Google title'):
            errors.append(f'{where}: this text cannot be empty.')
        texts[d['ID']] = d['Text']

    photos = {}
    for where, d, pics in table(book, 'Page photos', ['ID', 'Description']):
        default = re.search(rf'data-photo="{re.escape(d["ID"])}" data-default="([^"]*)"', everything)
        if not default:
            errors.append(f'{where}: ID "{d["ID"]}" is not known.')
            continue
        src = default[1]
        if pics and pics[0] != (ROOT / src).read_bytes():
            src = save(pics[0], d['ID'], where, 800)
        photos[d['ID']] = (src, d['Description'])

    lists, known = {}, set(re.findall(r'<!--sheet:(?:list|steps) (.*?)-->', everything)) | {'Budget choices'}
    for where, d, _ in table(book, 'Lists', ['List', 'Title', 'Text']):
        if d['List'] not in known:
            errors.append(f'{where}: List must be one of: ' + ', '.join(sorted(known)))
        elif not d['Title']:
            errors.append(f'{where}: Title is empty.')
        else:
            lists.setdefault(d['List'], []).append((d['Title'], d['Text'], where))
    errors.extend(f'Lists sheet: "{n}" has no rows.' for n in sorted(known - set(lists)))

    limits = []
    for title, _, where in lists.get('Budget choices', []):
        p = price(title)
        if p:
            n = float(p[1:].split()[0])
            limits.append((n * 100 if 'Crore' in p else n, p))
        else:
            errors.append(f'{where}: write the budget like 90 Lakh or 1.1 Crore.')
    limits.sort()

    team = []
    for i, (where, d, pics) in enumerate(table(book, 'Team', ['Name', 'Role', 'About']), 1):
        if not d['Name']:
            errors.append(f'{where}: Name is empty.')
        team.append((d, save(pics[0], f'team-{i}', where, 200) if pics else ''))

    groups, home = {}, []
    for where, d, _ in table(book, 'Questions', ['Group', 'Question', 'Answer', 'On Home page']):
        if not d['Question'] or not d['Answer']:
            errors.append(f'{where}: Question or Answer is empty.')
        item = (f'          <details>\n            <summary>{rich(d["Question"])}</summary>\n'
                f'            <p>{rich(d["Answer"])}</p>\n          </details>')
        groups.setdefault(d['Group'] or 'Other', []).append(item)
        if d['On Home page'].lower() in ('yes', 'y'):
            home.append(item)

    types = list(dict.fromkeys(p['type'] for p in props))
    names = {'plot': 'Residential plots', 'commercial plot': 'Commercial plots'}
    menu = [(f'properties.html?type={quote(t)}', html.escape(names.get(t.lower(), t if t.endswith('s') else t + 's'))) for t in types]

    def block(m):
        kind, name = m[2], m[3]
        if kind == 'list':
            body = '\n' + '\n'.join(f'        <div><dt>{rich(a)}</dt><dd>{rich(b)}</dd></div>' for a, b, _ in lists.get(name, [])) + '\n        '
        elif kind == 'steps':
            body = '\n' + '\n'.join(f'            <li><b>{rich(a)}</b>{rich(b)}</li>' for a, b, _ in lists.get(name, [])) + '\n          '
        elif kind == 'team':
            body = '\n' + '\n'.join('        <div>\n' + (f'          <img src="{i}" alt="" loading="lazy">\n' if i else '') +
                                    f'          <h3>{rich(d["Name"])}</h3>\n          <b>{rich(d["Role"])}</b>\n          <p>{rich(d["About"])}</p>\n        </div>' for d, i in team)
        elif kind == 'questions':
            body = '\n\n    '.join(f'<section class="wrap section">\n      <div class="split">\n        <h2>{rich(g)}</h2>\n        <div>\n' + '\n'.join(q) +
                                  '\n        </div>\n      </div>\n    </section>' for g, q in groups.items())
        elif kind == 'home-questions':
            body = '\n'.join(home)
        elif kind == 'types':
            body = '\n'.join(f'            <a href="{u}">{t}</a>' if name == 'menu' else f'          <li><a href="{u}">{t}</a></li>' for u, t in menu)
        elif kind == 'budget':
            o = [(f'0-{limits[0][0]:g}', f'Up to {limits[0][1]}')] if limits else []
            o += [(f'{a[0]:g}-{b[0]:g}', f'{a[1]} to {b[1]}') for a, b in zip(limits, limits[1:])]
            o += [(f'{limits[-1][0]:g}-', f'Above {limits[-1][1]}')] if limits else []
            body = ''.join(f'\n            <option value="{v}">{t}</option>' for v, t in o)
        else:
            return m[0]
        return m[1] + body + m[4]

    def words(m):
        if m[3] not in texts:
            return m[0]
        t, start = texts[m[3]], m[1].replace(' data-off', '')
        if not t:  # empty in Excel = not shown
            return start[:-1] + ' data-off>' + m[5]
        return start + (html.escape(t, quote=False) if m[2] == 'title' else rich(t)) + m[5]

    def picture(m):
        src, alt = photos.get(m[1], (None, None))
        if src is None:
            return m[0]
        t = re.sub(r' src="[^"]*"', lambda _: f' src="{src}"', m[0])
        return re.sub(r' alt="[^"]*"', lambda _: f' alt="{html.escape(alt)}"', t)

    phone = '+' + re.sub(r'\D', '', contact['phone'])
    out = {}
    for p, t in pages.items():
        t = re.sub(r'(<!--sheet:([\w-]+)(?: (.*?))?-->).*?(<!--/sheet-->)', block, t, flags=re.S)
        t = re.sub(r'(<(\w+)\b[^>]*\bdata-text="(T\d+)"[^>]*>)(.*?)(</\2>)', words, t, flags=re.S)
        t = re.sub(r'(<meta name="description" data-text="(T\d+)" content=")[^"]*(">)', lambda m: m[1] + html.escape(texts[m[2]]) + m[3] if m[2] in texts else m[0], t)
        t = re.sub(r'<img [^>]*\bdata-photo="(F\d+)"[^>]*>', picture, t)
        t = re.sub(r'(<(\w+)\b[^>]*\bdata-info="(\w+)"[^>]*>)(.*?)(</\2>)', lambda m: m[1] + html.escape(contact[m[3]], quote=False) + m[5], t, flags=re.S)
        t = re.sub(r'(<a class="ig" href=")[^"]*', lambda m: m[1] + contact.get('instagram', 'https://www.instagram.com/'), t)
        t = re.sub(r'href="tel:[^"]*"', f'href="tel:{phone}"', t)
        out[p] = re.sub(r'href="mailto:[^"]*"', lambda _: f'href="mailto:{html.escape(contact["email"])}"', t)
    return out, files

# ---------- Property pages and the parts for Google and link previews ----------
MADE = '<!--made from Excel-->'

def indian(n):  # 125000 -> 1,25,000
    whole, _, rest = f'{n:.3f}'.rstrip('0').rstrip('.').partition('.')
    head, tail = whole[:-3], whole[-3:]
    head = re.sub(r'(?<=\d)(?=(\d\d)+$)', ',', head)
    return (head + ',' if head else '') + tail + ('.' + rest if rest else '')

def rupees(p):  # "₹95 Lakh" -> 9500000
    return round(float(re.sub(r'[^\d.]', '', p['price'])) * (1e7 if 'Crore' in p['price'] else 1e5))

def page_of(p):  # the file; visitors see the address without .html
    return f'property-{p["id"]}.html'

def short(t):
    """Links without .html: about.html -> about, index.html -> ./"""
    return re.sub(r'(\bhref=")([\w-]+)\.html(?=[?#"])', lambda m: m[1] + ('./' if m[2] == 'index' else m[2]), t)

def picture_of(p, i):  # the same sample photos as in js/ss-site.js
    return p['image'] or f'images/img_{i % 8 + 1}.jpg'

def sizes(p):
    return ', '.join(f'{indian(n)} {u}' for n, u in ((p['size_gaj'], 'gaj'), (p['size_sqft'], 'sq ft')) if n)

def card(p, i):  # the same card as in js/ss-site.js
    line = ', '.join(x for x in (p['location'].split(',')[0].strip(), sizes(p)) if x)
    e = html.escape
    return (f'<a class="listing" href="{page_of(p)}"><img src="{picture_of(p, i)}" alt="" loading="lazy" width="800" height="600">'
            f'<strong>{e(p["price"])}</strong><h3>{e(p["title"])}</h3><p>{e(line)}</p></a>')

def details(p, i):
    e = html.escape
    facts = [('Type', p['type']), ('Plot size', p['size_gaj'] and f'{indian(p["size_gaj"])} gaj'), ('Area', p['size_sqft'] and f'{indian(p["size_sqft"])} sq ft'),
             ('Price per gaj', p['size_gaj'] and f'₹{indian(round(rupees(p) / p["size_gaj"]))}')]
    thumbs = ''.join(f'<button type="button" aria-label="Photo {n}" aria-pressed="{"true" if n == 1 else "false"}"><img src="{s}" alt=""></button>' for n, s in enumerate(p['images'], 1))
    ask = e(f'Hello Seth Sanwariya Builders, I am interested in {p["title"]} ({p["price"]}).')
    return (f'<div class="detail"><figure><img src="{picture_of(p, i)}" alt="{e(p["title"]) if p["image"] else ""}" width="800" height="600">'
            + ('' if p['image'] else '<figcaption>Sample photo. Ask us for photos of this property.</figcaption>')
            + (f'<div class="thumbs">{thumbs}</div>' if len(p['images']) > 1 else '') + '</figure>'
            f'<div><h1>{e(p["title"])}</h1><p class="price">{e(p["price"])}</p><dl class="facts">'
            + ''.join(f'<div><dt>{a}</dt><dd>{e(str(b))}</dd></div>' for a, b in facts if b)
            + f'</dl><p>{e(p["description"])}</p><div class="btns"><a class="btn" href="contact.html" data-wa="{ask}">Ask on WhatsApp</a>'
              '<a class="btn outline" href="#visit">Book a visit</a></div></div></div>')

def opening(hours):
    """"Monday - Saturday: 10:00 AM - 7:00 PM" in the form Google reads. Anything else is left out."""
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    m = re.fullmatch(r'\s*(\w+)\s*(?:-|–|to)\s*(\w+)\s*:?\s*(\d{1,2})(?::(\d\d))?\s*([AP]M)\s*(?:-|–|to)\s*(\d{1,2})(?::(\d\d))?\s*([AP]M)\s*', hours, flags=re.I)
    if not m or m[1].title() not in days or m[2].title() not in days:
        return None
    a, b = days.index(m[1].title()), days.index(m[2].title())
    clock = lambda h, mi, ap: f'{int(h) % 12 + (12 if ap.upper() == "PM" else 0):02}:{mi or "00"}'
    return {'@type': 'OpeningHoursSpecification', 'dayOfWeek': days[a:b + 1] if a <= b else days[a:] + days[:b + 1],
            'opens': clock(*m.group(3, 4, 5)), 'closes': clock(*m.group(6, 7, 8))}

def finish_pages(pages, props, contact):
    """Adds the property pages, the property list, and the head part for Google, WhatsApp and Facebook."""
    cname = ROOT / 'CNAME'
    site = f'https://{cname.read_text().strip()}/' if cname.exists() and cname.read_text().strip() else SITE
    by_name, out, addresses = {p.name: t for p, t in pages.items()}, {}, []
    said = lambda page, n: html.unescape(re.sub('<[^>]*>', '', (re.search(rf'data-text="{n}"[^>]*>(.*?)</', by_name.get(page, ''), re.S) or ['', ''])[1])).strip()

    def head(t, name, image='images/share.jpg', data=(), hide=False):
        title = html.unescape(re.search(r'<title[^>]*>(.*?)</title>', t, re.S)[1])
        text = html.unescape(re.search(r'<meta name="description"[^>]*content="([^"]*)"', t)[1])
        address = site + ('' if name == 'index.html' else name[:-5])
        e = html.escape
        lines = ['<meta name="robots" content="noindex">'] if hide else [f'<link rel="canonical" href="{address}">']
        lines += [f'<meta property="og:{k}" content="{e(v)}">' for k, v in [('type', 'website'), ('site_name', 'Seth Sanwariya Builders'), ('locale', 'en_IN'),
                  ('title', title), ('description', text), ('url', address), ('image', site + image)]]
        lines.append('<meta name="twitter:card" content="summary_large_image">')
        lines += ['<script type="application/ld+json">' + json.dumps({'@context': 'https://schema.org', **d}, ensure_ascii=False).replace('</', '<\\/') + '</script>' for d in data]
        if not hide:
            addresses.append(address)
        return short(re.sub(r'<!--seo-->.*?<!--/seo-->', lambda _: '<!--seo-->\n  ' + '\n  '.join(lines) + '\n  <!--/seo-->', t, flags=re.S))

    post = re.search(r'\b\d{6}\b', contact['address'])
    company = {'@type': 'RealEstateAgent', '@id': site + '#company', 'name': 'Seth Sanwariya Builders', 'alternateName': 'SS Builders', 'url': site,
               'logo': site + 'images/logo-full.png', 'image': site + 'images/share.jpg', 'description': said('index.html', 'T152'),
               'telephone': contact['phone'], 'email': contact['email'], 'areaServed': {'@type': 'City', 'name': 'Jaipur'},
               'address': {'@type': 'PostalAddress', 'streetAddress': re.sub(r',?\s*Jaipur\b.*$', '', contact['address']), 'addressLocality': 'Jaipur',
                           'addressRegion': 'Rajasthan', 'postalCode': post[0] if post else '', 'addressCountry': 'IN'},
               'openingHoursSpecification': opening(contact['hours']), 'founder': {'@type': 'Person', 'name': said('about.html', 'T128')} if said('about.html', 'T128') else None,
               'sameAs': [contact['instagram']] if contact.get('instagram') else None}
    company = {k: v for k, v in company.items() if v}
    website = {'@type': 'WebSite', 'name': 'Seth Sanwariya Builders', 'alternateName': 'SS Builders', 'url': site}

    for path, t in pages.items():
        cards = '\n'.join('        ' + card(p, i) for i, p in reversed(list(enumerate(props))))  # newest first
        t = re.sub(r'(<!--sheet:listings-->).*?(<!--/sheet-->)', lambda m: f'{m[1]}\n{cards}\n      {m[2]}', t, flags=re.S)
        t = re.sub(r'(<!--sheet:count-->).*?(<!--/sheet-->)', lambda m: m[1] + f'{len(props)} propert' + ('y' if len(props) == 1 else 'ies') + m[2], t)
        out[path] = head(t, path.name, data=(company, website) if path.name == 'index.html' else (), hide=path.name == 'property-single.html')

    model = by_name['property-single.html']
    for i, p in enumerate(props):
        name, photo_ = page_of(p), picture_of(p, i)
        title = f'{p["title"]}: ' + (f'{indian(p["size_gaj"])} gaj, ' if p['size_gaj'] else '') + f'{p["price"]} | Seth Sanwariya Builders'
        text = f'{p["type"]} for sale in {p["location"]}. {p["price"]}' + (f', {sizes(p)}' if sizes(p) else '') + f'. {p["description"]}'
        if len(text) > 158:
            text = text[:157].rsplit(' ', 1)[0].rstrip(',.') + '…'
        t = re.sub(r'<title[^>]*>.*?</title>', lambda _: f'<title>{html.escape(title, quote=False)}</title>', model, flags=re.S)
        t = re.sub(r'<meta name="description"[^>]*>', lambda _: f'<meta name="description" content="{html.escape(text)}">', t)
        t = re.sub(r'<div id="property"[^>]*></div>', lambda _: f'{MADE}<div id="property" data-id="{html.escape(p["id"])}">{details(p, i)}</div>', t)
        listing = {'@type': 'RealEstateListing', 'name': p['title'], 'url': site + name[:-5], 'description': p['description'], 'image': [site + x for x in p['images'] or [photo_]],
                   'offers': {'@type': 'Offer', 'price': rupees(p), 'priceCurrency': 'INR', 'availability': 'https://schema.org/InStock', 'seller': {'@id': site + '#company'}}}
        trail = {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': n, 'name': a, 'item': b}
                 for n, (a, b) in enumerate([('Home', site), ('Properties', site + 'properties'), (p['title'], site + name[:-5])], 1)]}
        out[ROOT / name] = head(t, name, p['image'] or 'images/share.jpg', (listing, trail))

    # Shown by GitHub for a wrong link or a sold property; js/ss-site.js fills in what is for sale now
    lost = re.sub(r'<title[^>]*>.*?</title>', '<title>Page not found | Seth Sanwariya Builders</title>', model, flags=re.S)
    out[ROOT / '404.html'] = head(lost.replace('<div id="property"', MADE + '<div id="property"'), '404.html', hide=True)

    addresses.sort(key=lambda a: (a != site, a))
    return out, {'sitemap.xml': '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                 + ''.join(f'  <url><loc>{html.escape(a)}</loc></url>\n' for a in addresses) + '</urlset>\n',
                 'robots.txt': f'User-agent: *\nAllow: /\n\nSitemap: {site}sitemap.xml\n'}

def write_photos(folder, files):
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        if not (folder / name).exists():
            (folder / name).write_bytes(data)
    for old in folder.glob('*.jpg'):  # only files this script made: name-number-8 letters.jpg
        if old.name not in files and re.fullmatch(r'[A-Za-z0-9_-]+-\d+-[0-9a-f]{8}\.jpg', old.name):
            old.unlink()


def main():
    if not EXCEL.exists():
        raise Problem(f'Cannot find {EXCEL.name} in {ROOT}.')
    try:
        book = Book(EXCEL.read_bytes())
    except PermissionError:
        raise Problem('Excel is still saving the file. Wait a moment and try again.')
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise Problem(f'{EXCEL.name} is damaged, or is not saved as .xlsx.')

    rows, pics = book.sheet('Properties')
    head = {key(v): c for c, v in rows.get(0, {}).items()}
    missing = [n for n in ['ID', 'Status', 'Title', 'Type', 'Area', 'Price', 'Size gaj', 'Size sq ft', 'Description'] if key(n) not in head]
    if missing:
        raise Problem('Do not rename the headings in row 1. Missing: ' + ', '.join(missing))

    errors, notes, seen, props, files = [], [], {}, [], {}
    for r in sorted((set(rows) | set(pics)) - {0}):
        get = lambda n: rows.get(r, {}).get(head[key(n)], '')
        line, pid, status = f'Row {r + 1}', get('ID'), get('Status').lower()
        if not any(get(n) for n in ['ID', 'Title', 'Area', 'Price']):
            if r in pics:
                errors.append(f'{line}: there is a photo but no property in this row.')
            continue
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,20}', pid):
            errors.append(f'{line}: ID "{pid}" is not valid. Use something like P007.')
        elif pid.lower() == 'single':
            errors.append(f'{line}: ID "single" cannot be used. Use something like P007.')
        elif pid.lower() in seen:
            errors.append(f'{line}: ID {pid} is already used in row {seen[pid.lower()]}.')
        else:
            seen[pid.lower()] = r + 1
        if status not in STATUSES:
            errors.append(f'{line}: Status must be Live, Sold or Hidden.')
        if status != 'live':
            continue
        cost, gaj, sqft = price(get('Price')), number(get('Size gaj') or '0'), number(get('Size sq ft') or '0')
        for n in ['Title', 'Type', 'Area']:
            if not get(n):
                errors.append(f'{line}: {n} is empty.')
        if not cost:
            errors.append(f'{line}: Price "{get("Price")}" is not clear. Write it like 95 Lakh or 1.25 Crore.')
        if gaj is None or sqft is None or gaj < 0 or sqft < 0:
            errors.append(f'{line}: sizes must be numbers only, for example 200.')
            continue
        folder = PHOTOS / pid
        found = [p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file() and p.name.lower() not in ('thumbs.db', 'desktop.ini')] if pid and folder.is_dir() else []
        images = []
        for i, data in enumerate(pics.get(r, []) + found, 1):
            try:
                jpg, side = photo(data, f'{line}, photo {i}')
            except Problem as e:
                errors.append(str(e))
                continue
            name = f'{pid}-{i}-{hashlib.sha1(jpg).hexdigest()[:8]}.jpg'  # new photo = new name, so visitors never see an old copy
            files[name] = jpg
            if side < 800:
                notes.append(f'{pid} photo {i} is small ({side} pixels) and may look blurry. Use the original photo, with Place in Cell.')
            images.append(f'images/properties/{name}')
        if not images:
            notes.append(f'{pid} has no photo yet, so the website shows a sample photo.')
        area = get('Area')
        props.append({'id': pid, 'title': get('Title'), 'location': area if ',' in area else area + ', Jaipur', 'price': cost, 'type': get('Type'),
                      'size_gaj': gaj, 'size_sqft': sqft or round(gaj * 9), 'image': images[0] if images else '', 'images': images, 'description': get('Description')})
    if not props and not errors:
        errors.append('No property has the status Live, so the website would be empty.')

    info = {key(v.get(0, '')): v.get(1, '') for v in book.sheet('Contact')[0].values()}
    contact = {k: info.get(k, '') for k in ['phone', 'whatsapp', 'email', 'address', 'hours']}
    for k in ['phone', 'whatsapp']:
        n = re.sub(r'\D', '', contact[k])
        if len(n) == 10:
            contact[k] = f'+91 {n}'
        elif not (n.startswith('91') and len(n) == 12) and (contact[k] or k == 'phone'):
            errors.append(f'Contact sheet: {k} must be 10 digits, or 12 digits starting with 91.')
    if '@' not in contact['email']:
        errors.append('Contact sheet: email is not valid.')
    insta = info.get('instagram', '')  # @name, name or the full link
    if insta:
        m = re.fullmatch(r'(?:(?:https?://)?(?:www\.)?instagram\.com/)?@?([A-Za-z0-9._]{1,30})/?(?:\?\S*)?', insta)
        if m:
            contact['instagram'] = f'https://www.instagram.com/{m[1]}/'
        else:
            errors.append('Contact sheet: instagram must be a name like ssbuilders, or the link of your Instagram page.')
    else:
        notes.append('Contact sheet: instagram is empty, so the Instagram icon does not open your page yet.')
    pages, page_files = {}, {}
    if 'page text' in book.sheets:
        pages, page_files = build_pages(book, props, contact, errors, notes)
    else:
        notes.append('This Excel file has no "Page text" sheet, so the words on the pages were not changed.')
    if errors:
        raise Problem('\n'.join(errors))
    pages, extra = finish_pages(pages or read_pages(), props, contact)

    # Everything is correct, so write the files
    write_photos(OUT, files)
    if 'page text' in book.sheets:
        write_photos(PAGE_OUT, page_files)
    for path, data in [('content/properties/properties.json', {'properties': props}), ('content/contact.json', {k: v for k, v in contact.items() if v})]:
        (ROOT / path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    changed = 0
    for path, text in pages.items():
        if not path.exists() or text != path.read_text(encoding='utf-8'):
            path.write_text(text, encoding='utf-8', newline='\n')
            changed += 1
    for old in ROOT.glob('property-*.html'):  # sold or removed: only pages this script made
        if old not in pages and MADE in old.read_text(encoding='utf-8'):
            old.unlink()
    for name, text in extra.items():
        (ROOT / name).write_text(text, encoding='utf-8', newline='\n')
    print(f'Excel is correct: {len(props)} live properties, {len(files)} property photos, {changed} pages changed.')
    for n in notes:
        print('  Note:', n)


if __name__ == '__main__':
    try:
        main()
    except Problem as e:
        print('\nPLEASE FIX THIS IN EXCEL. The website was not changed.\n' + '\n'.join('  - ' + l for l in str(e).split('\n')), file=sys.stderr)
        sys.exit(1)
    except ImportError:
        print('Pillow is missing. Run once:  python -m pip install pillow', file=sys.stderr)
        sys.exit(1)
