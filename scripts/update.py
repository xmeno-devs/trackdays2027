#!/usr/bin/env python3
"""Aggiorna data/events.json leggendo i siti degli organizzatori e rileva le variazioni."""
import json, re, html, subprocess, hashlib, datetime as dt, sys, urllib.request, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')
MESI = {'GENNAIO':1,'FEBBRAIO':2,'MARZO':3,'APRILE':4,'MAGGIO':5,'GIUGNO':6,'LUGLIO':7,'AGOSTO':8,'SETTEMBRE':9,'OTTOBRE':10,'NOVEMBRE':11,'DICEMBRE':12}
CIRCS = [('MUGELLO','Mugello'),('MISANO','Misano'),('CREMONA','Cremona'),('VALLELUNGA','Vallelunga'),('VARANO','Varano')]
YEAR = 2027
ERRORS = []
AUTO = ('promoracing.it','gasss.eu','proveliberemoto.it')

def get(u):
    try:
        return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=30).read().decode('utf8','ignore')
    except Exception:
        try:
            return subprocess.run(['curl','-sLk','-A','Mozilla/5.0',u],capture_output=True,timeout=60).stdout.decode('utf8','ignore')
        except Exception as e:
            ERRORS.append(f'{u}: {e}'); return ''

def txt(h):
    h = re.sub(r'(?s)<(script|style).*?</\1>','',h)
    return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',h))).strip()

def ev(circuit,start,end,org,event,price,unit,note,url,src,verify=None,book=None):
    s=dt.date.fromisoformat(start); e=dt.date.fromisoformat(end)
    return dict(circuit=circuit,start=start,end=end,organizer=org,event=event,price=price,price_unit=unit,price_note=note,
                url=url,book_url=book or url,src=src,days=(e-s).days+1,verify=verify)

def scrape_promo():
    base='https://www.promoracing.it'
    h=get(base+'/it/calendario/moto')
    if not h: return []
    dates={}
    for m in re.finditer(r'/it/calendario/moto\.(\d+)/([^"#]+)#(\d+)"[^>]*class="[^"]*?mnt(\d{6})',h):
        dates.setdefault((m.group(1),m.group(2)),set()).add(m.group(4)+m.group(3))
    out=[]
    for (i,slug),ds in sorted(dates.items()):
        if not any(d.startswith(str(YEAR)) for d in ds): continue
        url=f'{base}/it/calendario/moto.{i}/{slug}'
        page=get(url); t=txt(page)
        pos=[(t.upper().find(k),c) for k,c in CIRCS if k in t.upper()]
        circ=min(pos)[1] if pos else None
        if not circ: continue
        rows=[]
        for b,d in re.findall(r'data-box="(\d+)" data-day="(\d+)"',page):
            x=txt(get(f'{base}/inc/php/box-item.php?lng=it&box={b}'))
            name=x.split(' Pacchetto')[0].strip()[:40]
            p=re.search(r'€ ([\d.]+),00',x)
            rows.append((name,float(p.group(1).replace('.','')) if p else None))
        singles=[r for r in rows if 'acchetti' not in r[0].lower() and r[1]]
        pk=[r for r in rows if 'acchetti' in r[0].lower() and r[1]]
        price=min([r[1] for r in singles]) if singles else None
        note=' · '.join(f"{re.sub(r' [(].*','',n)} {p:.0f}" for n,p in singles)
        if pk: note+=' | '+' · '.join(f"{re.sub(r'PACCH. 3 GIORNI.*','',n).replace('Pacchetti','').replace('PACCHETTI','').strip()} {p:.0f}" for n,p in pk)
        if note: note+=' (early booking; pagando in pista +15 €)'
        ds=sorted(ds); title='Suzuki Tester Day' if 'suzuki' in slug else 'Prove moto'
        out.append(ev(circ,dt.datetime.strptime(ds[0],'%Y%m%d').date().isoformat(),dt.datetime.strptime(ds[-1],'%Y%m%d').date().isoformat(),
            'Promo Racing',title,price,'giorno',note or 'Prezzo non pubblicato',url,'promoracing.it',None if price else 'Prezzo non disponibile'))
    return out

def scrape_gasss():
    h=get('https://www.gasss.eu/it/events-kalender/?ical=1')
    out=[]
    for u in sorted(set(re.findall(r'https://www\.gasss\.eu/it/event/([a-z0-9-]+)/',h))):
        m=re.match(r'(mugello|misano|cremona|vallelunga|varano)-(\d\d)-(\d\d)-(\d\d)-(\d{4})$',u)
        if not m or int(m.group(5))!=YEAR: continue
        circ=m.group(1).title(); url=f'https://www.gasss.eu/it/event/{u}/'
        t=txt(get(url)); p=re.search(r'Prezzo: ([\d.]+)\s?€(?: - ([\d.]+)\s?€)?',t)
        price=float(p.group(1).replace('.','')) if p else None
        note=(f'da {p.group(1)} a {p.group(2)} € (3 giorni)' if p and p.group(2) else '3 giorni, i prezzi aumentano con le prenotazioni')
        s=f'{YEAR}-{m.group(4)}-{m.group(2)}'; e=f'{YEAR}-{m.group(4)}-{m.group(3)}'
        out.append(ev(circ,s,e,'Gasss',f'Gasss {circ}',price,'totale',note,url,'gasss.eu',None if price else 'Prezzo non disponibile'))
    return out

ORG={'RACING FACTORY':'Racing Factory','MES EXPERIENCE':'MES Experience','R&B MOTORACING':'R&B Motoracing','DELMO RACING':'Delmo Racing / TTN','FIRST ON TRACK':'First on Track'}
OVERRIDE={'1393-53811':('2027-03-21','R&B Motoracing / Racing Factory')}
def scrape_plm():
    out={}
    for i in range(28,41):
        h=get(f'https://www.proveliberemoto.it/it/{i}-x')
        for blk in re.split(r'<article',h)[1:]:
            m=re.search(r'<a[^>]+href="([^"]+/home/[^"]+)"[^>]*>\s*([^<]*?)\s*</a>',blk)
            if not m: continue
            url=html.unescape(m.group(1)).split('#')[0]; title=html.unescape(m.group(2)).strip().upper().replace('&AMP;','&')
            mm=re.match(r'(\d+(?:-\d+)*)\s+([A-Z]+)\s+(?:(\d{4})\s+)?(.*)',title)
            if not mm or mm.group(2) not in MESI or (mm.group(3) and int(mm.group(3))!=YEAR): continue
            rest=mm.group(4); circ=next((c for k,c in CIRCS if k in rest),None)
            if not circ or 'PROMO RACING' in rest or 'GASSS' in rest: continue
            org=next((v for k,v in ORG.items() if k in rest),None) or re.sub(r'.*PROVE LIBERE MOTO ','',rest).title()
            days=[int(x) for x in mm.group(1).split('-')]; mon=MESI[mm.group(2)]
            prices=[x for x in (float(p.replace('.','').replace(',','.')) for p in re.findall(r'([\d.]+,\d{2})\s*€',blk)) if x>=100]
            s=f'{YEAR}-{mon:02d}-{days[0]:02d}'; e=f'{YEAR}-{mon:02d}-{days[-1]:02d}'
            prices=prices[:1]
            for sub,(oe,oo) in OVERRIDE.items():
                if sub in url: e,org=oe,oo
            out[url]=ev(circ,s,e,org,None,min(prices) if prices else None,'giorno',None,url,'proveliberemoto.it',None if prices else 'Prezzo non disponibile')
    return list(out.values())

WATCH = {
 'Rossocorsa (calendario PDF)':'https://www.rossocorsaonline.com/prove',
 'Bobo Racing (calendario)':'https://www.bobosbk.it/calendario/',
 'Vallelunga ufficiale':'https://motorsport.vallelunga.it/pl-moto-2/',
 'Pistard (Vallelunga)':'https://www.pistard-racing.it/',
 '4G Moto':'https://www.4gmoto.com/fr/calendrier/',
 'Rehm Race Days':'https://www.rehmracedays.com/en/rehm-race-calendar/',
 'Calendrier-piste Mugello':'https://www.calendrier-piste.fr/circuit/42-Mugello/roulages',
 'Racing Freaks Mugello':'https://www.racingfreaks.de/strecke/mugello',
}
def watch_hashes():
    res={}
    for n,u in WATCH.items():
        h=get(u)
        if not h: continue
        res[n]=dict(url=u,hash=hashlib.sha1(txt(h).encode()).hexdigest())
    return res

def key(e): return f"{e['circuit']}|{e['start']}|{e['end']}|{e['organizer']}"

def main():
    p=f'{D}/events.json'
    old=json.load(open(p,encoding='utf8')) if os.path.exists(p) else {'events':[]}
    old_ev=old['events']
    manual=json.load(open(f'{D}/manual.json',encoding='utf8'))
    auto=[]
    for name,fn in [('promoracing.it',scrape_promo),('gasss.eu',scrape_gasss),('proveliberemoto.it',scrape_plm)]:
        r=fn()
        if not r:
            ERRORS.append(f'{name}: nessun evento letto, tengo i dati precedenti')
            r=[e for e in old_ev if e['src']==name]
        auto+=r
    merged={}
    for e in manual+auto: merged[key(e)]=e
    new=sorted(merged.values(),key=lambda e:(e['start'],e['circuit'],e['organizer']))
    o={key(e):e for e in old_ev}; n={key(e):e for e in new}
    ch=dict(added=[],removed=[],price=[],sources=[])
    brief=lambda e:dict(key=key(e),circuit=e['circuit'],organizer=e['organizer'],start=e['start'],end=e['end'],price=e['price'],url=e['book_url'])
    if old_ev:
        for k in n:
            if k not in o: ch['added'].append(brief(n[k]))
            elif n[k]['price']!=o[k]['price']: ch['price'].append(dict(brief(n[k]),old_price=o[k]['price']))
        for k in o:
            if k not in n and o[k]['src'] in AUTO: ch['removed'].append(brief(o[k]))
    wp=f'{D}/watch.json'; ow=json.load(open(wp)) if os.path.exists(wp) else {}
    nw=watch_hashes()
    for k,v in nw.items():
        if k in ow and ow[k]['hash']!=v['hash']: ch['sources'].append(dict(name=k,url=v['url']))
    for k,v in ow.items(): nw.setdefault(k,v)
    now=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    changed=any(ch[k] for k in ch) or not old_ev
    out=dict(updated=now if changed else old.get('updated',now),checked=now,events=new)
    json.dump(out,open(p,'w',encoding='utf8'),ensure_ascii=False,indent=1)
    json.dump(nw,open(wp,'w'),indent=1)
    ch.update(date=now,errors=ERRORS)
    json.dump(ch,open(f'{D}/changes.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
    L=[]
    if ch['added']: L+=['**Nuove date**']+[f"- {c['circuit']} {c['start']} {c['organizer']} ({c['price'] or 'prezzo n.d.'} €) {c['url']}" for c in ch['added']]
    if ch['price']: L+=['**Prezzi cambiati**']+[f"- {c['circuit']} {c['start']} {c['organizer']}: {c['old_price']} -> {c['price']} € {c['url']}" for c in ch['price']]
    if ch['removed']: L+=['**Date sparite**']+[f"- {c['circuit']} {c['start']} {c['organizer']}" for c in ch['removed']]
    if ch['sources']: L+=['**Fonti manuali cambiate (controllare e aggiornare data/manual.json)**']+[f"- {c['name']}: {c['url']}" for c in ch['sources']]
    if ERRORS: L+=['**Errori**']+[f'- {e}' for e in ERRORS]
    open(os.path.join(ROOT,'changes.md'),'w',encoding='utf8').write('\n'.join(L))
    print('\n'.join(L) or 'nessuna variazione'); print(len(new),'eventi')
main()
