#!/usr/bin/env python3
"""Besøkstelleren: database, teller.js og statistikksiden. Kjør: python3 kilde/test_besok.py [mappe for skjermbilde]
Krever PostgreSQL lokalt og playwright. Den bygde siden kjøres som laerlingjakt.no mot en lokal database. Ingenting sendes ut."""
import json, os, subprocess, sys, tempfile, shutil, mimetypes, glob
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));SHOTS=sys.argv[1] if len(sys.argv)>1 else ''
BIN=sorted(glob.glob('/usr/lib/postgresql/*/bin'))[-1];T=tempfile.mkdtemp();os.chmod(T,0o777);fails=[];n=0
SU=['runuser','-u','postgres','--'] if os.getuid()==0 else []
UA='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1'
def ck(name,ok,info=''):
    global n;n+=1
    if not ok: fails.append(f'{name} {info}'[:400])
def sql(q,role=None,uid=''):
    pre=f"set role {role};set request.jwt.claims='{json.dumps({'sub':uid}) if uid else '{}'}';" if role else ''
    r=subprocess.run(SU+[BIN+'/psql','-h',T,'-p','5498','-qAtX','-v','ON_ERROR_STOP=1','postgres'],input=pre+q,capture_output=True,text=True)
    return r.returncode,(r.stdout.strip() if r.returncode==0 else r.stderr.strip())
O,X='a'*8+'-0000-4000-8000-000000000001','b'*8+'-0000-4000-8000-000000000002'
rows=lambda:sql("select page||'/'||src||'/'||n from private.visits order by 1")[1].split()
SENT=[]
def handler(rt):
    r=rt.request;u=urlparse(r.url)
    if u.hostname=='laerlingjakt.no':
        f=ROOT+u.path+('index.html' if u.path.endswith('/') else '')
        return rt.fulfill(path=f,content_type=mimetypes.guess_type(f)[0] or 'text/plain') if os.path.isfile(f) else rt.fulfill(status=404)
    if u.hostname=='www.google.com': return rt.fulfill(content_type='text/html',body='<a id=a href="https://laerlingjakt.no/laereplass/">x</a>')
    if not u.hostname.endswith('supabase.co'): return rt.abort()
    H={'access-control-allow-origin':'*','access-control-allow-headers':'*'}
    if r.method=='OPTIONS': return rt.fulfill(status=200,headers=H)
    b=json.loads(r.post_data or '{}');rc,o=0,'[]'
    if u.path.endswith('/count_visit'): SENT.append(sorted(b));rc,o=sql(f"select public.count_visit('{b['p_page']}','{b['p_src']}')",'anon')
    elif u.path.endswith('/owner_visits'): rc,o=sql(f"select public.owner_visits({b['p_days']})",'authenticated',O)
    elif u.path.endswith('/owner_stats'): o=json.dumps({'few':False,'now':None,'prev':None,'series':[{'d':'2026-12-31','apps':0}],'fylke':[],'fag':[],'status':{},'outcome':{}})
    return rt.fulfill(status=200 if rc==0 else 400,content_type='application/json',body=o or 'null',headers=H)
try:
    subprocess.run(SU+[BIN+'/initdb','-D',T+'/d','-A','trust','-U','postgres'],check=True,capture_output=True)
    subprocess.run(SU+[BIN+'/pg_ctl','-D',T+'/d','-w','-o',f"-p 5498 -k {T} -c listen_addresses=''",'-l',T+'/log','start'],check=True,capture_output=True)
    sql(f"""create role anon;create role authenticated;create schema auth;grant usage on schema auth to anon,authenticated;create schema private;
      create table private.owners(user_id uuid);insert into private.owners values('{O}');
      create function auth.uid() returns uuid language sql stable as $$select (current_setting('request.jwt.claims',true)::json->>'sub')::uuid$$;""")
    S=open(ROOT+'/kilde/besok.sql',encoding='utf8').read()
    for i in (1,2): rc,o=sql(S);ck(f'SQL kjøring {i}',rc==0 and 'ALL OK' in o,o)
    ck('anon leser ikke tabellen',sql('select * from private.visits','anon')[0]!=0)
    ck('anon får ikke tallene',sql('select public.owner_visits(30)','anon')[0]!=0)
    ck('annen bruker får ikke tallene','Ingen tilgang' in sql('select public.owner_visits(30)','authenticated',X)[1])
    sql("select public.count_visit('<b>','x')",'anon');ck('ukjent blir annet',rows()==['annet/annet/1'],rows())
    sql("update private.visits set n=50000");sql("select public.count_visit('a','b')",'anon');ck('dagsgrense',rows()==['annet/annet/50000'],rows());sql('truncate private.visits')
    with sync_playwright() as pw:
        b=pw.chromium.launch(args=['--disable-blink-features=AutomationControlled'])
        def visit(path,ua=UA,act=None,start=None):
            cx=b.new_context(viewport={'width':390,'height':800},service_workers='block',user_agent=ua);cx.route('**/*',handler);p=cx.new_page()
            p.on('pageerror',lambda e:ck('JavaScript-feil',False,str(e)));p.goto(start or 'https://laerlingjakt.no'+path);p.wait_for_timeout(500)
            if act: act(p);p.wait_for_timeout(500)
            keys=p.evaluate('()=>document.cookie');ck('ingen informasjonskapsel',keys=='',keys);cx.close()
        def case(name,want,*a,**k):
            sql('truncate private.visits');visit(*a,**k);ck(name,rows()==want,rows())
        case('direkte',['app/direkte/1'],'/')
        case('oppdatering telles ikke',['app/direkte/1'],'/',act=lambda p:p.reload())
        case('klasselenke',['app/klasse/1'],'/?k=03-ELELE2')
        case('merket lenke',['app/skole/1'],'/?fra=skole#klasse')
        case('TikTok-nettleser',['app/tiktok/1'],'/',ua=UA+' musical_ly_30 BytedanceWebview')
        case('bedrift',['bedrift/direkte/1'],'/bedrift.html')
        case('robot telles ikke',[],'/',ua='Mozilla/5.0 (compatible; Googlebot/2.1)')
        case('fra Google, så videre inne på siden',['fagside/google/1'],'',start='https://www.google.com/',act=lambda p:(p.click('#a'),p.wait_for_timeout(500),p.goto('https://laerlingjakt.no/',referer='https://laerlingjakt.no/laereplass/')))
        ck('sender bare to felt',all(s==['p_page','p_src'] for s in SENT),SENT)
        sql("truncate private.visits;insert into private.visits values(current_date,'app','tiktok',42),(current_date,'fagside','google',17),(current_date-40,'app','klasse',9)")
        cx=b.new_context(viewport={'width':390,'height':900},service_workers='block',device_scale_factor=2 if SHOTS else 1);cx.route('**/*',handler)
        cx.add_init_script('localStorage.setItem("lj_sbo",'+json.dumps(json.dumps({'a':'x','r':'y','e':9e9,'u':{'id':O,'email':'o@x.no','anon':False}}))+')')
        p=cx.new_page();p.on('pageerror',lambda e:ck('JavaScript-feil',False,str(e)));p.goto('https://laerlingjakt.no/statistikk.html');p.wait_for_selector('#b_src b')
        t=p.inner_text('#besok');ck('statistikksiden viser besøk','59 besøk' in t and 'TikTok' in t and 'Google' in t,t)
        if SHOTS: os.makedirs(SHOTS,exist_ok=True);p.wait_for_timeout(400);p.screenshot(path=SHOTS+'/besok.png')
        p.click('#period button[data-d="91"]');p.wait_for_timeout(500);ck('periode','68 besøk' in p.inner_text('#besok'),p.inner_text('#besok'));b.close()
finally:
    subprocess.run(SU+[BIN+'/pg_ctl','-D',T+'/d','-m','immediate','stop'],capture_output=True);shutil.rmtree(T,ignore_errors=True)
print(f'{n-len(fails)}/{n} OK');[print('FEIL:',f) for f in fails];sys.exit(bool(fails))
