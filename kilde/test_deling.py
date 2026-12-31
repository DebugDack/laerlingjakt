#!/usr/bin/env python3
"""Fra eleven krysser av for CV og karakterer til bedriften ser dem, og til eleven sletter alt.
Kjør: python3 kilde/test_deling.py [mappe for skjermbilder]. Krever PostgreSQL 16 lokalt (startes i en midlertidig mappe) og playwright.
Den bygde siden kjøres som laerlingjakt.no i nettleseren, mot en lokal database med schema.sql. Ingenting sendes ut."""
import json, os, subprocess, sys, tempfile, shutil, mimetypes, re, uuid, glob
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));SHOTS=sys.argv[1] if len(sys.argv)>1 else ''
D=json.load(open(f'{ROOT}/data/f03.json',encoding='utf8'));EL=[r for r in D['co'] if 'ELELE3' in r[2]][:4];A,B,C=[str(r[0]) for r in EL[:3]]
BIN=sorted(glob.glob('/usr/lib/postgresql/*/bin'))[-1];T=tempfile.mkdtemp();os.chmod(T,0o777);fails=[];n=0
SU=['runuser','-u','postgres','--'] if os.getuid()==0 else []
def ck(name,ok,info=''):
    global n;n+=1
    if not ok: fails.append(f'{name} {info}'[:400])
def sql(q,uid=None,mail=''):
    pre=''
    if uid:
        pre="set role authenticated;set request.jwt.claims='%s';"%json.dumps({'sub':uid,'email':mail,'is_anonymous':not mail})
    r=subprocess.run(SU+[BIN+'/psql','-h',T,'-p','5499','-qAtX','-v','ON_ERROR_STOP=1','postgres'],input=pre+q,capture_output=True,text=True)
    return r.returncode,(r.stdout.strip() if r.returncode==0 else r.stderr.strip())
lit=lambda v:'null' if v is None else "'"+str(v).replace("'","''")+"'"
USERS={};OFF=set()   # token -> (id, e-post)
def db(method,url,body,tok):
    u=urlparse(url);q=parse_qs(u.query);uid,mail=USERS.get(tok,(None,''));t=u.path.split('/rest/v1/')[1];b=json.loads(body) if body else {}
    if t.startswith('rpc/'):
        fn=t[4:];args=','.join(f'{k} => {lit(v)}' for k,v in b.items())
        if fn=='my_companies': s='select coalesce(json_agg(x),\'[]\') from public.my_companies() x'
        else: s=f'select to_json(public.{fn}({args}))' if fn in('company_stats','company_team') else f'select public.{fn}({args})'
        return sql(s,uid,mail)
    cols=q.get('select',['*'])[0];w=' and '.join(f"{k}={lit(v[0][3:])}" for k,v in q.items() if v[0].startswith('eq.')) or 'true'
    if method=='POST' and t=='events': return sql(f"insert into events(org_no,kind) values({lit(b['org_no'])},{lit(b['kind'])})",uid,mail)
    if method=='POST': return sql(f"with x as (insert into {t}({','.join(b)}) values({','.join(map(lit,b.values()))}) on conflict (student_id,org_no) do nothing returning {cols}) select coalesce(json_agg(x),'[]') from x",uid,mail)
    if method=='PATCH': return sql(f"with x as (update {t} set {','.join(k+'='+lit(v) for k,v in b.items())} where {w} returning {cols}) select coalesce(json_agg(x),'[]') from x",uid,mail)
    return sql(f"select coalesce(json_agg(x),'[]') from (select {cols} from {t} where {w}) x",uid,mail)
def handler(rt):
    r=rt.request;u=urlparse(r.url)
    if u.hostname=='laerlingjakt.no':
        f=ROOT+(u.path if u.path!='/' else '/index.html')
        return rt.fulfill(path=f,content_type=mimetypes.guess_type(f)[0] or 'text/plain') if os.path.isfile(f) else rt.fulfill(status=404)
    if not u.hostname.endswith('supabase.co'): return rt.abort()
    J=lambda x,s=200:rt.fulfill(status=s,content_type='application/json',body=x if isinstance(x,str) else json.dumps(x),headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'})
    if r.method=='OPTIONS': return J('')
    if any(o in r.url for o in OFF): return rt.abort()
    if '/auth/v1/signup' in u.path:
        i=str(uuid.uuid4());sql(f"insert into auth.users values('{i}')");USERS[i]=(i,'');return J({'access_token':i,'refresh_token':i,'expires_in':3600,'user':{'id':i,'is_anonymous':True}})
    rc,o=db(r.method,r.url,r.post_data,r.headers.get('authorization','').replace('Bearer ',''))
    return J(o or 'null') if rc==0 else J({'message':o},400)
def page(b,w,h,ls,path='/'):
    cx=b.new_context(viewport={'width':w,'height':h},service_workers='block',device_scale_factor=2 if SHOTS else 1);cx.route('**/*',handler)
    cx.add_init_script('window.open=()=>null;if(!localStorage.getItem("t")){const l='+json.dumps(ls)+';for(const k in l)localStorage.setItem(k,l[k]);localStorage.setItem("t","1")}')
    p=cx.new_page();p.set_default_timeout(6000);p.on('pageerror',lambda e:ck('JavaScript-feil',False,str(e)));p.goto('https://laerlingjakt.no'+path)
    if 'bedrift' not in path: p.wait_for_function('()=>document.body.dataset.page')
    return p
def dash(b,org,w=1280):
    i,m='c'*8+'-0000-4000-8000-'+org.zfill(12),f'sjef@{org}.no'
    USERS[i]=(i,m);sql(f"insert into auth.users values('{i}') on conflict do nothing;insert into company_members(user_id,org_no,email,verified,admin) values('{i}','{org}','{m}',true,true) on conflict do nothing")
    p=page(b,w,900,{'lpb_in':'"real"','lpb_org':json.dumps(org),'lj_sbb':json.dumps({'a':i,'r':'y','e':9e9,'u':{'id':i,'email':m,'anon':False}})},'/bedrift.html')
    p.click('#tabs button[data-t=s]');p.wait_for_selector('#apps .app, #apps .empty');return p
row=lambda org:json.loads(sql(f"select coalesce(json_agg(a),'[]') from applications a where org_no='{org}'")[1])
CV='Ola Test\nUtplassering hos Eksempel AS\nFødselsnr 010108 12345, tlf 412 34 567\n<img src=x onerror=alert(1)>'
PROF={'fylke':'03','prog':'ELELE1','vg2':'ELELE2','fag':['ELELE3'],'int':[],'navn':'Ola Test','epost':'ola@example.org','tlf':'41234567','cv':CV}
try:
    subprocess.run(SU+[BIN+'/initdb','-D',T+'/d','-A','trust','--locale=C.UTF-8','-E','UTF8'],check=True,capture_output=True)
    subprocess.run(SU+[BIN+'/pg_ctl','-D',T+'/d','-w','-l',T+'/log','-o',f"-k {T} -p 5499 -c listen_addresses=''",'start'],check=True,capture_output=True)
    # det Supabase har fra før, med de samme romslige standardrettighetene
    rc,o=sql("""create role anon;create role authenticated;create schema auth;create table auth.users(id uuid primary key);
      create function auth.jwt() returns jsonb language sql stable as $$select coalesce(nullif(current_setting('request.jwt.claims',true),''),'{}')::jsonb$$;
      create function auth.uid() returns uuid language sql stable as $$select (auth.jwt()->>'sub')::uuid$$;
      grant usage on schema public,auth to anon,authenticated;alter default privileges in schema public grant all on tables to anon,authenticated;""");assert rc==0,o
    S=open(ROOT+'/kilde/schema.sql',encoding='utf8').read();rc,o=sql(S);assert rc==0,o
    ck('schema.sql sier ALL OK',o.split('\n')[-1]=='ALL OK' and 'MISSING' not in o,o)
    v5=S[S.index('-- v5'):];rc,o=sql(v5);ck('v5 kan kjøres to ganger',rc==0 and o.endswith('ALL OK'),o)
    for r in EL: sql(f"insert into companies(org_no,name,fylke) values('{r[0]}',{lit(r[1])},'03')")
    with sync_playwright() as pw:
        b=pw.chromium.launch();p=page(b,390,844,{'lpe_profil':json.dumps(PROF)})
        # karakterer skrives i profilen
        p.evaluate("()=>{show('profil');pn_cv.open=true}");p.fill('#p_kar','Norsk 4\nProgramfag 5')
        if SHOTS: p.locator('#pn_cv').screenshot(path=SHOTS+'/profil.png')
        def letter(org):
            p.evaluate("no=>show('bedrift/'+no)",org);p.click('#d_write');p.wait_for_function("()=>d_letter.value.length>50")
        def sent(org): p.wait_for_function("no=>CLOUD.isSent(no)&&(S.get('cloud',{})||{})[no]",arg=org)
        # 1: ingenting krysset av = ingenting delt
        letter(A);ck('ikke krysset av på forhånd',p.locator('[data-share]').count()==2 and p.locator('[data-share]:checked').count()==0)
        ck('forklaring med bedriftens navn','Bare' in p.inner_text('.share') and EL[0][1][:3].lower() in p.inner_text('.share').lower(),p.inner_text('.share'))
        if SHOTS: p.locator('#d_lcard').screenshot(path=SHOTS+'/soknad.png')
        p.click('#d_send');sent(A);r=row(A);ck('søknaden kom fram uten CV',len(r)==1 and r[0]['cv'] is None and r[0]['grades'] is None and r[0]['letter'],r)
        # 2: krysset av før sending, og eleven har ringt først
        p.evaluate("no=>setST(no,{s:'ringt',d:today()})",B);letter(B);ck('krysset følger ikke med til neste bedrift',p.locator('[data-share]:checked').count()==0)
        p.check('[data-share=dcv]');p.check('[data-share=dkar]');p.click('#d_send');sent(B);r=row(B)
        ck('delt med bedrift B',len(r)==1 and 'Utplassering' in (r[0]['cv'] or '') and r[0]['grades']=='Norsk 4\nProgramfag 5',r)
        ck('fødselsnummer er tatt bort, telefon ikke','12345' not in r[0]['cv'] and '[fjernet]' in r[0]['cv'] and '412 34 567' in r[0]['cv'],r[0]['cv'])
        ck('A er fortsatt uten',row(A)[0]['cv'] is None)
        # dashbordet
        for org in(A,B):
            for w in(390,1280):
                d=dash(b,org,w);ck(f'{org} én søker',d.locator('.app').count()==1);d.click('.app>button')
                if org==A: ck('sier fra når ingenting er delt','ikke delt CV' in d.inner_text('.app .body') and d.locator('.att').count()==0)
                else:
                    ck('CV og karakterer er lukket først',d.locator('.att details').count()==2 and d.locator('.att details[open]').count()==0)
                    d.click('.att summary >> nth=0');d.click('.att summary >> nth=1');t=d.inner_text('.att')
                    ck('dashbordet viser begge','Utplassering' in t and 'Programfag 5' in t,t);ck('HTML vises som tekst','<img' in t and d.locator('.att img').count()==0)
                    if SHOTS: d.locator('.app').screenshot(path=f'{SHOTS}/dashbord-{w}.png')
                x=d.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]");ck('bredde',x[0]<=x[1],x);d.context.close()
        ck('status fra bedriften ble lagret',row(B)[0]['status']=='lest',row(B)[0]['status'])
        # 3: angre og dele etterpå
        toast=lambda s:p.wait_for_function("s=>toast_.includes(s)".replace('toast_',"document.getElementById('toast').textContent"),arg=s)
        letter_open=lambda org:(p.evaluate("no=>show('bedrift/'+no)",org),p.wait_for_selector('[data-share]'))
        letter_open(B);p.uncheck('[data-share=dcv]');toast('ser det ikke lenger');r=row(B)[0];ck('CV fjernet, karakterer står',r['cv'] is None and r['grades'],r)
        letter_open(A);p.check('[data-share=dkar]');toast('kan se det nå');r=row(A)[0];ck('karakterer delt etterpå',r['grades'] and r['cv'] is None,r)
        OFF.add('/applications');p.click('[data-share=dcv]');toast('Fikk ikke endret');ck('krysset går tilbake ved feil',not p.is_checked('[data-share=dcv]') and not p.evaluate("no=>ST[no].dcv",A));OFF.clear()
        # 4: én og én
        p.evaluate("no=>{PICK=[no];savePick();show('send')}",C);p.click('#s_one');p.check('.modal [data-share=dkar]')
        if SHOTS: p.locator('.modal .card').screenshot(path=SHOTS+'/en-og-en.png')
        p.evaluate("()=>{o_mail.value='test@example.org'}");p.click('#o_go');sent(C);r=row(C)[0];ck('én og én deler bare karakterer',r['grades'] and r['cv'] is None,r);p.evaluate("()=>document.querySelectorAll('.modal').forEach(m=>m.remove())")
        # 5: databasen: andre slipper ikke til
        me=p.evaluate("()=>JSON.parse(localStorage.lj_sb).u.id");x='d'*8+'-0000-4000-8000-000000000001';sql(f"insert into auth.users values('{x}')")
        ck('en annen elev ser ingenting',sql('select count(*) from applications',x)[1]=='0');ck('en annen elev kan ikke endre',sql("with u as (update applications set cv='x' returning 1) select count(*) from u",x)[1]=='0')
        ck('en annen elev kan ikke slette',sql("with u as (delete from applications returning 1) select count(*) from u",x)[1]=='0')
        ci='c'*8+'-0000-4000-8000-'+B.zfill(12);ck('bedrift B ser bare sin egen',sql('select string_agg(org_no,\',\') from applications',ci,'x@y.no')[1]==B)
        ck('bedriften kan ikke endre CV',sql("with u as (update applications set cv='x' returning 1) select count(*) from u",ci,'x@y.no')[1]=='0')
        rc,o=sql("update applications set status='ansatt'",me);ck('eleven kan ikke sette status',rc!=0 and 'permission denied' in o,o)
        rc,o=sql(f"update applications set cv=repeat('x',10001) where student_id='{me}'",me);ck('for stor CV avvises',rc!=0 and 'applications_shared_size' in o,o)
        # 6: slett alt, først uten nett
        def wipe(): p.evaluate("()=>show('innstillinger')");p.evaluate("()=>$('reset').click()");p.click('#cm_ok')
        OFF.add('delete_me');wipe();toast('Fikk ikke slettet');ck('ingenting er borte når sletting feiler',len(row(B))==1 and p.evaluate("()=>!!localStorage.lpe_profil&&!!localStorage.lj_sb"));OFF.clear()
        wipe();toast('Alt er slettet');ck('alt er slettet hos oss',sql(f"select count(*) from applications where student_id='{me}'")[1]=='0');p.wait_for_timeout(1000)
        ck('alt er slettet på enheten',p.evaluate("()=>!localStorage.lj_sb&&!/Programfag/.test(JSON.stringify(localStorage))"));p.context.close()
        # eksempelet i dashbordet viser det samme
        d=page(b,390,844,{},'/bedrift.html');d.click('#l_demo');d.click('#tabs button[data-t=s]');d.click('.app>button >> nth=0');d.click('.att summary >> nth=1');ck('eksempelet','Programfag 5' in d.inner_text('.att'));d.context.close()
        b.close()
finally:
    subprocess.run(SU+[BIN+'/pg_ctl','-D',T+'/d','-m','immediate','stop'],capture_output=True);shutil.rmtree(T,ignore_errors=True)
print('sjekker:',n,'feil:',len(fails));print('\n'.join(fails) or 'ALT OK');sys.exit(bool(fails))
