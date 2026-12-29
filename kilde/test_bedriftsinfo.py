#!/usr/bin/env python3
"""Fra bedriften lagrer profilen i dashbordet til eleven ser den i appen. Kjør: python3 kilde/test_bedriftsinfo.py [mappe for skjermbilder]
Kjører den bygde siden som laerlingjakt.no i nettleseren, med en liten etterligning av Supabase. Ingenting sendes ut.
LJ_PGRST=http://127.0.0.1:3000 sender company_profiles til en lokal PostgREST med schema.sql i stedet."""
import json, os, sys, time, urllib.request, urllib.error, mimetypes
from datetime import date, timedelta
from urllib.parse import urlparse, unquote
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));SHOTS=sys.argv[1] if len(sys.argv)>1 else '';PG=os.environ.get('LJ_PGRST')
D=json.load(open(f'{ROOT}/data/f03.json',encoding='utf8'));EL=[r for r in D['co'] if 'ELELE3' in r[2]];FN={k:v[0] for k,v in D['fag'].items()}
DB={};fails=[];n=0
day=lambda k:(date.today()+timedelta(k)).isoformat()
no=lambda s:'.'.join(str(int(x)) for x in reversed(s.split('-')))
def ck(name,ok,info=''):
    global n;n+=1
    if not ok: fails.append(f'{name} {info}'[:300])
def rest(method,url,body,auth):
    u=urlparse(url)
    if PG:
        rq=urllib.request.Request(PG+u.path.replace('/rest/v1','')+('?'+u.query if u.query else ''),method=method,data=body,headers={'Content-Type':'application/json','Prefer':'resolution=merge-duplicates,return=minimal'})
        if auth and method!='GET': rq.add_header('Authorization',os.environ['LJ_JWT'])
        try:
            with urllib.request.urlopen(rq) as r: return r.status,r.read().decode()
        except urllib.error.HTTPError as e: return e.code,e.read().decode()
    if method=='POST': b=json.loads(body);DB[b['org_no']]=b;return 201,''
    q=unquote(u.query);return 200,json.dumps([p for k,p in sorted(DB.items()) if 'org_no=eq.' not in q or 'org_no=eq.'+k in q])
def handler(org,name):
    def h(rt):
        r=rt.request;u=urlparse(r.url)
        if u.hostname=='laerlingjakt.no':
            f=ROOT+(u.path if u.path!='/' else '/index.html')
            return rt.fulfill(path=f,content_type=mimetypes.guess_type(f)[0] or 'text/plain') if os.path.isfile(f) else rt.fulfill(status=404)
        if not u.hostname.endswith('supabase.co'): return rt.abort()
        J=lambda x,s=200:rt.fulfill(status=s,content_type='application/json',body=x if isinstance(x,str) else json.dumps(x),headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'})
        if r.method=='OPTIONS': return J('')
        if 'company_profiles' in u.path: s,b=rest(r.method,r.url,r.post_data_buffer,r.headers.get('authorization'));return J(b,s)
        if 'my_companies' in u.path: return J([{'org_no':org,'name':name,'fylke':'03','verified':True}])
        if 'company_stats' in u.path: return J({'views':0,'contacts':0,'prev_apps':0})
        if '/auth/' in u.path: return J({'access_token':'x','refresh_token':'y','expires_in':3600,'user':{'id':'u','is_anonymous':True}})
        return J([])
    return h
def page(b,w,h,ls,org='',name='',path='/'):
    cx=b.new_context(viewport={'width':w,'height':h},service_workers='block',device_scale_factor=2 if SHOTS else 1);cx.route('**/*',handler(org,name))
    cx.add_init_script('if(!localStorage.getItem("t")){const l='+json.dumps(ls)+';for(const k in l)localStorage.setItem(k,l[k]);localStorage.setItem("t","1")}')
    p=cx.new_page();p.set_default_timeout(6000);p.on('pageerror',lambda e:ck('JavaScript-feil',False,str(e)));p.goto('https://laerlingjakt.no'+path)
    if 'bedrift.html' not in path: p.wait_for_function('()=>document.body.dataset.page')
    return p
def save(b,row,**k):
    """Lagrer gjennom selve dashbordet."""
    p=page(b,1280,900,{'lpb_in':'"real"','lpb_org':json.dumps(row[0]),'lj_sbb':json.dumps({'a':'x','r':'y','e':9e9,'u':{'id':'u','email':'a@b.no','anon':False}})},row[0],row[1],'/bedrift.html')
    p.click('#tabs button[data-t=p]');p.is_checked('#p_open')==k['open'] or p.click('#pf .tg');p.fill('#p_n',str(k.get('n',0)));p.fill('#p_dl',k.get('dl',''));p.fill('#p_desc',k.get('desc',''));p.fill('#p_mail',k.get('mail',''));p.fill('#p_tlf',k.get('tlf',''))
    p.evaluate("f=>{document.querySelectorAll('#p_fag input').forEach(x=>x.checked=f.includes(x.value));drawPrev()}",k['fag'])
    t=p.inner_text('#prev');p.click('#p_save');p.wait_for_function("()=>/lagre/.test(document.getElementById('toast').textContent)");ck('lagret '+row[1],p.inner_text('#toast')=='Profilen er lagret',p.inner_text('#toast'))
    if SHOTS and k.get('shot'): p.screenshot(path=SHOTS+'/dashbord.png',full_page=True)
    p.context.close();return t
EPROF={'lpe_profil':json.dumps({'fylke':'03','prog':'ELELE1','vg2':'ELELE2','fag':['ELELE3'],'int':[],'navn':'Ola Test'})}
with sync_playwright() as pw:
    b=pw.chromium.launch()
    p=page(b,390,844,EPROF);p.evaluate("()=>show('treff')");before=p.evaluate("()=>cur.map(x=>x.c.no)");low=before[60:];p.context.close()
    row=lambda o:next(r for r in EL if str(r[0])==o)
    R=[row(o) for o in low[:3]];auto=next(r for r in EL if str(r[0]) in low[3:] and len(r[2])>1)
    other=next(f for f in auto[2] if f!='ELELE3')
    long='Vi er en elektrobedrift i Oslo med 40 ansatte. '*9
    pv=save(b,R[0],open=True,n=2,dl=day(40),desc=long.strip(),mail='laerling@firma-a.no',tlf='22 33 44 55',fag=[FN['ELELE3']],shot=True)
    ck('forhåndsvisning viser kontakt','laerling@firma-a.no' in pv and '22 33 44 55' in pv and 'Tar inn lærlinger nå' in pv,pv)
    pv=save(b,R[1],open=True,n=1,dl=day(-3),desc='Fristen er ute. <img src=x onerror=alert(1)>',fag=[FN['ELELE3']])
    ck('forhåndsvisning etter fristen','Tar ikke inn' in pv,pv)
    save(b,R[2],open=False,desc='Vi tar ikke inn nå.',mail='jobb@firma-c.no',fag=[FN['ELELE3']])
    save(b,auto,open=True,n=0,desc='',fag=[FN[other]])
    for w,h in((360,780),(1280,900)):
        t=f'{w}px';p=page(b,w,h,EPROF);p.wait_for_function("()=>CLOUD.prof('%s')"%R[0][0]);p.evaluate("()=>show('treff')")
        ids=p.evaluate("()=>cur.map(x=>x.c.no)")
        ck(t+' bedriften som tar inn, er øverst',ids[0]==R[0][0],ids[:3]);ck(t+' ingen forsvinner, og de andre rykker ikke opp',sorted(ids)==sorted(before) and ids.index(R[1][0])>9 and ids.index(R[2][0])>9)
        ck(t+' bare én har merket',p.locator('#list .pill.open').count()==1);ck(t+' merket på kortet','Tar inn lærlinger nå' in p.inner_text('#list .co >> nth=0'))
        if SHOTS: p.screenshot(path=f'{SHOTS}/liste-{w}.png')
        p.select_option('#f_sort','navn') if p.is_visible('#f_sort') else p.evaluate("()=>{f_sort.value='navn';render(true)}")
        nm=p.evaluate("()=>cur.map(x=>x.c.name)");ck(t+' andre sorteringer er urørt',nm==p.evaluate("()=>cur.map(x=>x.c.name).sort((a,b)=>a.localeCompare(b,'no'))"));p.evaluate("()=>{f_sort.value='score';render(true)}")
        p.click('#list .co >> nth=0');f=p.inner_text('.facts')
        ck(t+' fakta',all(x in f for x in('Tar inn lærlinger nå','2 plasser','Søknadsfrist '+no(day(40)))),f)
        ck(t+' teksten er kortet ned',p.is_visible('#d_more') and p.evaluate("()=>d_desc.clientHeight<100"))
        if SHOTS: p.screenshot(path=f'{SHOTS}/bedrift-{w}.png')
        p.click('#d_more');ck(t+' vis mer',p.is_hidden('#d_more') and p.evaluate("()=>d_desc.scrollHeight<=d_desc.clientHeight+2") and p.inner_text('#d_desc')==long.strip())
        h_=p.eval_on_selector_all('.cacts a','e=>e.map(x=>x.href)');ck(t+' kontakt','mailto:laerling@firma-a.no' in h_ and 'tel:22334455' in h_,h_)
        ck(t+' søknaden går til bedriftens adresse',p.evaluate("no=>mailOf(CBY[no])",R[0][0])=='laerling@firma-a.no')
        o=p.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]");ck(t+' bredde',o[0]<=o[1],o)
        p.evaluate("no=>show('bedrift/'+no)",R[1][0]);ck(t+' fristen ute: ikke merke',p.locator('.facts .open').count()==0 and 'frist' not in p.inner_text('.facts'));ck(t+' HTML vises som tekst','<img' in p.inner_text('#d_desc') and p.locator('#d_desc img').count()==0)
        p.evaluate("no=>show('bedrift/'+no)",R[2][0]);ck(t+' tar ikke inn, men beskrivelse vises',p.locator('.facts .open').count()==0 and p.inner_text('#d_desc')=='Vi tar ikke inn nå.' and p.is_hidden('#d_more'))
        p.evaluate("no=>show('bedrift/'+no)",auto[0]);f=p.inner_text('.facts');ck(t+' annet fag sies tydelig',f'Tar inn lærlinger i {FN[other][0].lower()+FN[other][1:]}' in f,f)
        p.evaluate("no=>{PICK=[no];savePick();show('send')}",R[0][0]);ck(t+' kilde for e-post','Oppgitt av bedriften' in p.inner_text('#s_rows'),p.inner_text('#s_rows'))
        p.evaluate("no=>{setST(no,{s:'sendt',d:today()});show('treff')}",R[0][0]);ck(t+' ikke øverst etter at eleven har søkt',p.evaluate("()=>cur[0].c.no")!=R[0][0]);p.context.close()
        # rett inn på bedriftssiden fra en lenke
        p=page(b,w,h,EPROF,path='/#bedrift/'+R[0][0]);p.wait_for_selector('#d_desc');ck(t+' delt lenke',p.input_value('#d_mail')=='laerling@firma-a.no');p.context.close()
    for l in('en','pl','uk','ru','ar','fa','so'):
        for w in(360,1280):
            p=page(b,w,800,EPROF,path=f'/?lang={l}#bedrift/{R[0][0]}');p.wait_for_selector('#d_desc');f=p.inner_text('.facts')+p.inner_text('#d_more')
            ck(f'{l} {w} oversatt',not any(x in f for x in('Tar inn','frist','Vis mer','{')) and no(day(40)) in f,f);o=p.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]");ck(f'{l} {w} bredde',o[0]<=o[1],o)
            miss=p.evaluate("()=>[...MISSING]");ck(f'{l} alle tekster finnes',not miss,miss)
            if SHOTS and l in('en','ar') and w==360: p.screenshot(path=f'{SHOTS}/bedrift-{l}.png')
            p.context.close()
    b.close()
print('sjekker:',n,'feil:',len(fails));print('\n'.join(fails) or 'ALT OK');sys.exit(bool(fails))
