#!/usr/bin/env python3
"""Lager sidene Google kan finne: /laereplass/<fag>/<fylke>/ fra data/f*.json. Kjør: python3 kilde/build_fag.py [--en fag/fylke]
Skriver mappen laereplass/ og sitemap.xml i repo-roten. Kjør den på nytt når data/ er oppdatert.
En fag+fylke-side lages bare når minst MIN bedrifter er godkjent. Fag uten navn i SOM gir feil, så ingen side får rar tekst."""
import json, glob, os, re, shutil, sys, collections
from html import escape as esc
K=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(K);UT=os.path.join(ROOT,'laereplass')
MIN=15;TOPP=10;BASE='https://laerlingjakt.no'
EN=sys.argv[sys.argv.index('--en')+1] if '--en' in sys.argv else ''
# «Læreplass …» slik elever søker etter det
SOM={'Akvakulturfaget':'i akvakultur','Ambulansefaget':'som ambulansearbeider','Anleggsgartnerfaget':'som anleggsgartner','Anleggsmaskinførerfaget':'som anleggsmaskinfører',
'Anleggsmaskinmekanikerfaget':'som anleggsmaskinmekaniker','Anleggsrørleggerfaget':'som anleggsrørlegger','Automatiseringsfaget':'som automatiker','Bakerfaget':'som baker',
'Barne- og ungdomsarbeiderfaget':'som barne- og ungdomsarbeider','Betongfaget':'som betongfagarbeider','Bilfaget, lette kjøretøy':'som bilmekaniker, lette kjøretøy','Bilfaget, tunge kjøretøy':'som bilmekaniker, tunge kjøretøy',
'Billakkererfaget':'som billakkerer','Bilskadefaget':'som bilskadereparatør','Blomsterdekoratørfaget':'som blomsterdekoratør','Brannforebygger':'som brannforebygger','Byggdrifterfaget':'som byggdrifter',
'CNC-maskineringsfaget':'som CNC-operatør','Dataelektronikerfaget':'som dataelektroniker','Dyrefaget':'i dyrefaget','Elektrikerfaget':'som elektriker','Energimontørfaget':'som energimontør','Energioperatørfaget':'som energioperatør',
'Ernæringskokkfaget':'som ernæringskokk','Ferskvarehandlerfaget':'som ferskvarehandler','Fiske og fangst':'i fiske og fangst','Fjell- og bergverksfaget':'som fjell- og bergverksarbeider','Frisørfaget':'som frisør',
'Gjenvinningsfaget':'som gjenvinningsoperatør','Helsearbeiderfaget':'som helsefagarbeider','Hestefaget':'i hestefaget','IT-driftsfaget':'i IT-drift','IT-utviklerfaget':'som IT-utvikler','Industrimekanikerfaget':'som industrimekaniker',
'Industrimontørfaget':'som industrimontør','Industrirørleggerfaget':'som industrirørlegger','Innholdsproduksjonsfaget':'i innholdsproduksjon','Kjemiprosessfaget':'i kjemiprosessfaget','Kokkfaget':'som kokk','Konditorfaget':'som konditor',
'Kulde- og varmepumpeteknikkfaget':'i kulde- og varmepumpeteknikk','Landbruk':'i landbruk','Landbruksmaskinmekanikerfaget':'som landbruksmaskinmekaniker','Logistikkfaget':'i logistikk','Låsesmedfaget':'som låsesmed',
'Maler- og overflateteknikkfaget':'som maler','Matrosfaget':'som matros','Mediedesignfaget':'som mediedesigner','Medieteknikkfaget':'som medietekniker','Murer- og flisleggerfaget':'som murer og flislegger','NDT-kontrollørfaget':'som NDT-kontrollør',
'Platearbeiderfaget':'som platearbeider','Produksjonsteknikkfaget':'i produksjonsteknikk','Reindriftsfaget':'i reindrift','Reiselivsfaget':'i reiseliv','Reservedelsfaget':'i reservedelsfaget','Rørleggerfaget':'som rørlegger','Salgsfaget':'i salg',
'Service- og administrasjonsfaget':'i service og administrasjon','Servitørfaget':'som servitør','Sikkerhetsfaget':'som vekter','Skipsmotormekanikerfaget':'som skipsmotormekaniker','Skogfaget':'i skogfaget','Snekkerfaget':'som snekker','Sveisefaget':'som sveiser',
'Telekommunikasjonsmontørfaget':'som telekommunikasjonsmontør','Tømrerfaget':'som tømrer','Vei- og anleggsfaget':'i vei- og anleggsfaget','Ventilasjons- og blikkenslagerfaget':'som ventilasjons- og blikkenslager','Yrkessjåførfaget':'som yrkessjåfør'}

slug=lambda s:re.sub(r'[^a-z0-9]+','-',s.lower().replace('æ','ae').replace('ø','o').replace('å','a')).strip('-')
fagslug=lambda n:slug(re.sub(r'faget\b','',n) if n not in('Dyrefaget','Hestefaget','Skogfaget') else n)
def low(n): return 'brannforebyggerfaget' if n=='Brannforebygger' else n if re.match(r'[A-ZÆØÅ]{2}',n) else n[0].lower()+n[1:]
# delepunkt bare i de lengste ordene, så «elektriker» aldri deles
myk=lambda t:re.sub(r'\w{18,}',lambda m:re.sub(r'(?=(?:montør|mekaniker|reparatør|dekoratør|operatør)$)','&shy;',m[0]),esc(t))
tall=lambda n:f'{n:,}'.replace(',','\u00a0')
bed=lambda n:f'{tall(n)} bedrift'+('' if n==1 else 'er')
# Samme regler som pentNavn i app.html
NOCAP=set('St Th Br Kr Chr Dr Mr Mrs Jr Sr Hr Fr Frk Gt Nr Ltd'.split());STORE=set('Naf Iss Obos Ikm Asko Abb Ntnu Iks Ikt Nuf Nav Hvac Gki'.split())
def pent(s):
    s=re.sub(r"[^\W_’']+(?:[’'][^\W_’']*)*",lambda m:(lambda w:'GmbH' if w=='Gmbh' else w.upper() if w in STORE or(re.fullmatch(r'[B-DF-HJ-NP-TV-XZ][b-df-hj-np-tv-xz]{1,3}\d*',w) and w not in NOCAP) else w)(m[0]),s or '')
    s=re.sub(r'^As (?=\S)','AS ',s);s=re.sub(r' As(?= avd |$)',' AS',s);s=re.sub(r' (Da|Ans)(?= avd |$)',lambda m:m[0].upper(),s)
    return re.sub(r'^Tine SA','TINE SA',re.sub(r'\bBane Nor\b','Bane NOR',re.sub(r'^Af (?=\S)','AF ',s)))
def sted(r):
    s=r[3].rsplit(r[4],1)[-1] if r[4] and r[4] in r[3] else r[3].split(',')[-1]
    o=[w if i and w in('i','på','og','stasjon') else '-'.join(d.capitalize() for d in w.split('-')) for i,w in enumerate(s.strip().lower().split())]
    return ' '.join(o)
def laer(r): return 2 if r[10]=='1 til 3' else int((re.match(r'\d+',str(r[10] or '')) or ['0'])[0])

F={};B=collections.defaultdict(dict);KODER=collections.defaultdict(lambda:collections.defaultdict(collections.Counter))
for p in sorted(glob.glob(os.path.join(ROOT,'data','f*.json'))):
    d=json.load(open(p,encoding='utf8'));F[d['fy']]=d
    for r in d['co']:
        for n in {d['fag'][f][0] for f in r[2]}: B[n].setdefault(d['fy'],[]).append(r)
        for f in r[2]: KODER[d['fag'][f][0]][d['fy']][f]+=1
FY=sorted(F,key=lambda f:F[f]['fyn']);NAVN={f:F[f]['fyn'] for f in F}
DATO=F['03']['date']
SIDER={(n,f) for n in B for f in B[n] if len(B[n][f])>=MIN}
FAG=sorted({n for n,_ in SIDER})
if set(FAG)-set(SOM): sys.exit('Mangler i SOM: '+', '.join(set(FAG)-set(SOM)))
if len({fagslug(n) for n in FAG}|{slug(v) for v in NAVN.values()})!=len(FAG)+len(NAVN): sys.exit('To sider får samme adresse')
url=lambda *a:'/laereplass/'+''.join(x+'/' for x in a)
u=lambda n,f:url(fagslug(n),slug(NAVN[f]))

def vei(n,fy):
    ut=[]
    for p in F[fy]['progs']:
        for v in p['v']:
            if v['c'][0]!='X' and v['c'][-1]=='2' and any(F[fy]['fag'][f][0]==n for f in v['f']): ut.append((p['n'],v['n']))
    return ut

LOGO=open(os.path.join(K,'logo.svg.txt'),encoding='utf8').read().replace('role="img" aria-label="Lærlingjakt"','aria-hidden="true"')
def side(sti,tittel,besk,smuler,kropp):
    ld=json.dumps({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':i+1,'name':t,'item':BASE+h} for i,(t,h) in enumerate(smuler)]},ensure_ascii=False,separators=(',',':'))
    nav=''.join(f'<li><a href="{h}">{esc(t)}</a></li>' for t,h in smuler[:-1])+f'<li aria-current="page">{esc(smuler[-1][0])}</li>'
    html=f'''<!DOCTYPE html>
<html lang="nb">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(tittel)}</title>
<meta name="description" content="{esc(besk)}">
<link rel="canonical" href="{BASE}{sti}">
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Lærlingjakt">
<meta property="og:locale" content="nb_NO">
<meta property="og:url" content="{BASE}{sti}">
<meta property="og:title" content="{esc(tittel)}">
<meta property="og:description" content="{esc(besk)}">
<meta property="og:image" content="{BASE}/deling.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<script>try{{var t=localStorage.getItem('lpe_theme');if(t==='dark'||t==='light')document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/laereplass/stil.css">
<script src="/teller.js" defer></script>
<script type="application/ld+json">{ld}</script>
</head>
<body>
<header><a href="/">{LOGO}lærlingjakt</a></header>
<main>
<nav aria-label="Brødsmuler"><ol>{nav}</ol></nav>
{kropp}
</main>
<footer><p>Bedriftene er hentet {esc(DATO)} fra Nasjonalt lærebedriftsregister (Udir) og Brønnøysundregistrene.</p><p><a href="/laereplass/">Alle fag og fylker</a> · <a href="/personvern.html">Personvern</a></p></footer>
</body>
</html>
'''
    m=os.path.join(ROOT,sti.strip('/'));os.makedirs(m,exist_ok=True)
    open(os.path.join(m,'index.html'),'w',encoding='utf8').write(html);LAGET.append(sti)
LAGET=[]
FRIST='<p class="frist"><b>Søk i Vigo innen 1. mars.</b> Fristen er 1. februar for lærekandidater, praksisbrevkandidater og deg som trenger særskilt tilrettelegging. <a href="https://www.vigo.no" rel="noopener">vigo.no</a></p>'
rad=lambda t,h,hoyre:f'<li>'+(f'<a href="{h}">{esc(t)}</a>' if h else f'<span>{esc(t)}</span>')+f'<span class="n">{hoyre}</span></li>'
def liste(r,k=''): return f'<ul class="l {k}">'+''.join(r)+'</ul>'

def fagfylke(n,f):
    R=B[n][f];N=len(R);fn=NAVN[f];tit=f'Læreplass {SOM[n]} i {fn}'
    kn=[f'<h1>{myk(tit)}</h1>',f'<p class="ing"><b>{bed(N)}</b> i {esc(fn)} er godkjent til å ta inn lærlinger i {esc(low(n))}. Det betyr ikke at alle har ledig plass, så spør flere.</p>',
        f'<p><a class="btn" href="/?f={f}-{".".join(c for c,_ in KODER[n][f].most_common())}">Se alle {tall(N)} bedriftene</a></p><p class="m">Gratis og uten innlogging. Du får kontaktinfo og hjelp til søknaden.</p>',FRIST]
    # største bedrifter, én rad per bedrift selv om den har flere avdelinger
    ov=f=='03' and sum(laer(r)>0 for r in R)>=TOPP;sett=set();topp=[]
    for r in sorted(R,key=lambda r:(-laer(r) if ov else 0,-(r[9] or 0),r[1])):
        nk=re.split(r' avd\b',r[1].lower())[0].strip()
        if nk in sett or not(laer(r) if ov else r[9]): continue
        sett.add(nk);topp.append(r)
        if len(topp)==TOPP: break
    if len(topp)>=5:
        hv=(lambda r:'1–3 lærlinger' if r[10]=='1 til 3' else f'{laer(r)} lærling'+('' if laer(r)==1 else 'er')) if ov else (lambda r:f'{tall(r[9])} ansatt'+('' if r[9]==1 else 'e'))
        kn.append(f'<h2>{"Bedriftene med flest lærlinger" if ov else "Bedriftene med flest ansatte"}</h2>'+('<p class="m">Tallet gjelder alle fag i bedriften.</p>' if ov else '')+liste(f'<li><span>{esc(pent(r[1]))}'+(f'<small>{esc(sted(r))}</small>' if f!='03' else '')+f'</span><span class="n">{hv(r)}</span></li>' for r in topp))
    st=collections.Counter(s for s in map(sted,R) if s)
    if len(st)>=3:
        t=st.most_common(8);rest=N-sum(c for _,c in t)
        kn.append(f'<h2>Her er bedriftene</h2>'+liste([rad(s,'',tall(c)) for s,c in t]+([rad('Andre steder','',tall(rest))] if rest else []),'to'))
    v=vei(n,f)
    if v: kn.append('<h2>Veien dit</h2><ol class="vei">'+f'<li><b>Vg1</b><span>{esc(v[0][0])}</span></li><li><b>Vg2</b><span>{esc(" eller ".join(dict.fromkeys(x[1] for x in v[:3])))}</span></li><li><b>Læretid</b><span>i bedrift, med fagprøve til slutt</span></li></ol>')
    andre=sorted((x for x in B[n] if x!=f and (n,x) in SIDER),key=lambda x:-len(B[n][x]))[:6]
    if andre: kn.append(f'<h2>Samme fag i andre fylker</h2>'+liste((rad(NAVN[x],u(n,x),tall(len(B[n][x]))) for x in andre),'to'))
    pr={x[0] for x in v};samme=[x for x in FAG if x!=n and (x,f) in SIDER and pr&{y[0] for y in vei(x,f)}] or [x for x in FAG if x!=n and (x,f) in SIDER]
    samme=sorted(samme,key=lambda x:-len(B[x][f]))[:6]
    if len(samme)<4: samme+=sorted((x for x in FAG if x!=n and x not in samme and (x,f) in SIDER),key=lambda x:-len(B[x][f]))[:4-len(samme)]
    kn.append(f'<h2>Andre fag i {esc(fn)}</h2>'+liste((rad(x,u(x,f),tall(len(B[x][f]))) for x in samme),'to')+f'<p><a href="{url(slug(fn))}">Alle fag i {esc(fn)}</a></p>')
    side(u(n,f),f'{tit} – {bed(N)}',f'{bed(N)} i {fn} er godkjent til å ta inn lærlinger i {low(n)}. Se listen, ring og søk. Gratis og uten innlogging.',[('Læreplasser',url()),(n,url(fagslug(n))),(fn,u(n,f))],'\n'.join(kn))

def fagside(n):
    N=sum(map(len,B[n].values()));tit=f'Læreplass {SOM[n]}'
    side(url(fagslug(n)),f'{tit} – {bed(N)} i Norge',f'{bed(N)} i Norge er godkjent til å ta inn lærlinger i {low(n)}. Se hvor mange det er i ditt fylke.',[('Læreplasser',url()),(n,url(fagslug(n)))],
     f'<h1>{myk(tit)}</h1><p class="ing"><b>{bed(N)}</b> i Norge er godkjent til å ta inn lærlinger i {esc(low(n))}. Velg fylket ditt.</p>'+liste((rad(NAVN[f],u(n,f) if (n,f) in SIDER else '',tall(len(B[n][f]))) for f in sorted(B[n],key=lambda f:-len(B[n][f]))),'stor')
     +(f'<p class="m">Fylker uten lenke har færre enn {MIN} bedrifter. Du finner dem i <a href="/">appen</a>.</p>' if any((n,f) not in SIDER for f in B[n]) else '')+FRIST)
def fylkeside(f):
    fn=NAVN[f];fs=sorted((n for n in FAG if (n,f) in SIDER),key=lambda n:-len(B[n][f]));N=len(F[f]['co']);alle=sum(f in B[n] for n in B);rest=alle-len(fs)
    side(url(slug(fn)),f'Læreplass i {fn} – {bed(N)} i {alle} fag',f'{bed(N)} i {fn} er godkjent til å ta inn lærlinger. Velg fag og se hvem de er. Gratis og uten innlogging.',[('Læreplasser',url()),(fn,url(slug(fn)))],
     f'<h1>Læreplass i {esc(fn)}</h1><p class="ing"><b>{bed(N)}</b> i {esc(fn)} er godkjent til å ta inn lærlinger. Velg fag.</p>'+liste((rad(n,u(n,f),tall(len(B[n][f]))) for n in fs),'stor')
     +(f'<p class="m">I tillegg har {esc(fn)} {rest} fag med færre enn {MIN} bedrifter.</p>' if rest else '')+f'<p><a class="btn" href="/?f={f}">Se alle fag i {esc(fn)}</a></p>'+FRIST)
def forside():
    N=sum(len(F[f]['co']) for f in F)
    side(url(),'Læreplasser i Norge – etter fag og fylke',f'{bed(N)} i Norge er godkjent til å ta inn lærlinger. Finn dem etter fag og fylke. Gratis og uten innlogging.',[('Læreplasser',url())],
     f'<h1>Læreplasser i Norge</h1><p class="ing"><b>{bed(N)}</b> er godkjent til å ta inn lærlinger. Velg fylke eller fag.</p><h2>Fylke</h2>'+liste((rad(NAVN[f],url(slug(NAVN[f])),tall(len(F[f]['co']))) for f in FY if any(y==f for _,y in SIDER)),'to')
     +'<h2>Fag</h2>'+liste((rad(n,url(fagslug(n)),tall(sum(map(len,B[n].values())))) for n in FAG),'to')+'<p><a class="btn" href="/">Finn bedrifter nær deg</a></p>'+FRIST)

shutil.rmtree(UT,ignore_errors=True);os.makedirs(UT);shutil.copy(os.path.join(K,'fagsider.css'),os.path.join(UT,'stil.css'))
if EN:
    for n,f in SIDER:
        if u(n,f)==url(*EN.split('/')): fagfylke(n,f)
    print(LAGET);sys.exit()
forside()
for f in FY:
    if any(y==f for _,y in SIDER): fylkeside(f)
for n in FAG: fagside(n)
for n,f in sorted(SIDER): fagfylke(n,f)
sm=open(os.path.join(K,'sitemap.xml'),encoding='utf8').read()
open(os.path.join(ROOT,'sitemap.xml'),'w',encoding='utf8').write(sm.replace('</urlset>',''.join(f'  <url><loc>{BASE}{s}</loc></url>\n' for s in LAGET)+'</urlset>'))
print(f'{len(SIDER)} fag+fylke, {len(FAG)} fag, {len(LAGET)} sider totalt')
