#!/usr/bin/env python3
"""Går gjennom elevappen på hvert språk, på mobil og PC. Kjør: python3 kilde/test_sprak.py [mappe for skjermbilder]
LJ_LANG=pl kjører bare ett språk."""
import json, os, re, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
K=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(K);sys.path.insert(0,K)
import sprak
SHOTS=sys.argv[1] if len(sys.argv)>1 else ''
PORT=8940
NODES="""()=>{const o=[];const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);while(w.nextNode()){const n=w.currentNode,p=n.parentElement;
 if(!p||p.closest('script,style,svg,[lang=nb],textarea,.ptile b,#pv_int,#dd_int,.r .n,.r .m')||!n.data.trim())continue;if(p.closest('.hidden'))continue;o.push(n.data.trim().replace(/\\s+/g,' '))}
 document.querySelectorAll('[placeholder],[aria-label],[title]').forEach(e=>{if(!e.closest('.hidden'))for(const a of ['placeholder','aria-label','title'])if(e.getAttribute(a))o.push(e.getAttribute(a))});return o}"""
def run(c):
    from playwright.sync_api import sync_playwright
    fails=[];n=0;seen=set();d=json.load(open(f'{K}/lang/{c}.json',encoding='utf8'))
    one,many=sprak.keys();no={k for k in one+many if (d['s'][k] if isinstance(d['s'][k],str) else d['s'][k]['other'])!=k}
    def ck(name,ok,info=''):
        nonlocal n;n+=1
        if not ok: fails.append(f'{c}: {name} {info}'[:300])
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        for w,h in ((360,780),(1280,900)):
            cx=b.new_context(viewport={'width':w,'height':h},service_workers='block',device_scale_factor=2 if w==360 and SHOTS else 1);p=cx.new_page();p.set_default_timeout(6000);err=[]
            p.on('pageerror',lambda e:err.append(str(e)))
            tag=f'{w}px'
            def look(name,shot=True):
                p.wait_for_timeout(60)
                t=p.evaluate(NODES);seen.update(t)
                left=[x for x in t if x in no and x not in d['s'].values()]
                ck(f'{tag} {name}: norsk tekst igjen',not left,left[:5])
                ck(f'{tag} {name}: hull i teksten',not [x for x in t if re.search(r'\{\w+\}|undefined|\bnull\b|NaN',x)],[x for x in t if '{' in x][:3])
                o=p.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]");ck(f'{tag} {name}: sideveis rulling',o[0]<=o[1],o)
                cut=p.evaluate("()=>[...document.querySelectorAll('button,.btn,nav button')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+2&&!e.closest('.hidden,.chips,nav.tabs')).map(e=>e.textContent.trim().slice(0,40))")
                ck(f'{tag} {name}: avkuttet knapp',not cut,cut[:4])
                if SHOTS and shot: p.screenshot(path=f'{SHOTS}/{c}-{w}-{name}.png')
            p.goto(f'http://127.0.0.1:{PORT}/index.html');p.wait_for_function("()=>document.body.dataset.page")
            ck(f'{tag} starter på norsk',p.evaluate("()=>LC")=='no')
            p.click('#langbtn');p.click(f'.langs [data-l={c}]');p.wait_for_function(f"()=>typeof LC!=='undefined'&&LC==='{c}'&&document.body.dataset.page")
            ck(f'{tag} retning',p.evaluate("()=>document.documentElement.dir")==('rtl' if c in('ar','fa') else 'ltr'))
            look('start')
            p.click('.ptile[data-p=ELELE1]');look('fagvalg');p.click('.flist [data-f=ELELE3]');look('treff')
            p.click('#f_more');look('filter',False);p.click('#f_more')
            p.evaluate("()=>show('hjem')");look('hjem')
            p.click('#c_say');look('hva-sier-jeg');p.click('.modal [data-x]')
            p.evaluate("()=>askCall(callList().R.nos[0])");look('hvordan-gikk-det',False);p.click('.opts [data-i="4"]');look('hjem2',False)
            p.click('#strip');look('info')
            p.evaluate("()=>{show('profil');document.querySelectorAll('#profil details').forEach(d=>{if(!d.classList.contains('dd'))d.open=true})}");look('profil')
            p.click('#dd_fag>summary');look('fagmeny',False);p.keyboard.press('Escape');p.click('#dd_int>summary');look('interesser',False);p.keyboard.press('Escape')
            name={'uk':'Олена Ковальчук','ru':'Юлия Щукина','pl':'Łucja Żółć'}.get(c,'Amina Ali')
            p.fill('#p_navn',name);p.fill('#p_tlf','41234567');p.fill('#p_cv','kokk');p.click('#cvcheck');p.wait_for_timeout(150);look('cv',False)
            p.evaluate("()=>{PICK=C.filter(c=>c.fag.includes('ELELE3')).slice(0,3).map(c=>c.no);savePick()}")
            p.evaluate("()=>show('bedrift/'+PICK[0])");look('bedrift')
            p.click('#d_write');p.wait_for_timeout(200);p.evaluate("()=>document.querySelectorAll('#detalj details').forEach(d=>d.open=true)");look('soknad')
            L=p.input_value('#d_letter');ck(f'{tag} søknaden er på norsk',L.startswith('Søknad om læreplass i elektrikerfaget') and 'Med vennlig hilsen' in L,L[:60])
            p.click('#d_call');p.wait_for_timeout(100);look('manus');p.click('#d_iv');p.wait_for_timeout(100);look('intervju',False)
            ck(f'{tag} manus har norsk og oversettelse',p.evaluate("()=>document.querySelectorAll('.ai#d_prep .scriptno,.ai .scriptno').length")>=2)
            want={'uk':'Olena Kovalchuk','ru':'Yuliya Shchukina','pl':'Lucja Zólc'}.get(c,'Amina Ali')
            got=p.evaluate("()=>san(P.navn)");ck(f'{tag} navn i PDF',got==want,got)
            p.evaluate("()=>{P.navn='أمينة'}");ck(f'{tag} arabisk navn stoppes før PDF',p.evaluate("()=>badScript('')"));p.evaluate("n=>{P.navn=n}",name);ck(f'{tag} vanlig navn stoppes ikke',not p.evaluate("()=>badScript(document.getElementById('d_letter').value)"))
            p.evaluate("()=>show('send')");look('send');p.click('#s_one');p.wait_for_timeout(100);look('en-og-en',False);p.click('#o_stop')
            p.evaluate("""()=>{const n=C.slice(0,6).map(c=>c.no);['skal','sendt','ringt','intervju','ja','nei'].forEach((s,i)=>ST[n[i]]={s,d:'2026-01-01'});show('sok')}""");look('soknader')
            p.evaluate("()=>show('hjem')");look('hjem-neste',False)
            for s in('alle','innst','klasse'): p.evaluate(f"()=>show('{s}')");look(s,s=='innst')
            p.select_option('#k_kl','ELELE2');p.wait_for_timeout(200);look('klasse2',False)
            for m in(0,1,2,3,5,11,21,22,25,100):
                t=p.evaluate("m=>TN('{n} bedrift','{n} bedrifter',m)",m);ck(f'flertall {m}',t and '{' not in t,t)
            p.click('.iconbtn.set');p.click('#reset');look('slett',False);p.click('#cm_no')
            miss=[x for x in p.evaluate("()=>[...MISSING]") if x not in sprak.ONLY_ART];ck(f'{tag} oppslag uten oversettelse',not miss,miss[:6])
            ck(f'{tag} ingen JavaScript-feil',not err,err[:3])
            p.goto(f'http://127.0.0.1:{PORT}/personvern.html');p.wait_for_timeout(300)
            ck(f'{tag} personvern oversatt',p.inner_text('h1')==d['pv'][0]);o=p.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]");ck(f'{tag} personvern bredde',o[0]<=o[1],o)
            p.goto(f'http://127.0.0.1:{PORT}/index.html?lang=no');p.wait_for_function("()=>document.body.dataset.page");ck(f'{tag} tilbake til norsk',p.evaluate("()=>LC+location.search")=='no');cx.close()
        # språkfila mangler: appen skal fortsatt virke, på norsk
        cx=b.new_context(service_workers='block');p=cx.new_page();p.route('**/lang/*',lambda r:r.abort());p.goto(f'http://127.0.0.1:{PORT}/index.html?lang={c}');p.wait_for_timeout(1200)
        ck('uten språkfil: norsk forside',p.is_visible('.ptile') and p.inner_text('.hello')=='Finn læreplassen din' and p.evaluate("()=>document.documentElement.dir")=='ltr');b.close()
    words=re.compile(r'\b(og|ikke|søk|søknad|bedriften?|bedrifter|velg|din|ditt|hos|eller|du)\b',re.I)
    return c,n,fails,sorted(x for x in seen if words.search(x))
if __name__=='__main__':
    srv=subprocess.Popen([sys.executable,'-m','http.server',str(PORT),'--bind','127.0.0.1'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
    L=[os.environ['LJ_LANG']] if os.environ.get('LJ_LANG') else sprak.CODES
    try:
        with ProcessPoolExecutor(4) as ex: R=list(ex.map(run,L))
    finally: srv.terminate()
    bad=[f for r in R for f in r[2]]
    for r in R: print(r[0],'sjekker:',r[1],'feil:',len(r[2]),'| mulig norsk:',r[3][:12])
    print('\n'.join(bad) or 'ALT OK');sys.exit(bool(bad))
