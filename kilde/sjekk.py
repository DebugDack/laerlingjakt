#!/usr/bin/env python3
"""Nattlig feilsjekk for Lærlingjakt. Kjør fra repo-roten: python3 kilde/sjekk.py
Starter en lokal server for repoet og tester elevappen og bedriftssiden i Chromium.
Skriver JSON med {"ok": bool, "fails": [...], "errors": [...], "checks": n} til stdout."""
import subprocess, time, json, sys, os, urllib.parse
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
PORT=8799;BASE=f'http://127.0.0.1:{PORT}'
srv=subprocess.Popen([sys.executable,'-m','http.server',str(PORT),'--bind','127.0.0.1'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
R={};errs=[];fails=[]
def ck(name,cond,val=None):
    R[name]=val if val is not None else cond
    if not cond: fails.append(name)
try:
  with sync_playwright() as p:
    b=p.chromium.launch()
    # ---- elevappen ----
    for w,h,tag in [(1280,900,'app_pc'),(390,844,'app_mob')]:
      pg=b.new_page(viewport={'width':w,'height':h})
      pg.on('pageerror',lambda e,tag=tag:errs.append(tag+': '+str(e)))
      pg.on('console',lambda m,tag=tag:m.type=='error' and not any(x in m.text for x in ('fonts','TUNNEL','supabase','ERR_','Failed to load resource')) and errs.append(tag+': '+m.text))
      pg.goto(BASE+'/index.html#profil');pg.wait_for_timeout(1800)
      pg.evaluate("document.querySelectorAll('.modal').forEach(m=>m.remove())")
      ck(tag+'_data',pg.evaluate("typeof C!=='undefined'&&C.length>100"))
      pg.select_option('#p_prog','_');pg.wait_for_timeout(200)
      ck(tag+'_alle_fag',pg.evaluate("P.fag.length===Object.keys(FAG).length"))
      pg.select_option('#p_prog',index=2);pg.wait_for_timeout(200)
      ck(tag+'_autofag',pg.evaluate("P.fag.length")==1)
      pg.fill('#p_navn','Test Sjekk');pg.fill('#p_tlf','41234567')
      ck(tag+'_klar','Klar' in pg.inner_text('#meter'))
      pg.evaluate("show('treff')");pg.wait_for_timeout(600)
      ck(tag+'_treff',pg.evaluate("cur.length")>0)
      pg.evaluate("show('alle')");pg.wait_for_timeout(500)
      ck(tag+'_alle',pg.evaluate("document.getElementById('a_list').children.length")>0,pg.inner_text('#a_count'))
      no=pg.evaluate("cur[0].no");pg.evaluate(f"show('bedrift/{no}')");pg.wait_for_timeout(500)
      ck(tag+'_detalj',pg.evaluate("!document.getElementById('detalj').classList.contains('hidden')"))
      ck(tag+'_overflow',not pg.evaluate('document.documentElement.scrollWidth>innerWidth'))
      pg.close()
    # ---- bedriftssiden ----

    b=p.chromium.launch()
    for w,h,tag in [(1280,900,'pc'),(390,844,'mob'),(360,740,'s')]:
        ctx=b.new_context(viewport={'width':w,'height':h},accept_downloads=True);pg=ctx.new_page()
        pg.on('pageerror',lambda e:errs.append(tag+':'+str(e)))
        pg.on('console',lambda m:m.type=='error' and 'fonts' not in m.text and 'TUNNEL' not in m.text and errs.append(tag+':'+m.text))
        pg.goto(BASE+'/bedrift.html');pg.wait_for_timeout(250)
        pg.screenshot(path=f'/tmp/r_{tag}_login.png',full_page=True)
        pg.fill('#l_org','12');pg.click('#l_btn');ck(tag+'_short','9 siffer' in pg.inner_text('#l_msg') and 'err' in pg.get_attribute('#l_msg','class'))
        pg.fill('#l_org','912345678');pg.click('#l_btn');ck(tag+'_badsum','Sjekk' in pg.inner_text('#l_msg'),pg.inner_text('#l_msg'))
        pg.fill('#l_org','923609016');ck(tag+'_fmt',pg.input_value('#l_org')=='923 609 016',pg.input_value('#l_org'))
        pg.fill('#l_mail','x');pg.click('#l_btn');ck(tag+'_badmail','e-post' in pg.inner_text('#l_msg'))
        pg.fill('#l_mail','post@firma.no');pg.click('#l_btn');pg.wait_for_timeout(1500);ck(tag+'_ok',any(w in pg.inner_text('#l_msg') for w in ('kontakt','kode','fungerer ikke')),pg.inner_text('#l_msg'))
        pg.click('#l_demo');pg.wait_for_timeout(150)
        ck(tag+'_sub',pg.inner_text('#c_sub')=='Eksempelbedrift · Oslo')
        k=lambda:pg.eval_on_selector_all('.kpi .v','e=>e.map(x=>x.textContent)')
        R[tag+'_k']=k();pg.screenshot(path=f'/tmp/r_{tag}_dash.png',full_page=True)
        ck(tag+'_overflow_o',not pg.evaluate('document.documentElement.scrollWidth>innerWidth'))
        n0=int(pg.inner_text('#newn') or 0)
        # recent click opens applicant
        pg.click('#recent .row >> nth=0');pg.wait_for_timeout(150)
        ck(tag+'_recentopen',pg.locator('#t_s:not(.hidden) .app.open').count()==1)
        ck(tag+'_newdec',int(pg.inner_text('#newn') or 0)==n0-1 if n0 else True,[n0,pg.inner_text('#newn')])
        chip=lambda f:int(pg.inner_text(f'#sfilt button[data-f={f}] span'))
        ny0=chip('ny');lest0=chip('lest')
        # open a second new one if any
        pg.click('#sfilt button[data-f=ny]')
        if pg.locator('.app').count():
            pg.click('.app >> nth=0 >> button');pg.wait_for_timeout(80)
            ck(tag+'_chipupd',chip('ny')==ny0-1 and chip('lest')==lest0+1,[ny0,chip('ny'),lest0,chip('lest')])
        pg.click('#sfilt button[data-f=alle]')
        pg.click('.app >> nth=0 >> button');pg.select_option('.app.open select','intervju')
        href=pg.get_attribute('.app.open [data-mail]','href');ck(tag+'_mailiv','intervju' in urllib.parse.unquote(href) and pg.inner_text('.app.open [data-mail]')=='Inviter til intervju')
        h0=int(k()[3]);pg.select_option('.app.open select','ansatt');ck(tag+'_hire',int(k()[3])==h0+1,[h0,k()[3]])
        ck(tag+'_mailans','tilby deg' in urllib.parse.unquote(pg.get_attribute('.app.open [data-mail]','href')))
        pg.screenshot(path=f'/tmp/r_{tag}_sok.png')
        pg.fill('#s_q','zzzz');ck(tag+'_search0','passer søket' in pg.inner_text('#apps'))
        nm=pg.evaluate("APPS[3].name.split(' ')[0]");pg.fill('#s_q',nm.lower());ck(tag+'_search',pg.locator('.app').count()>=1 and all(nm in x for x in pg.eval_on_selector_all('.app .m b','e=>e.map(x=>x.textContent)')))
        ck(tag+'_scnt','av' in pg.inner_text('#s_cnt'),pg.inner_text('#s_cnt'))
        pg.fill('#s_q','')
        with pg.expect_download() as d: pg.click('#s_csv')
        fp=d.value.path();txt=open(fp,encoding='utf-8-sig').read();ck(tag+'_csv',txt.startswith('"Navn";"Fag"') and txt.count('\n')==34,txt[:60])
        pg.click('.att button >> nth=0') if pg.locator('.app.open').count() else None
        # profile
        pg.click('#tabs button[data-t=p]')
        ck(tag+'_clean',pg.is_hidden('#p_dirty'))
        pg.fill('#p_desc','Ny tekst');ck(tag+'_dirty',pg.is_visible('#p_dirty'))
        pg.fill('#p_dl','2026-01-01');ck(tag+'_dlw',pg.is_visible('#p_dlw'))
        pg.fill('#p_dl','2027-03-01')
        pg.click('#p_save');ck(tag+'_saved',pg.is_hidden('#p_dirty'))
        pg.locator('#p_fag input').evaluate_all('e=>e.forEach(x=>x.checked=false)');pg.click('#p_save');ck(tag+'_nofag','Velg minst' in pg.inner_text('#toast'))
        pg.locator('#p_fag input >> nth=0').check()
        pg.fill('#p_mail','feil');pg.click('#p_save');ck(tag+'_badpmail','e-post' in pg.inner_text('#toast'))
        pg.fill('#p_mail','post@eksempel.no');pg.click('#p_save')
        pg.screenshot(path=f'/tmp/r_{tag}_prof.png',full_page=True)
        ck(tag+'_overflow_p',not pg.evaluate('document.documentElement.scrollWidth>innerWidth'))
        pg.click('#tabs button[data-t=k]');pg.screenshot(path=f'/tmp/r_{tag}_plan.png',full_page=True)
        pg.reload();pg.wait_for_timeout(200);ck(tag+'_persist',pg.is_visible('#v_dash'))
        pg.click('#tabs button[data-t=p]');ck(tag+'_profpersist',pg.input_value('#p_desc')=='Ny tekst' and pg.is_hidden('#p_dirty'))
        pg.click('#period button[data-p=all]');R[tag+'_kall']=k();ck(tag+'_chartall',pg.locator('#chart rect').count()>8)
        pg.click('#d_reset');ck(tag+'_reset',pg.input_value('#p_desc').startswith('Vi er 40'))
        pg.click('#logout');ck(tag+'_out',pg.is_visible('#v_login'))
        ctx.close()
    ctx=b.new_context(viewport={'width':1280,'height':900},color_scheme='dark');pg=ctx.new_page();pg.goto(BASE+'/bedrift.html')
    pg.click('#l_demo');pg.wait_for_timeout(200);pg.screenshot(path='/tmp/r_dark.png');pg.click('#tabs button[data-t=s]');pg.click('.app >> nth=1 >> button');pg.screenshot(path='/tmp/r_dark_s.png')

finally:
  srv.terminate()
out={'ok':not fails and not errs,'checks':len(R),'fails':fails,'errors':errs[:20]}
print(json.dumps(out,ensure_ascii=False))
