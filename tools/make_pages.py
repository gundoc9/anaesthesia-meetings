"""A page of its own for every meeting of the Anaesthesia Meetings Almanac.

From the meetings JSON embedded in index.html this writes, for each meeting:
  m/<id>/index.html   a small page with the meeting's facts, readable without scripts, with the tags that WhatsApp,
                      LinkedIn and Google read (title, picture, schema.org event)
  m/<id>/card.jpg     its link picture, 1200 x 630: the drawing of the city, the meeting's name and its dates
  m/<id>/post.jpg     its picture for a post, 1080 x 1350: the same with the week marked, the venue and where it comes from
and, for the whole list, all/index.html (every meeting ahead as plain links) and sitemap.xml.

Usage, from the repository root:  python3 tools/make_pages.py            (pages, and any picture that has changed)
                                  python3 tools/make_pages.py --no-cards (pages only)
Pictures need Playwright with Chrome; a picture is drawn again only when something shown on it has changed. A meeting that leaves
the list keeps its last page, so links already shared go on working. Nothing here depends on the day it runs, so an unchanged
list gives unchanged files.
"""
import argparse, ast, datetime as dt, hashlib, html, json, math, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = 'https://ganeshsivasankara.com/anaesthesia-meetings/'
WD = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
CARD_VERSION, POST_VERSION = '2', '1'
E = lambda s: html.escape(str(s if s is not None else ''), quote=True)
D = lambda s: dt.date.fromisoformat(s)


def load():
    t = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    js = lambda i: json.loads(re.search(r'<script id="%s" type="application/json">(.*?)</script>' % i, t, re.S).group(1).replace('<\\/', '</'))
    data, air = js('meetings-data'), js('airports-data')
    pics = set(ast.literal_eval(re.search(r'const PICS = new Set\((\[.*?\])\);', t).group(1)))
    same = dict(re.findall(r"(\w+): '(\w+)'", re.search(r'const PIC_SAME = \{(.*?)\};', t).group(1)))
    spec = ast.literal_eval(re.search(r'const SPEC = (\{.*?\});', t).group(1))
    cc = {n: c for c, n in air['countries'].items()}; cc.update({'Türkiye': 'TR', 'Czech Republic': 'CZ', 'Ivory Coast': 'CI'})
    names = {a[0]: a[1] for a in air['airports']} if 'airports' in air else {}
    return data, pics, same, spec, cc, names


def place(m, same):
    """The city's name as the app writes it, and the key of its drawing (placeOf in index.html)."""
    if not m.get('city'): return m.get('country') or 'To be announced', '', ''
    paren = (re.search(r'\(([^)]*)\)', m['city']) or [None, ''])[1]
    base = re.sub(r'\s+', ' ', re.sub(r'\s+,', ',', re.sub(r'\s*\([^)]*\)\s*', ' ', m['city']))).strip()
    name, _, rest = base.partition(','); name = name.strip()
    key = re.sub(r'[^a-z0-9]', '', re.sub(r'[\u0300-\u036f]', '', unicodedata.normalize('NFD', name.lower())))
    return name, ', '.join(x for x in (paren, rest.strip()) if x), same.get(key, key)


BANDS = {'Middle East': ('#FBE4B2', '#F6C391', '#FFF3CA', '#E9B37E', '#D99A55'), 'Europe': ('#CBE2F0', '#F3F1E3', '#FFF7DA', '#A9BFD3', '#7C9BB8'), 'UK & Ireland': ('#D1E4EF', '#F4F0E1', '#FFF7DA', '#B1CAB5', '#79A485'),
         'North America': ('#C6E0EE', '#F2F0E2', '#FFF7DA', '#A8BFD0', '#6E97A4'), 'Asia-Pacific': ('#FBE1C9', '#F4BCA6', '#FFF1CF', '#C19AB2', '#91739B'), 'Latin America': ('#C4E5E1', '#F3EEDA', '#FFF6D5', '#94C1A4', '#5E9D78'), 'Africa': ('#FBE3B1', '#F3B77F', '#FFF2C6', '#DCA669', '#C08148')}
def hills(m, city):
    """Sky, sun and two ranges in the region's colours, for a meeting whose city has no drawing."""
    s1, s2, sun, far, near = BANDS.get(m.get('region'), BANDS['Europe']); k = int(hashlib.sha1((city + '|' + (m.get('country') or '')).encode()).hexdigest()[:8], 16); r = lambda i: (k >> (i * 4)) % 16 / 15
    def ridge(y, a, per, ph): return 'M-6 172' + ''.join(f'L{x} {y - a * (.5 + .5 * math.sin(x / per + ph)) - a * .3 * math.sin(x / (per * .41) + ph * 1.9):.1f}' for x in range(-6, 414, 6)) + 'L408 172Z'
    return (f'<svg viewBox="0 0 402 172" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{s1}"/><stop offset="1" stop-color="{s2}"/></linearGradient></defs><rect width="402" height="172" fill="url(#g)"/>'
            f'<circle cx="{262 + r(0) * 90:.0f}" cy="{44 + r(1) * 18:.0f}" r="{17 + r(2) * 6:.0f}" fill="{sun}"/><path d="{ridge(136, 34, 40 + r(3) * 18, r(4) * 6)}" fill="{far}"/><path d="{ridge(158, 20, 26 + r(5) * 12, r(6) * 6)}" fill="{near}"/><path d="{ridge(170, 14, 20 + r(7) * 9, r(0) * 6)}" fill="{far}" opacity=".6"/></svg>')


def long_date(s): d = D(s); return f'{WD[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year}'
def span(m, wd=False):
    a, b = D(m['start']), D(m['end']); w = lambda d: WD[d.weekday()] + ' ' if wd else ''
    if a == b: return f'{w(a)}{a.day} {MONTHS[a.month - 1]} {a.year}'
    if (a.year, a.month) == (b.year, b.month): return f'{w(a)}{a.day} to {w(b)}{b.day} {MONTHS[b.month - 1]} {b.year}'
    return f'{w(a)}{a.day} {MONTHS[a.month - 1]}{"" if a.year == b.year else f" {a.year}"} to {w(b)}{b.day} {MONTHS[b.month - 1]} {b.year}'
def flag(cc): return ''.join(chr(0x1F1E6 + ord(c) - 65) for c in cc) if cc and len(cc) == 2 else ''
def late(m): return bool(re.match('late-breaking', m.get('abstract_note') or '', re.I))
def where(m): return ', '.join(x for x in (m.get('city'), m.get('country')) if x) or 'Venue to be announced'


# ---------- what changed, in the app's words ----------
ORDER = ['city', 'dates', 'venue', 'abstract_deadline', 'early_registration_deadline', 'last_day_to_register', 'dates_status']
def changes(m, asof):
    """The latest change to each detail, for 31 days before the list was last checked, leaving out a deadline that has since passed.
    Fixed text, so it goes by the last check and not by today."""
    last = {}
    for c in m.get('changes') or []:
        if c.get('what') in ORDER and (c['what'] not in last or c['on'] >= last[c['what']]['on']): last[c['what']] = c
    gone = lambda c: c['what'] in ('abstract_deadline', 'early_registration_deadline', 'last_day_to_register') and c.get('to') and c['to'] < asof
    return [last[k] for k in ORDER if k in last and (D(asof) - D(last[k]['on'])).days <= 31 and not gone(last[k])]
def change_words(m, c):
    day = lambda s: f'{WD[D(s).weekday()]} {D(s).day} {MONTHS[D(s).month - 1][:3]}'
    rng = lambda v: span(dict(zip(('start', 'end'), v.split('/')))).rsplit(' ', 1)[0]
    w, a, b = c['what'], c.get('from'), c.get('to'); was = lambda x: f'was {x}' if x else 'newly announced'
    if w == 'city': return (f'Now in {b}' if a else f'In {b}'), was(a)
    if w == 'venue': return f'At {b}', was(a)
    if w == 'dates': return f'Now {rng(b)}', was(a and rng(a))
    if w == 'dates_status': return ('Dates confirmed', 'were provisional') if b == 'confirmed' else ('Dates now provisional', 'were confirmed')
    if w == 'last_day_to_register': return f'Register by {day(b)}', was(a and day(a))
    ab = w == 'abstract_deadline'
    if not b: return ('Abstract date withdrawn' if ab else 'Early rate date withdrawn'), was(day(a))
    lt = ab and late(m) and b == m.get('abstract_deadline')
    return (f"{'Late-breaking abstracts' if ab and late(m) else 'Abstracts'} close" if ab else 'Early rate ends') + ' ' + day(b), (f'main call closed {day(a)}' if lt and a else was(a and day(a)))


# ---------- the pages ----------
CSS = """@font-face{font-family:Jost;font-weight:100 900;font-display:swap;src:url(%(up)stools/fonts/jost-latin-wght-normal.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:Jost;font-weight:100 900;font-display:swap;src:url(%(up)stools/fonts/jost-latin-ext-wght-normal.woff2) format('woff2');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
:root{--cream:#FBF3E3;--ink:#1D3350;--ink-2:#33485E;--rule:#E6D9BD;--coral:#C4381F;--slate-soft:#DCE3E8;color-scheme:light}
*{box-sizing:border-box}body{margin:0;background:var(--cream);color:var(--ink);font:17px/1.45 Jost,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;font-variant-numeric:lining-nums tabular-nums;-webkit-font-smoothing:antialiased;overflow-wrap:break-word}
a{color:var(--coral)}h1,h2,h3,p,dl,dd,ul{margin:0}
.w{max-width:1120px;margin:0 auto;padding:0 max(18px,env(safe-area-inset-right,0px)) 0 max(18px,env(safe-area-inset-left,0px))}
.top{display:flex;justify-content:space-between;align-items:center;gap:14px;min-height:56px}
.brand{font-weight:800;font-size:clamp(17px,4.9vw,20.5px);color:var(--ink);text-decoration:none;white-space:nowrap}.brand i{font-style:normal;color:var(--coral)}
.all{font-weight:600;font-size:15.5px;white-space:nowrap;min-height:44px;display:inline-flex;align-items:center}@media (max-width:479px){.top .all{display:none}}"""
MEET_CSS = """
.pic{position:relative;margin:0 calc(-1*max(18px,env(safe-area-inset-right,0px))) 0 calc(-1*max(18px,env(safe-area-inset-left,0px)));aspect-ratio:402/172;overflow:hidden;background:linear-gradient(#CBE2F0,#F3F1E3)}
.pic img,.pic svg{display:block;width:100%;height:100%;object-fit:cover}
.pic span{position:absolute;left:max(18px,env(safe-area-inset-left,0px));top:12px;font-size:31px;line-height:1;font-weight:800;letter-spacing:.05em;text-transform:uppercase;white-space:nowrap}.pic .mid{font-size:26px;top:14px}.pic .long{font-size:21px;top:16px;letter-spacing:.04em}
.kick{font-size:15px;font-weight:500;color:var(--ink-2);margin:16px 0 6px}.nb{white-space:nowrap}
h1{font-size:clamp(29px,8vw,40px);line-height:1.08;font-weight:800;color:var(--coral);text-wrap:balance}
.full{font-size:18px;line-height:1.35;margin-top:8px}.org{color:var(--ink-2);font-size:15.5px;margin-top:4px}
.when{font-size:clamp(24px,6.6vw,30px);font-weight:700;line-height:1.15;margin-top:18px}
.days{display:flex;flex-wrap:wrap;gap:5px;margin-top:12px}.days span{width:45px;padding:5px 0 6px;border-radius:9px;background:var(--coral);color:#FFF7E6;text-align:center;font-size:14px;line-height:1.15;font-weight:600}.days b{display:block;font-size:19px;font-weight:700}
.chg{margin-top:16px;padding:11px 14px 12px;border-radius:12px;background:var(--slate-soft);font-size:16px;color:var(--ink-2)}.chg h2{font-size:15px;font-weight:700;color:var(--ink);margin-bottom:3px}.chg b{color:var(--ink)}
.btns{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}.btn{display:inline-flex;align-items:center;font-family:inherit;background:none;cursor:pointer;min-height:46px;padding:9px 18px;border-radius:999px;border:1.5px solid #CDBE9C;color:var(--ink);text-decoration:none;font-weight:600;font-size:16px}.btn.go{background:var(--ink);border-color:var(--ink);color:var(--cream)}
.lead{margin-top:12px;color:var(--ink-2);font-size:15.5px}
.sec{border-top:1.5px solid var(--rule);margin-top:26px;padding-top:20px}.sec h2{font-size:23px;line-height:1.15;font-weight:800;margin-bottom:12px}
dt{font-weight:600;font-size:15.5px;color:var(--ink-2)}dd{font-size:17.5px}dd+dt{margin-top:14px}@media (min-width:560px){dl{display:grid;grid-template-columns:minmax(92px,26%) minmax(0,1fr);gap:12px 14px}dd+dt{margin-top:0}dd{font-size:17px}}.note{display:block;color:var(--ink-2);font-size:15.5px;margin-top:3px}
details summary{display:inline-flex;align-items:center;min-height:40px;color:var(--coral);font-weight:600;font-size:15.5px;cursor:pointer;list-style:none;text-decoration:underline;text-underline-offset:2px}details summary::-webkit-details-marker{display:none}details[open] summary{color:var(--ink-2)}details .note{margin-top:0}
.pill{display:inline-block;margin:2px 0;padding:1px 10px;border-radius:999px;background:#F1E4C8;font-size:14px;font-weight:600;white-space:nowrap}.pill.soon{background:#F7DED3;color:#B5371F}.pill.shut{background:var(--slate-soft)}
.src{padding:0;list-style:none;font-size:15.5px}.src li+li{margin-top:7px}.src a{overflow-wrap:anywhere}.src span{display:block;color:var(--ink-2);font-size:14.5px}
.near{display:grid;gap:10px}.near a{display:block;padding:12px 15px;border-radius:12px;box-shadow:inset 0 0 0 1.5px var(--rule);text-decoration:none;color:var(--ink);font-weight:600}.near small{display:block;font-weight:500;font-size:14.5px;color:var(--ink-2)}
.foot{border-top:1.5px solid var(--rule);margin-top:30px;padding:18px 0 34px;color:var(--ink-2);font-size:15px}.foot p+p{margin-top:8px}
@media (min-width:820px){.two{display:grid;grid-template-columns:minmax(0,11fr) minmax(0,10fr);gap:0 44px;align-items:start}.pic{margin:0;border-radius:16px}.pic span{left:18px}.one{position:sticky;top:18px;padding-bottom:20px}.sec:first-child{border-top:0;margin-top:0;padding-top:0}.near{grid-template-columns:1fr 1fr}}"""
JS = """<script>
// How long is left, worked out on the reader's own day
(()=>{const now=new Date(),t=Date.UTC(now.getFullYear(),now.getMonth(),now.getDate());
for(const e of document.querySelectorAll('time[data-by]')){const n=Math.round((Date.parse(e.dateTime+'T00:00:00Z')-t)/864e5),p=document.createElement('span');
p.className='pill'+(n<0?' shut':n<=21?' soon':'');p.textContent=n<0?'closed':n===0?'today':n===1?'tomorrow':n<14?'in '+n+' days':n<60?'in '+Math.round(n/7)+' weeks':'in '+Math.round(n/30.4)+' months';e.after(' ',p)}})();
// Sharing: a phone hands the page, or its picture, to the share sheet; elsewhere the link is copied and the picture saved
(()=>{const box=document.querySelector('.btns'),a=document.getElementById('pic'),url=document.querySelector('link[rel=canonical]').href,phone=!!navigator.share&&matchMedia('(pointer:coarse)').matches,name=phone?'Share':'Copy link';
const b=document.createElement('button');b.type='button';b.className='btn';b.textContent=name;box.insertBefore(b,a);
const say=(e,t,back)=>{e.textContent=t;setTimeout(()=>{e.textContent=back},2200)},copy=()=>navigator.clipboard.writeText(url).then(()=>say(b,'Copied',name),()=>say(b,'Copy did not work',name));
b.addEventListener('click',()=>{phone?navigator.share({title:document.querySelector('h1').textContent,url}).catch(e=>{if(e.name!=='AbortError')copy()}):copy()});
let can=false;try{can=phone&&navigator.canShare({files:[new File([''],'a.jpg',{type:'image/jpeg'})]})}catch(e){}
if(!a||!can)return;a.textContent='Share picture';let f=null;
const get=()=>f=f||fetch(a.href).then(r=>{if(!r.ok)throw r;return r.blob()}).then(x=>new File([x],a.download,{type:'image/jpeg'})).catch(e=>{f=null;throw e});
a.addEventListener('pointerdown',()=>{get().catch(()=>{})});
a.addEventListener('click',e=>{e.preventDefault();get().then(x=>navigator.share({files:[x]}).catch(r=>{if(r.name==='NotAllowedError')say(a,'Ready, tap again','Share picture')}),()=>{location.href=a.href})})})();
</script>"""


def head(title, desc, url, img, extra='', kind='website'):
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="author" content="Dr Ganesh Sivasankara">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#FBF3E3">
<link rel="icon" type="image/png" href="{PUB}anaesthesia-meetings-icon-180-v3.png">
<link rel="apple-touch-icon" href="{PUB}anaesthesia-meetings-icon-180-v3.png">
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="Anaesthesia Meetings Almanac">
<meta property="og:title" content="{E(title.split(' | ')[0])}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{E(title.split(' | ')[0])}">
<meta name="twitter:description" content="{E(desc)}">
<meta name="twitter:image" content="{img}">
{extra}"""


def top(up): return f'<header class="w top"><a class="brand" href="{up}">Anaesthesia Meetings <i>Almanac</i></a><a class="all" href="{up}all/">All meetings</a></header>'
CRED = '<p>Compiled by Dr Ganesh Sivasankara · MD · FRCA · FCARCSI · Consultant Anaesthetist. Independent, with no sponsorship or industry links. <a href="https://ganeshsivasankara.com/contact.html">Report a correction</a>.</p>'


def meeting_page(m, prev, nxt, ctx, v, pv):
    data, pics, same, spec, cc, names = ctx
    city, sub, key = place(m, same); url = f"{PUB}m/{m['id']}/"; checked = m.get('checked') or data['checked']; code = cc.get(m.get('country'), '')
    img = f'{url}card.jpg?v={v}' if v else f'{PUB}anaesthesia-meetings-card-v3.png'
    title = f"{m['short']}, {span(m)}" + (f', {city}' if m.get('city') and city.lower() not in m['short'].lower() else '') + ' | Anaesthesia Meetings Almanac'
    desc = f"{m['name'] if m['name'] != m['short'] else m['organiser']}{'' if m['name'].endswith('.') else '.'} {('At ' + m['venue'] + ', ' + where(m)) if m.get('venue') else where(m)}. Deadlines, fees, venue, flights and hotels in the Anaesthesia Meetings Almanac."
    ld = {'@context': 'https://schema.org', '@type': 'EducationEvent', 'name': m['name'], 'alternateName': m['short'], 'startDate': m['start'], 'endDate': m['end'], 'eventStatus': 'https://schema.org/EventScheduled',
          'url': url, 'image': [img], 'description': desc, 'organizer': {'@type': 'Organization', 'name': m['organiser'], **({'url': m['website']} if m.get('website') else {})},
          'location': {'@type': 'Place', 'name': m.get('venue') or where(m), 'address': {k: x for k, x in {'@type': 'PostalAddress', 'streetAddress': m.get('venue_address'), 'addressLocality': city if m.get('city') else None, 'addressCountry': code or m.get('country')}.items() if x}}}
    a, b = D(m['start']), D(m['end'])
    tiles = ''.join(f'<span>{WD[d.weekday()]}<b>{d.day}</b></span>' for d in (a + dt.timedelta(i) for i in range((b - a).days + 1)))
    n = len(city); size = ' class="long"' if n > 13 else ' class="mid"' if n > 10 else ''
    art = f'<img src="../../places/{key}.svg" alt="Drawing of {E(city)}" width="402" height="172">' if key in pics else hills(m, city)
    ch = changes(m, max(checked, data['checked'], data.get('deadlines_checked') or '')); by = lambda s: f'<time datetime="{s}" data-by>{long_date(s)}</time>'
    note = lambda t, more='': '' if not t else f'<details><summary>{more}</summary><span class="note">{E(t)}</span></details>' if more and len(t) > 230 else f'<span class="note">{E(t)}</span>'
    link = lambda u, t: f'<a href="{E(u)}" rel="noopener">{E(t)}</a>'
    prog = {'published': 'Programme published', 'preliminary': 'Preliminary programme'}.get(m.get('programme_status'), 'Not yet published')
    o = head(title, desc, url, img, f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>\n<style>{CSS % {"up": "../../"}}{MEET_CSS}</style>\n</head>\n<body>\n', 'article')
    o += top('../../') + f'\n<main class="w"><div class="two">\n<article class="one">\n<div class="pic">{art}<span{size}>{E(city)}</span></div>\n'
    o += f'<p class="kick">{E(" · ".join(spec[s] for s in m["specialty"] if s in spec))} · {"Course" if m.get("kind") == "course" else "Congress"} · <span class="nb">{flag(code)} {E(m.get("country") or m["region"])}</span></p>\n<h1>{E(m["short"])}</h1>\n'
    if m['name'] != m['short']: o += f'<p class="full">{E(m["name"])}</p>\n'
    o += f'<p class="org">{E(m["organiser"])}</p>\n<p class="when">{span(m)}</p>\n<div class="days" aria-hidden="true">{tiles}</div>\n'
    if m.get('dates_status') == 'provisional': o += '<p class="lead">Dates provisional: the organiser has not yet confirmed them.</p>\n'
    if ch: o += f'<div class="chg"><h2>Changed {D(max(c["on"] for c in ch)).day} {MONTHS[D(max(c["on"] for c in ch)).month - 1]}</h2>' + ''.join('<p><b>%s</b>, %s</p>' % tuple(E(x) for x in change_words(m, c)) for c in ch) + '</div>\n'
    o += f'<div class="btns"><a class="btn go" href="../../#{m["id"]}">Open in the Almanac</a>' + (f'<a class="btn" href="{E(m["website"])}" rel="noopener">Official site ↗</a>' if m.get('website') else '') + f'<a class="btn" href="../../ics/{m["id"]}.ics">Add to calendar</a>' + (f'<a class="btn" id="pic" href="post.jpg?v={pv}" download="{m["id"]}.jpg">Save picture</a>' if pv else '') + '</div>\n'
    o += '<p class="lead">The Almanac adds flights from your home airport, the leave days to ask for, hotels near the venue and where to eat.</p>\n</article>\n<div>\n'
    ab = 'Late-breaking abstracts' if late(m) else 'Abstracts'
    o += f'<section class="sec"><h2>Deadlines and fees</h2><dl><dt>{ab}</dt><dd>{by(m["abstract_deadline"]) if m.get("abstract_deadline") else "No date published"}{note(m.get("abstract_note"), "About the abstract call")}</dd><dt>Early rate</dt><dd>{by(m["early_registration_deadline"]) if m.get("early_registration_deadline") else "No date published"}{note(m.get("registration_note"), "Fees and terms")}</dd>' + (f'<dt>Registration opens</dt><dd>{long_date(m["registration_opens"])}</dd>' if (m.get('registration_opens') or '') > checked else '') + (f'<dt>Trainee rate</dt><dd>{E(m["trainee_rate"])}</dd>' if m.get('trainee_rate') else '') + '</dl></section>\n'
    ap = '<br>'.join(f'{c} {E(names.get(c, ""))}'.strip() for c in m.get('airports') or [])
    o += f'<section class="sec"><h2>Where</h2><dl><dt>City</dt><dd>{E(where(m))}</dd>' + (f'<dt>Venue</dt><dd>{E(m["venue"])}{note(m.get("venue_address"))}</dd>' if m.get('venue') else '') + (f'<dt>Airports</dt><dd>{ap}</dd>' if ap else '')
    if m.get('official_hotels') or m.get('accommodation_url'): o += '<dt>Hotels</dt><dd>' + '<br>'.join(E(h) for h in m.get('official_hotels') or []) + ((f'<span class="note">{link(m["accommodation_url"], "Official accommodation page")}</span>' if m.get('official_hotels') else link(m['accommodation_url'], 'Official accommodation page')) if m.get('accommodation_url') else '') + '</dd>'
    o += '</dl></section>\n'
    o += f'<section class="sec"><h2>Programme and CME</h2><dl><dt>Programme</dt><dd>{link(m["programme_url"], prog) if m.get("programme_url") else prog}{note("The programme page exists but is still empty.") if m.get("programme_url") and prog == "Not yet published" else ""}</dd><dt>CME</dt><dd>{E(m.get("cme") or "Not yet published")}</dd></dl></section>\n'
    srcs = ''.join(f'<li>{link(s["url"], re.sub(r"^https?://(www[.])?", "", s["url"]).rstrip("/"))}</li>' for s in m.get('sources') or [])
    o += f'<section class="sec"><h2>Sources</h2><ul class="src">{srcs}</ul></section>\n'
    nb = [(x, w) for x, w in ((prev, 'Before it'), (nxt, 'After it')) if x]
    if nb: o += '<section class="sec"><h2>Around the same time</h2><div class="near">' + ''.join(f'<a href="../{x["id"]}/">{E(x["short"])}<small>{span(x)}, {E(place(x, same)[0])}</small></a>' for x, w in nb) + '</div><a class="all" href="../../all/">All meetings</a></section>\n'
    o += f'</div>\n</div>\n<footer class="foot"><p>Checked {long_date(checked)} against the organiser\'s page. Deadlines move and dates get confirmed late, so open the official site before you book.</p>{CRED}</footer>\n</main>\n{JS}\n</body>\n</html>\n'
    return o


def all_page(ms, ctx):
    data, pics, same, spec, cc, names = ctx; checked = max(data['checked'], data.get('deadlines_checked') or '')
    w0, w1 = (D(x) for x in data['window']); rng = f'{MONTHS[w0.month - 1]} {w0.year} to {MONTHS[w1.month - 1]} {w1.year}'
    desc = f'{len(ms)} anaesthesia, critical care and pain meetings worldwide, {rng}: dates, city, abstract deadline and early rate for each, read from the organisers\' own pages.'
    css = """
h1{font-size:clamp(30px,8vw,42px);line-height:1.05;font-weight:800;margin-top:10px}.lead{color:var(--ink-2);margin:8px 0 0;max-width:64ch}
h2{font-size:24px;font-weight:800;margin:30px 0 4px}ul{list-style:none;padding:0}li{display:grid;grid-template-columns:104px minmax(0,1fr);gap:2px 14px;padding:11px 0;border-top:1.5px solid var(--rule)}
li>time{font-weight:700;font-size:16px}li a{font-weight:700;font-size:18px;line-height:1.25;color:var(--ink);text-decoration:none}li a:hover{text-decoration:underline}li p{color:var(--ink-2);font-size:15.5px}li .dl{grid-column:2;color:#B5371F;font-weight:600}li time span{white-space:nowrap}
.foot{border-top:1.5px solid var(--rule);margin-top:30px;padding:18px 0 34px;color:var(--ink-2);font-size:15px}.foot p+p{margin-top:8px}
@media (min-width:820px){li{grid-template-columns:150px minmax(0,1fr) 330px}li .dl{grid-column:3;grid-row:1}}"""
    o = head(f'All anaesthesia meetings, {rng} | Anaesthesia Meetings Almanac', desc, PUB + 'all/', PUB + 'anaesthesia-meetings-card-v3.png', f'<style>{CSS % {"up": "../"}}{css}</style>\n</head>\n<body>\n')
    o += f'<header class="w top"><a class="brand" href="../">Anaesthesia Meetings <i>Almanac</i></a></header>\n<main class="w"><h1>All meetings</h1><p class="lead">{desc} Last checked {long_date(checked)}. <a href="../">Open the Almanac</a> for flights, leave days, hotels and filters.</p>\n'
    key = None
    for m in ms:
        a, b = D(m['start']), D(m['end'])
        if (a.year, a.month) != key:
            if key: o += '</ul>\n'
            key = (a.year, a.month); o += f'<h2>{MONTHS[a.month - 1]} {a.year}</h2>\n<ul>\n'
        sh = lambda d: f'{d.day} {MONTHS[d.month - 1][:3]}'
        when = f'<span>{sh(a)}</span>' if a == b else f'<span>{a.day}–{sh(b)}</span>' if a.month == b.month else f'<span>{sh(a)}–</span><wbr><span>{sh(b)}</span>'
        dl = [f"{'Late-breaking abstracts' if late(m) else 'Abstracts'} {sh(D(m['abstract_deadline']))} {m['abstract_deadline'][:4]}"] if m.get('abstract_deadline') and m['abstract_deadline'] >= checked else []
        if m.get('early_registration_deadline') and m['early_registration_deadline'] >= checked: dl.append(f"Early rate to {sh(D(m['early_registration_deadline']))} {m['early_registration_deadline'][:4]}")
        o += f'<li><time datetime="{m["start"]}">{when}</time><div><a href="../m/{m["id"]}/">{E(m["short"])}</a><p>{E(where(m))}</p></div>' + (f'<p class="dl">{"<br>".join(dl)}</p>' if dl else '') + '</li>\n'
    return o + f'</ul>\n<footer class="foot">{CRED}</footer>\n</main>\n</body>\n</html>\n'


# ---------- the link pictures ----------
CARD = """<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Jost;font-weight:100 900;src:url(file://%(root)s/tools/fonts/jost-latin-wght-normal.woff2)}
@font-face{font-family:Jost;font-weight:100 900;src:url(file://%(root)s/tools/fonts/jost-latin-ext-wght-normal.woff2);unicode-range:U+0100-02BA,U+1E00-1E9F}
*{margin:0;box-sizing:border-box}body{width:1200px;height:630px;background:#FBF3E3;font-family:Jost,sans-serif;color:#1D3350;overflow:hidden;font-variant-numeric:lining-nums}
#p{position:relative;height:480px;overflow:hidden;background:linear-gradient(#CBE2F0,#F3F1E3)}#p img{width:1200px;height:513px;display:block;margin-top:-12px}#h svg{position:absolute;left:0;bottom:0;width:1200px;height:480px}
#c{position:absolute;left:54px;top:38px;font-size:94px;line-height:1;font-weight:800;letter-spacing:.05em;text-transform:uppercase;white-space:nowrap}
#t{position:absolute;left:54px;top:493px;font-size:57px;line-height:1.08;font-weight:800;color:#C4381F;white-space:nowrap}
#d{position:absolute;left:54px;top:564px;font-size:34px;line-height:1.1;font-weight:600;white-space:nowrap}
#b{position:absolute;right:54px;top:568px;font-size:29px;line-height:1.1;font-weight:700;white-space:nowrap}#b i{font-style:normal;color:#C4381F}</style>
<div id="p"><img id="a"><div id="h"></div><div id="c"></div></div><div id="t"></div><div id="d"></div><div id="b">Meetings <i>Almanac</i></div>"""
SET = """async o => { const $ = i => document.getElementById(i), a = $('a'); a.style.display = o.art ? 'block' : 'none'; $('h').innerHTML = o.art ? '' : o.hills; if (o.art) { a.src = o.art; await a.decode(); }
  $('c').textContent = o.city; $('t').textContent = o.name; $('d').textContent = o.when; await document.fonts.ready;
  const fit = (e, size, max) => { e.style.fontSize = size + 'px'; let s = size; while (e.scrollWidth > max && s > 20) e.style.fontSize = (s -= 1) + 'px'; };
  fit($('c'), 94, 1090); fit($('t'), 57, 1092); fit($('d'), 34, 1200 - 108 - $('b').offsetWidth - 34); return [$('c').scrollWidth, $('t').scrollWidth, $('d').scrollWidth]; }"""


POST = """<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Jost;font-weight:100 900;src:url(file://%(root)s/tools/fonts/jost-latin-wght-normal.woff2)}
@font-face{font-family:Jost;font-weight:100 900;src:url(file://%(root)s/tools/fonts/jost-latin-ext-wght-normal.woff2);unicode-range:U+0100-02BA,U+1E00-1E9F}
*{margin:0;box-sizing:border-box}body{width:1080px;height:1350px;background:#FBF3E3;font-family:Jost,sans-serif;color:#1D3350;overflow:hidden;font-variant-numeric:lining-nums tabular-nums}
#p{position:relative;height:462px;overflow:hidden;background:linear-gradient(#CBE2F0,#F3F1E3)}#p img{width:1080px;height:462px;display:block}#h svg{position:absolute;left:0;bottom:0;width:1080px;height:462px}
#c{position:absolute;left:54px;top:36px;font-size:84px;line-height:1;font-weight:800;letter-spacing:.05em;text-transform:uppercase;white-space:nowrap}
#x{position:absolute;left:54px;right:54px;top:462px;bottom:0;display:flex;flex-direction:column;justify-content:space-between;padding:44px 0 40px}
#t{font-weight:800;color:#C4381F;line-height:1.02;text-wrap:balance}#n{font-weight:500;line-height:1.24;color:#33485E;margin-top:14px;text-wrap:pretty}
#d{font-size:60px;font-weight:800;line-height:1.05;white-space:nowrap}
#w{display:grid;grid-template-columns:repeat(7,1fr);gap:12px;margin-top:22px}#w i{font-style:normal;font-size:30px;font-weight:600;color:#33485E;text-align:center;line-height:1}
#w b{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;border-radius:18px;background:#FFFBF3;box-shadow:inset 0 0 0 3px #E6D9BD;font-size:56px;font-weight:700;line-height:.95}#w b small{font-size:31px;font-weight:600;color:#33485E;line-height:1}#w b.on{background:#C4381F;box-shadow:none;color:#fff}#w b.on small{color:#FFF0DC}
#l{font-size:38px;font-weight:600;line-height:1.24}#l span{display:block}
#f{border-top:3px solid #E6D9BD;padding-top:20px;color:#33485E}#f p{display:flex;justify-content:space-between;align-items:baseline;white-space:nowrap}#f strong{font-size:29.5px;font-weight:800;color:#1D3350}#f strong em{font-style:normal;color:#C4381F}#f span{font-size:24.5px;font-weight:600}#f p+p{margin-top:9px;font-size:27px;font-weight:500}</style>
<div id="p"><img id="a"><div id="h"></div><div id="c"></div></div>
<div id="x"><div><div id="t"></div><div id="n"></div></div><div><div id="d"></div><div id="w"></div></div><div id="l"></div>
<div id="f"><p><strong>Anaesthesia Meetings <em>Almanac</em></strong><span>ganeshsivasankara.com/anaesthesia-meetings</span></p><p>Dr Ganesh Sivasankara · MD · FRCA · FCARCSI · Consultant Anaesthetist</p></div></div>"""
SET_POST = """async o => { const $ = i => document.getElementById(i), a = $('a'), px = (e, s) => { e.style.fontSize = s + 'px'; }, z = e => parseFloat(getComputedStyle(e).fontSize);
  a.style.display = o.art ? 'block' : 'none'; $('h').innerHTML = o.art ? '' : o.hills; if (o.art) { a.src = o.art; await a.decode(); }
  $('c').textContent = o.city; $('t').textContent = o.name; $('n').textContent = o.full; $('n').style.display = o.full ? '' : 'none'; $('d').textContent = o.when;
  const many = o.weeks.length > 1, tall = !many ? 138 : o.weeks.length > 2 ? 78 : 98;
  $('w').innerHTML = (many ? o.wd.map(d => `<i>${d}</i>`).join('') : '') + o.weeks.map(r => r.map((d, i) => `<b class="${d[1] ? 'on' : ''}" style="height:${tall}px">${many ? '' : `<small>${o.wd[i]}</small>`}${d[0]}</b>`).join('')).join('');
  await document.fonts.ready;
  const fit = (e, size, min) => { let s = size; px(e, s); while (e.scrollWidth > 972 && s > min) px(e, s -= 1); return e.scrollWidth <= 972; };
  const lines = e => Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight));
  fit($('c'), 84, 40); fit($('d'), 60, 40);
  $('t').style.whiteSpace = 'nowrap'; if (!fit($('t'), 112, 78)) { $('t').style.whiteSpace = 'normal'; let s = 84; px($('t'), s); while (lines($('t')) > 2 && s > 50) px($('t'), s -= 1); }
  let s = 37; px($('n'), s); while (o.full && lines($('n')) > 3 && s > 28) px($('n'), s -= 1);
  // the venue and the city on one line when they fit, else a line each, else as they fall
  const l = $('l'); l.style.textWrap = ''; l.style.whiteSpace = 'nowrap'; l.textContent = [o.venue, o.place].filter(Boolean).join(', ');
  if (!fit(l, 38, 37)) { l.replaceChildren(...[o.venue, o.place].filter(Boolean).map(t => Object.assign(document.createElement('span'), {textContent: t}))); if (!fit(l, 38, 31)) { l.textContent = [o.venue, o.place].filter(Boolean).join(', '); l.style.whiteSpace = 'normal'; l.style.textWrap = 'balance'; s = 38; px(l, s); while (lines(l) > 2 && s > 28) px(l, s -= 1); } }
  // the longest cruises: tighten the tiles and the type until the parts stand clear of each other
  const x = $('x'), gap = () => { const k = [...x.children].map(e => e.getBoundingClientRect()); return x.scrollHeight > x.clientHeight ? -1 : Math.min(...k.slice(1).map((r, i) => r.top - k[i].bottom)); };
  for (let k = 0; k < 40 && gap() < 26; k++) { for (const b of $('w').querySelectorAll('b')) b.style.height = Math.max(62, parseFloat(b.style.height) - 2) + 'px'; for (const [e, min] of [[$('t'), 58], [$('n'), 30], [l, 31], [$('d'), 52]]) if (z(e) > min) px(e, z(e) - 1); }
  return {gap: Math.round(gap()), wide: Math.max($('c').scrollWidth, $('t').scrollWidth, $('n').scrollWidth, $('d').scrollWidth, l.scrollWidth, ...[...$('f').children].map(e => e.scrollWidth)), sizes: [z($('t')), lines($('t')), z($('n')), z($('d')), z(l), lines(l)]}; }"""


def stamp_of(f, art, version): return hashlib.sha1((json.dumps(f, sort_keys=True) + version + (hashlib.sha1(open(os.path.join(ROOT, art), 'rb').read()).hexdigest() if art else '')).encode()).hexdigest()[:10]
def post_facts(m, ctx):
    city, sub, key = place(m, ctx[2]); art = f'places/{key}.svg' if key in ctx[1] else ''; a, b = D(m['start']), D(m['end']); w0 = a - dt.timedelta(a.weekday()); day = lambda r, i: w0 + dt.timedelta(7 * r + i)
    f = {'city': city, 'hills': '' if art else hills(m, city), 'name': m['short'], 'full': m['name'] if m['name'].strip() != m['short'].strip() else '', 'when': span(m) + ('' if m.get('dates_status') != 'provisional' else ', provisional'), 'art': art,
         'venue': m.get('venue') or '', 'place': where(m), 'weeks': [[[day(r, i).day, a <= day(r, i) <= b] for i in range(7)] for r in range((b - w0).days // 7 + 1)], 'wd': WD}
    return f, stamp_of(f, art, 'post' + POST_VERSION)
def card_facts(m, ctx):
    city, sub, key = place(m, ctx[2]); art = f'places/{key}.svg' if key in ctx[1] else ''
    f = {'city': city, 'hills': '' if art else hills(m, city), 'name': m['short'], 'when': span(m, True) + ('' if m.get('dates_status') != 'provisional' else ', provisional'), 'art': art}
    raw = json.dumps(f, sort_keys=True) + CARD_VERSION + (hashlib.sha1(open(os.path.join(ROOT, art), 'rb').read()).hexdigest() if art else '')
    return f, hashlib.sha1(raw.encode()).hexdigest()[:10]


def draw(kind, todo):
    """Draw the pictures of one kind ("card" or "post") that are missing or out of date. Returns the ids drawn."""
    from playwright.sync_api import sync_playwright
    done = []; page, fill, size, q = (CARD, SET, (1200, 630), 80) if kind == 'card' else (POST, SET_POST, (1080, 1350), 84)
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel='chrome')
        except Exception: b = p.chromium.launch()
        pg = b.new_page(viewport={'width': size[0], 'height': size[1]}); tmp = os.path.join(ROOT, 'tools', '.card.html')
        open(tmp, 'w', encoding='utf-8').write(page.replace('%(root)s', ROOT))
        try:
            pg.goto('file://' + tmp)
            for m, f in todo:
                r = pg.evaluate(fill, {**f, 'art': 'file://' + os.path.join(ROOT, f['art']) if f['art'] else ''})
                os.makedirs(os.path.join(ROOT, 'm', m['id']), exist_ok=True)
                if kind == 'post' and (r['gap'] < 20 or r['wide'] > 973): print('check the picture of', m['id'], r, file=sys.stderr)
                pg.screenshot(path=os.path.join(ROOT, 'm', m['id'], kind + '.jpg'), type='jpeg', quality=q); done.append(m['id'])
        finally: b.close(); os.remove(tmp)
    return done


def write(rel, text):
    path = os.path.join(ROOT, rel); os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    if os.path.exists(path) and open(path, encoding='utf-8').read() == text: return 0
    open(path, 'w', encoding='utf-8', newline='').write(text); return 1


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--no-cards', action='store_true'); args = ap.parse_args()
    ctx = load(); data = ctx[0]; ms = sorted(data['meetings'], key=lambda m: (m['start'], m['short'].lower())); stamp, left, drawn = {}, 0, 0
    def held(m, kind):   # the picture that is there now, and its stamp
        pg = os.path.join(ROOT, 'm', m['id'], 'index.html'); img = os.path.join(ROOT, 'm', m['id'], kind + '.jpg')
        v = re.search(kind + r'\.jpg\?v=([0-9a-f]+)', open(pg, encoding='utf-8').read()) if os.path.exists(pg) else None
        return v.group(1) if v and os.path.exists(img) else None
    for kind, facts in (('card', card_facts), ('post', post_facts)):
        want = {m['id']: facts(m, ctx) for m in ms}; have = {m['id']: held(m, kind) for m in ms}; todo = [(m, want[m['id']][0]) for m in ms if have[m['id']] != want[m['id']][1]]; done = []
        if todo and not args.no_cards:
            try: done = draw(kind, todo)
            except Exception as e: print('pictures not drawn:', str(e)[:300], file=sys.stderr)
        for i in done: have[i] = want[i][1]
        stamp[kind] = have; left += len(todo) - len(done); drawn += len(done)
    n = sum(write(f"m/{m['id']}/index.html", meeting_page(m, ms[i - 1] if i else None, ms[i + 1] if i + 1 < len(ms) else None, ctx, stamp['card'][m['id']], stamp['post'][m['id']])) for i, m in enumerate(ms))
    ahead = [m for m in ms if m['end'] >= max(data['checked'], data.get('deadlines_checked') or '')]
    n += write('all/index.html', all_page(ahead, ctx))
    day = lambda m: m.get('checked') or data['checked']
    urls = [(PUB, data['checked']), (PUB + 'all/', max(data['checked'], data.get('deadlines_checked') or ''))] + [(f"{PUB}m/{m['id']}/", day(m)) for m in ahead]
    n += write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n' for u, d in urls) + '</urlset>\n')
    print(f'{len(ms)} meeting pages, {n} files written, {drawn} pictures drawn, {left} still to draw')


if __name__ == '__main__': main()
