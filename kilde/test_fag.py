#!/usr/bin/env python3
"""Tester fagsidene og ?f=-lenken. Kjør etter build_fag.py: python3 kilde/test_fag.py"""
import glob, json, os, re, subprocess, sys, time
from html import unescape
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));PORT=8790;U=f'http://127.0.0.1:{PORT}/';feil=[];n=0
def ck(navn,ok,info=''):
    global n;n+=1
    if not ok: feil.append(f'{navn} {info}')
# alle sidene: lenker, antall mot data, unike titler, ingen kontaktinfo
D={os.path.basename(p)[1:3]:json.load(open(p,encoding='utf8')) for p in glob.glob(ROOT+'/data/f*.json')}
S={p[len(ROOT):-10]:open(p,encoding='utf8').read() for p in glob.glob(ROOT+'/laereplass/**/index.html',recursive=True)}
sm=open(ROOT+'/sitemap.xml',encoding='utf8').read();tit=set();inn=set()
for s,h in S.items():
    ck('kart '+s,sm.count(f'<loc>https://laerlingjakt.no{s}</loc>')==1)
    ck('canonical '+s,f'rel="canonical" href="https://laerlingjakt.no{s}"' in h)
    t=re.search('<title>(.*?)</title>',h)[1];ck('unik tittel '+s,t not in tit,t);tit.add(t)
    ck('ingen kontaktinfo '+s,'tel:' not in h and 'mailto:' not in h and not re.search(r'\w@\w+\.\w',h))
    for l in re.findall(r'<a [^>]*href="(/[^"]*)"',h):
        if l.startswith('/laereplass/'): inn.add(l);ck('lenke '+s,l in S,l)
    m=re.search(r'href="/\?f=(\d\d)-([\w.]+)">Se alle ([\d\s]+) bedriftene',h)
    if m: ck('antall '+s,int(re.sub(r'\D','',m[3]))==sum(bool(set(r[2])&set(m[2].split('.'))) for r in D[m[1]]['co'])>=15,m[0])
ck('alle sider er lenket',inn==set(S),set(S)-inn)
srv=subprocess.Popen([sys.executable,'-m','http.server',str(PORT),'--bind','127.0.0.1'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
try:
  with sync_playwright() as p:
    b=p.chromium.launch()
    def ny(tema='light'):
        g=b.new_context(viewport={'width':360,'height':740},service_workers='block',color_scheme=tema).new_page();g.on('pageerror',lambda e:feil.append('js: '+str(e)));return g
    klar=lambda g:g.wait_for_function("()=>typeof renderHome==='function'&&document.body.dataset.page")
    g=ny('dark')
    lang=sorted(S,key=lambda s:-len(max(unescape(re.search('<h1>(.*?)</h1>',S[s])[1]).split(),key=len)))[:3]
    for s in ['/laereplass/','/laereplass/oslo/','/laereplass/frisor/','/laereplass/frisor/oslo/','/laereplass/elektriker/more-og-romsdal/']+lang:
        g.goto(U+s[1:]);ck('bredde '+s,g.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    ck('mørkt',g.evaluate('getComputedStyle(document.body).backgroundColor')=='rgb(17, 20, 19)')
    # ny elev: knappen gir faget og fylket
    g=ny();g.goto(U+'laereplass/elektriker/rogaland/');vis=int(re.sub(r'\D','',g.inner_text('.btn')));g.click('.btn');klar(g)
    ck('ny elev',g.evaluate("[FY,P.fylke,P.fag.join(),document.body.dataset.page,cur.length]")==['11','11','ELELE3','treff',vis],g.evaluate("[FY,P.fylke,P.fag.join(),document.body.dataset.page,cur.length]"))
    ck('ren adresse','?f' not in g.url);g.reload();klar(g);ck('husker etter ny lasting',g.evaluate("[FY,P.fag.join()]")==['11','ELELE3'])
    # to koder i samme fag
    g2=ny();g2.goto(U+'laereplass/');s=next(s for s in S if re.search(r'\?f=\d\d-\w+\.\w+"',S[s]));g2.goto(U+s[1:]);vis=int(re.sub(r'\D','',g2.inner_text('.btn')));g2.click('.btn');klar(g2)
    ck('to koder',g2.evaluate('cur.length')==vis,[s,vis])
    # elev med profil og lagrede bedrifter i Rogaland ser på frisør i Oslo: ingenting av det lagrede endres
    g.evaluate("()=>{P.fag=['ELELE3','BRØNN'].concat(Object.keys(FAG).filter(f=>/^TPB|^ELE/.test(f))).filter((f,i,a)=>FAG[f]&&a.indexOf(f)===i);saveP();togglePick(cur[0].c.no)}")
    les="()=>[localStorage.lpe_profil,localStorage.lpe_pick]";f0=g.evaluate(les)
    g.goto(U+'laereplass/frisor/oslo/');vis=g.inner_text('.btn');g.click('.btn');klar(g)
    ck('gjest ser riktig liste',g.evaluate("[FY,document.body.dataset.page,document.getElementById('a_fag').value]")==['03','alle','FDFRI3'] and re.sub(r'\D','',g.inner_text('#a_count'))==re.sub(r'\D','',vis),g.inner_text('#a_count'))
    ck('gjest: profil urørt',g.evaluate(les)==f0)
    g.evaluate("()=>{togglePick(C[0].no);togglePick(C[0].no);saveP()}");x=g.evaluate(les)
    ck('gjest: fag og lagrede overlever lagring',sorted(json.loads(x[0])['fag'])==sorted(json.loads(f0[0])['fag']) and json.loads(x[1])==json.loads(f0[1]))
    g.goto(U+'index.html');klar(g);ck('tilbake i eget fylke',g.evaluate("[FY,PICK.length]")==['11',len(json.loads(f0[1]))],g.evaluate("[FY,PICK.length,localStorage.lpe_pick]"))
    # samme fylke, annet fag
    f0=g.evaluate(les);g.goto(U+'laereplass/frisor/rogaland/');g.click('.btn');klar(g);ck('annet fag samme fylke',g.evaluate("[FY,document.body.dataset.page]")==['11','alle'] and json.loads(g.evaluate(les)[0])['fag']==json.loads(f0[0])['fag'])
    # bare fylke, og ugyldige lenker
    g=ny();g.goto(U+'laereplass/vestland/');g.click('.btn');klar(g);ck('bare fylke',g.evaluate("[FY,P.fylke,document.body.dataset.page]")==['46','46','hjem'])
    for bad in ('?f=99-TULL','?f=03-TULL','?f=<b>'):
        g=ny();g.goto(U+bad);klar(g);ck('ugyldig '+bad,g.evaluate("document.querySelectorAll('.ptile').length")==10 and g.evaluate('FY')=='03')
finally: srv.terminate()
print(f'{n-len([f for f in feil if not f.startswith("js")])} av {n} OK');[print('FEIL',f) for f in feil[:20]];sys.exit(bool(feil))
