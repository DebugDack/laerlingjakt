import json, os, subprocess, sys, tempfile, traceback, time
from playwright.sync_api import sync_playwright

COMMAND, SHELL_DIR, RUNTIME_DIR, WORK_DIR = "/usr/local/bin/frame-emulator", "/opt/frame-emulator/sets/d47d62d241862acf081c6769fcce8eb6795322cb36d3fe5f43b36b043192f429/shell", "/opt/frame-emulator/sets/d47d62d241862acf081c6769fcce8eb6795322cb36d3fe5f43b36b043192f429/runtime", "/opt/frame-emulator/run"
SOURCE = sys.argv[1]
SHOTS = sys.argv[2] if len(sys.argv) > 2 else ""
os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
for n in ("NODE_OPTIONS", "NODE_PATH", "NODE_COMPILE_CACHE", "PLAYWRIGHT_NODEJS_PATH"): os.environ.pop(n, None)
os.environ["WS_NO_BUFFER_UTIL"] = os.environ["WS_NO_UTF_8_VALIDATE"] = "1"
out = tempfile.mkdtemp(prefix="test-", dir=WORK_DIR)

RESULTS = []
WELCOME = []
def check(name, cond, info=""):
    RESULTS.append((name, bool(cond), str(info)[:200]))

ITER = [
    {"prog": "ELELE1", "vg2": "ELELE2", "fag": "ELELE3", "navn": "Ola Nordmann", "post": "0580", "tlf": "41234567", "epost": "ola@example.no", "int": 0, "q": "elektro"},
    {"prog": "RMRMF1", "vg2": "", "fag": None, "navn": "Kari Hansen", "post": "0150", "tlf": "", "epost": "kari@example.no", "int": 7, "q": "restaurant"},
    {"prog": "HSHSF1", "vg2": "", "fag": None, "navn": "Ali Ahmed", "post": "0960", "tlf": "90000000", "epost": "", "int": 8, "q": "omsorg"},
]

serve = subprocess.Popen([COMMAND, "serve", os.path.abspath(SOURCE), "--shell-dir", SHELL_DIR, "--runtime-dir", RUNTIME_DIR], stdout=subprocess.PIPE, text=True)
try:
    ready = json.loads(serve.stdout.readline())
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(ready["cdp"])
        ctx = browser.contexts[0]
        errors = []
        IGN = ("Content-Security-Policy", "ERR_TUNNEL", "fonts.g", "cdnjs", "ERR_FAILED", "net::", "Failed to load resource")
        def fresh_page():
            p = ctx.new_page()
            p.on("console", lambda m: m.type == "error" and not any(s in m.text for s in IGN) and errors.append(m.text[:300]))
            p.on("pageerror", lambda e: errors.append("uncaught: " + str(e)[:400]))
            return p
        page = fresh_page()

        def load():
            page.goto(ready["shellUrl"])
            page.wait_for_function("() => (window.__frameEmulator?.diag()?.marks ?? []).some(m => m.ev === 'ready')", timeout=20000)
            page.wait_for_timeout(800)
            fr = next(f for f in page.frames if f.url.startswith(ready["contentOrigin"] + "/_f/"))
            w = fr.evaluate("() => !!document.querySelector('.welcome')")
            WELCOME.append(w)
            if w:
                fr.click("#wl_go")
            return fr

        def shot(fr, name):
            if SHOTS:
                page.screenshot(path=f"{out}/{name}.png")

        F = load()
        ev = F.evaluate
        for it, cfg in enumerate(ITER, 1):
            try:
                tag = f"[{it}]"
                if it > 1:
                    page.close(); page = fresh_page(); F = load(); ev = F.evaluate
                ev("() => { Object.keys(localStorage).filter(k=>k.startsWith('lpe_')).forEach(k=>localStorage.removeItem(k)); }")
                F = load(); ev = F.evaluate
                # ---------- PROFIL ----------
                check(f"{tag} velkomstskjerm vises første gang", WELCOME[-1])
                F = load(); ev = F.evaluate
                check(f"{tag} velkomstskjerm vises ikke igjen", not WELCOME[-1])
                ev("() => showWelcome()")
                check(f"{tag} intro kan åpnes fra innstillinger", ev("() => !!document.querySelector('.welcome #wl_go')"))
                F.click(".welcome #wl_go")
                check(f"{tag} intro lukkes", ev("() => !document.querySelector('.welcome')"))
                check(f"{tag} starter på Hjem", ev("() => !document.getElementById('hjem').classList.contains('hidden')"))
                check(f"{tag} programfliser vises", ev("() => document.querySelectorAll('#h_top .ptile').length") == 10)
                F.click(f"#h_top .ptile[data-p='{cfg['prog']}']")
                nf = ev("() => document.querySelectorAll('#h_top .flist [data-f]').length")
                check(f"{tag} fagliste for programmet", nf >= 1, nf)
                F.click("#h_back")
                check(f"{tag} tilbake til programmer", ev("() => document.querySelectorAll('#h_top .ptile').length") == 10)
                F.click(f"#h_top .ptile[data-p='{cfg['prog']}']")
                F.click("#h_top .flist [data-f] >> nth=0")
                check(f"{tag} valg av fag åpner treff", ev("() => !document.getElementById('treff').classList.contains('hidden') && cur.length>0 && P.fag.length===1"))
                ev("() => show('hjem')")
                check(f"{tag} hjem viser status og beste treff", ev("() => !document.getElementById('h_main').classList.contains('hidden') && document.querySelectorAll('#h_best .hcard').length>0 && document.querySelectorAll('#h_quick .qtile').length===4"))
                F.click("#h_best .hcard >> nth=0")
                check(f"{tag} kort på hjem åpner bedrift", ev("() => !document.getElementById('detalj').classList.contains('hidden')"))
                ev("() => show('profil')")
                F.select_option("#p_prog", cfg["prog"])
                ev("() => document.querySelectorAll('#profil details.fold').forEach(d=>d.open=true)")
                if cfg["vg2"]:
                    F.select_option("#p_vg2", cfg["vg2"])
                auto = ev("() => P.fag.slice()")
                check(f"{tag} fag auto-valgt etter program", len(auto) == 1, auto)
                F.click("#dd_fag > summary")
                check(f"{tag} fagmeny åpner", ev("() => document.getElementById('dd_fag').open"))
                n_all = ev("() => document.querySelectorAll('#p_fag input[data-f]').length")
                F.fill("#fagq", "fag")
                n_f = ev("() => document.querySelectorAll('#p_fag input[data-f]').length")
                check(f"{tag} søk i fagmeny filtrerer", 0 < n_f <= n_all, (n_all, n_f))
                check(f"{tag} fokus beholdes i fagsøk", ev("() => document.activeElement && document.activeElement.id==='fagq'"))
                F.fill("#fagq", "")
                if cfg["fag"]:
                    if cfg["fag"] not in auto:
                        F.check(f"#p_fag input[data-f='{cfg['fag']}']")
                else:
                    second = ev("() => [...document.querySelectorAll('#p_fag input[data-f]')].map(i=>i.dataset.f).find(f=>!P.fag.includes(f))")
                    if second:
                        F.check(f"#p_fag input[data-f='{second}']")
                check(f"{tag} fag lagt til", len(ev("() => P.fag")) >= 1, ev("() => P.fag"))
                F.check("#allfag")
                check(f"{tag} kryssløp viser alle fag", ev("() => document.querySelectorAll('#p_fag input[data-f]').length") == ev("() => Object.keys(FAG).length"))
                F.uncheck("#allfag")
                F.click("h2")  # klikk utenfor lukker
                check(f"{tag} fagmeny lukkes ved klikk utenfor", not ev("() => document.getElementById('dd_fag').open"))
                F.click("#dd_int > summary")
                F.click(f"#p_int label >> nth={cfg['int']}")
                F.click("h2")
                check(f"{tag} interesse lagret", len(ev("() => P.int")) == 1)
                F.fill("#p_navn", cfg["navn"]); F.fill("#p_post", cfg["post"] + "x"); F.fill("#p_tlf", cfg["tlf"]); F.fill("#p_epost", cfg["epost"])
                check(f"{tag} postnummer bare tall", ev("() => document.getElementById('p_post').value") == cfg["post"])
                F.click("details.fold > summary >> nth=0")
                F.fill("#p_erf", "To uker utplassering, jobbet i butikk og på lager.")
                F.fill("#p_fravaer", "2")
                F.click("details.fold > summary >> nth=1")
                F.fill("#p_cv", "CV\nNavn: " + cfg["navn"] + "\nErfaring: kundeservice i butikk, sveis-kurs, data")
                check(f"{tag} CV-nøkkelord vises", ev("() => document.querySelectorAll('#cvkw .tag').length") >= 1)
                check(f"{tag} CV-boks oppdatert", "CV-tekst" in ev("() => document.getElementById('cvbox').textContent"))
                check(f"{tag} profilmåler oppdateres", int(ev("() => parseInt(document.querySelector('#meter .pct').textContent)")) >= 70, ev("() => document.getElementById('meter').textContent"))
                stored = ev("() => JSON.parse(localStorage.getItem('lpe_profil'))")
                check(f"{tag} profil lagret i localStorage", stored.get("navn") == cfg["navn"] and stored.get("prog") == cfg["prog"] and stored.get("fag"), stored.get("fag"))
                # CV-sjekk (mal)
                F.click("#cvcheck"); page.wait_for_timeout(300)
                check(f"{tag} profilpanel viser sammendrag", ev("() => document.getElementById('pv_om').textContent") == cfg["navn"])
                check(f"{tag} CV-sjekk gir svar", len(ev("() => document.getElementById('cvout').textContent")) > 40)
                # bilde: lag et bilde i nettleseren og last opp
                ev("""async () => { const c=document.createElement('canvas'); c.width=300;c.height=400; const g=c.getContext('2d'); g.fillStyle='#4a90d9'; g.fillRect(0,0,300,400);
                   const b=await new Promise(r=>c.toBlob(r,'image/png')); const dt=new DataTransfer(); dt.items.add(new File([b],'meg.png',{type:'image/png'}));
                   const i=document.getElementById('photofile'); i.files=dt.files; i.dispatchEvent(new Event('change')); }""")
                page.wait_for_timeout(500)
                check(f"{tag} bilde lastet opp og vist", ev("() => !!localStorage.getItem('lpe_photo') && !document.getElementById('photoimg').classList.contains('hidden')"))
                # tekstfil som CV
                ev("""() => { const dt=new DataTransfer(); dt.items.add(new File(['Min CV\\nErfaring: kokk og servering på kafé'],'cv.txt',{type:'text/plain'}));
                   const i=document.getElementById('cvfile'); i.files=dt.files; i.dispatchEvent(new Event('change')); }""")
                page.wait_for_timeout(500)
                check(f"{tag} CV fra tekstfil lest inn", ev("() => P.cvName==='cv.txt' && P.cv.includes('kokk')"))
                # reload: profil beholdes
                F = load(); ev = F.evaluate
                check(f"{tag} etter omlasting: åpner Hjem med hilsen", ev("() => !document.getElementById('hjem').classList.contains('hidden')") and cfg["navn"].split()[0] in ev("() => document.querySelector('.hello').textContent"))
                check(f"{tag} etter omlasting: profil beholdt", ev("() => P.navn") == cfg["navn"] and ev("() => document.getElementById('p_navn').value") == cfg["navn"])
                check(f"{tag} etter omlasting: bilde beholdt", ev("() => !!PHOTO"))
                # ---------- TREFF ----------
                ev("() => show('treff')")
                n = ev("() => cur.length")
                check(f"{tag} treff funnet", n > 0, n)
                check(f"{tag} kort vist", ev("() => document.querySelectorAll('#list .co').length") == min(n, 40))
                top = ev("() => cur[0] && cur[0].s")
                check(f"{tag} beste match har poeng", top and top > 40, top)
                check(f"{tag} sortert etter match", ev("() => cur.every((x,i)=>i===0||cur[i-1].s>=x.s)"))
                check(f"{tag} fristen vises", "dager" in ev("() => document.getElementById('strip').textContent") or "dag" in ev("() => document.getElementById('strip').textContent"))
                if n > 40:
                    F.click("#more"); check(f"{tag} vis flere", ev("() => document.querySelectorAll('#list .co').length") == min(n, 80))
                check(f"{tag} filter er skjult som standard", ev("() => document.getElementById('morebox').classList.contains('hidden')"))
                F.click("#f_more")
                F.select_option("#f_fag", "P"); nP = ev("() => cur.length")
                F.select_option("#f_fag", "*"); nA = ev("() => cur.length")
                check(f"{tag} fagfilter: mine <= program <= alle", n <= nP <= nA and nA == ev("() => C.length"), (n, nP, nA))
                F.select_option("#f_fag", "")
                check(f"{tag} filterpanel åpner", ev("() => !document.getElementById('morebox').classList.contains('hidden')"))
                for typ in ["mail", "laer", "liten", "stor", "nett"]:
                    F.select_option("#f_type", typ)
                    ok = ev("""(t) => cur.every(x => t==='mail'?!!x.c.mail : t==='laer'?x.c.laerN>0 : t==='liten'?(x.c.emp&&x.c.emp<30) : t==='stor'?x.c.emp>=100 : !!x.c.web)""", typ)
                    check(f"{tag} typefilter {typ} korrekt", ok, ev("() => cur.length"))
                F.select_option("#f_type", "")
                F.select_option("#f_kontor", "_none")
                check(f"{tag} uten opplæringskontor-filter", ev("() => cur.every(x=>!x.c.off.length)"))
                F.select_option("#f_kontor", "")
                for so in ["laer", "naer", "navn", "score"]:
                    F.select_option("#f_sort", so)
                    okS = ev("""(so) => cur.every((x,i)=>{ if(!i) return true; const a=cur[i-1];
                        if(so==='laer') return a.c.laerN>=x.c.laerN; if(so==='navn') return a.c.name.localeCompare(x.c.name,'no')<=0;
                        if(so==='naer') return (dist(a.c)??9999)<=(dist(x.c)??9999); return a.s>=x.s; })""", so)
                    check(f"{tag} sortering {so}", okS)
                name0 = ev("() => cur[0].c.name")
                F.fill("#f_q", name0[:6].lower())
                check(f"{tag} søk finner bedrift", ev("(nm) => cur.some(x=>x.c.name===nm)", name0))
                F.fill("#f_q", "zzzzqqq")
                check(f"{tag} tomt søk viser melding", "Ingen treff" in ev("() => document.getElementById('list').textContent"))
                F.fill("#f_q", "")
                # topp 10
                F.click("#top10")
                np_ = ev("() => PICK.length")
                check(f"{tag} topp 10 valgt", np_ == min(10, n), np_)
                check(f"{tag} valgt-linje vises", ev("() => !document.getElementById('pickbar').classList.contains('hidden') && document.getElementById('pb_n').textContent.startsWith(PICK.length+' ')"))
                F.click("#top10")
                check(f"{tag} topp 10 igjen legger til flere", ev("() => PICK.length") == min(20, n))
                F.click("#f_view button[data-v=saved]")
                check(f"{tag} Lagret-visning viser bare lagrede", ev("() => document.querySelectorAll('#list .co').length===PICK.length && PICK.length>0"))
                firstNo = ev("() => document.querySelector('#list .co').dataset.no")
                F.click("#list .co >> nth=0 >> .pick")
                check(f"{tag} fjern i Lagret-visning", ev("(no) => !PICK.includes(no) && !document.querySelector(`#list .co[data-no='${no}']`)", firstNo))
                F.click("#toast .tbtn")
                check(f"{tag} angre legger tilbake", ev("(no) => PICK.includes(no)", firstNo))
                F.click("#f_view button[data-v=all]")
                check(f"{tag} tilbake til alle treff", ev("() => cur.length") == n)
                F.click("#pb_clear")
                check(f"{tag} fjern valg", ev("() => PICK.length") == 0 and ev("() => document.getElementById('pickbar').classList.contains('hidden')"))
                F.click("#toast .tbtn")
                check(f"{tag} angre tøm", ev("() => PICK.length") == min(20, n))
                F.click("#pb_clear")
                F.click("#list .co >> nth=0 >> .pick")
                check(f"{tag} velg ett kort", ev("() => PICK.length") == 1 and ev("() => document.querySelector('#list .co .pick').classList.contains('on')"))
                check(f"{tag} kortvalg åpner ikke detalj", ev("() => !document.getElementById('treff').classList.contains('hidden')"))
                # ---------- DETALJ ----------
                no = ev("() => cur[0].c.no")
                F.click("#list .co >> nth=0 >> h4")
                check(f"{tag} detaljside åpner", ev("() => !document.getElementById('detalj').classList.contains('hidden') && detailNo") == no)
                check(f"{tag} Min søknad og Forbered deg er lukket", ev("() => [...document.querySelectorAll('#d_body details.panel')].filter(d=>!d.open).length") >= 2)
                ev("() => document.querySelectorAll('#d_body details.panel').forEach(d=>d.open=true)")
                check(f"{tag} detalj viser navn", ev("() => document.querySelector('#d_body h2').textContent") == ev("() => cur[0].c.name"))
                F.click("#d_write"); page.wait_for_timeout(400)
                L1 = ev("() => document.getElementById('d_letter').value")
                fagname = ev("() => fagLow(fagFor(CBY[detailNo]))")
                check(f"{tag} søknad skrevet", L1.startswith("Søknad om læreplass i " + fagname) and cfg["navn"] in L1 and len(L1) > 400, L1[:80])
                check(f"{tag} søknad inneholder ikke 'undefined'/'null'", "undefined" not in L1 and "null" not in L1 and "[object" not in L1)
                F.click("#d_regen"); page.wait_for_timeout(300)
                L2 = ev("() => document.getElementById('d_letter').value")
                check(f"{tag} skriv ny gir ny variant", L2 != L1 and len(L2) > 400)
                F.fill("#d_letter", L2 + "\nPS: testlinje")
                check(f"{tag} redigert søknad lagres", "testlinje" in ev("(no) => JSON.parse(localStorage.getItem('lpe_status'))[no].letter", no))
                F.select_option("#d_st", "skal")
                F.fill("#d_note", "Ring mandag")
                check(f"{tag} status og notat lagret", ev("(no) => { const s=JSON.parse(localStorage.getItem('lpe_status'))[no]; return s.s==='skal' && s.n==='Ring mandag' }", no))
                F.click("#d_call"); page.wait_for_timeout(200)
                check(f"{tag} ringemanus vises", len(ev("() => document.getElementById('d_prep').textContent")) > 100)
                F.click("#d_iv"); page.wait_for_timeout(200)
                check(f"{tag} intervjuforberedelse vises", "Vanlige spørsmål" in ev("() => document.getElementById('d_prep').textContent"))
                mail = ev("() => document.getElementById('d_mail').value")
                check(f"{tag} e-postfelt forhåndsutfylt når bedriften har e-post", (mail != "") == bool(ev("() => CBY[detailNo].mail")))
                ev("() => { Object.defineProperty(navigator,'share',{value:undefined,configurable:true}); navigator.clipboard.writeText=async t=>{window.__shared=t}; }")
                F.click("#d_share"); page.wait_for_timeout(200)
                check(f"{tag} del-knapp kopierer kontaktinfo", ev("() => (window.__shared||'').includes(CBY[detailNo].name)"))
                F.click("#d_pick")
                check(f"{tag} velg/fjern fra detalj", ev("(no) => !PICK.includes(no)", no))
                F.click("#d_pick")
                ev("() => { window.__mailto=null; }")
                # tilbake
                F.click("#d_back"); page.wait_for_timeout(300)
                check(f"{tag} tilbake går til treff", ev("() => !document.getElementById('treff').classList.contains('hidden')"))
                check(f"{tag} besøkt bedrift merkes som sett", ev("(no) => document.querySelector(`.co[data-no='${no}']`).classList.contains('seen')", no))
                check(f"{tag} neste steg vises", ev("() => document.querySelectorAll('#nextsteps .step').length") >= 1)
                check(f"{tag} lenker til ledige plasser", "FINN" in ev("() => document.getElementById('adlinks').textContent"))
                check(f"{tag} status vises som merke på kortet", ev("(no) => !!document.querySelector(`.co[data-no='${no}'] .badge`)", no))
                # ---------- SEND ----------
                F.click("#top10")
                np2 = ev("() => PICK.length")
                F.click("#pb_go")
                check(f"{tag} sendeside åpner", ev("() => !document.getElementById('send').classList.contains('hidden')"))
                check(f"{tag} rader for alle valgte", ev("() => document.querySelectorAll('#s_rows .srow').length") == np2)
                check(f"{tag} sjekkliste viser navn ok", "✓ Navn" in ev("() => document.getElementById('s_chk').textContent"))
                F.click("#s_write"); page.wait_for_timeout(800)
                check(f"{tag} alle søknader skrevet", ev("() => pickCos().every(c=>(ST[c.no]||{}).letter)"))
                F.click("#s_rows [data-rm] >> nth=0")
                check(f"{tag} fjern fra sendeliste", ev("() => document.querySelectorAll('#s_rows .srow').length") == np2 - 1)
                F.fill("#s_rows input[data-mail] >> nth=0", "feil-adresse")
                check(f"{tag} ugyldig e-post markeres", ev("() => document.querySelector('#s_rows input[data-mail]').classList.contains('bad')"))
                F.fill("#s_rows input[data-mail] >> nth=0", "test@example.no")
                page.wait_for_timeout(300)
                check(f"{tag} startknapp finnes", ev("() => !!document.getElementById('s_one')"))
                F.click("#s_one"); page.wait_for_timeout(300)
                check(f"{tag} én-og-én viser første bedrift", ev("() => !!document.querySelector('.modal #o_go')"))
                first = ev("() => document.querySelector('.modal h2').textContent")
                F.click(".modal #o_skip"); page.wait_for_timeout(200)
                second = ev("() => document.querySelector('.modal h2').textContent")
                check(f"{tag} hopp over går til neste", first != second)
                F.click(".modal #o_stop")
                check(f"{tag} avslutt lukker", ev("() => !document.querySelector('.modal')"))
                # ---------- SØKNADER ----------
                ev("() => show('sok')")
                rows = ev("() => document.querySelectorAll('#tracker .ti').length")
                check(f"{tag} søknadsliste har status-bedrifter", rows >= 1, rows)
                F.select_option("#tracker select >> nth=0", "intervju")
                check(f"{tag} status endret i listen", "intervju" in json.dumps(ev("() => JSON.parse(localStorage.getItem('lpe_status'))")))
                check(f"{tag} statusfaner i søknader", ev("() => document.querySelectorAll('#trkchips button').length") >= 2)
                F.click("#trkchips button[data-f=intervju]")
                check(f"{tag} statusfane filtrerer", ev("() => [...document.querySelectorAll('#tracker select')].every(s=>s.value==='intervju')"))
                F.click("#trkchips button[data-f='']")
                F.fill("#tracker input >> nth=0", "Intervju fredag kl 10")
                check(f"{tag} notat i listen lagret", "Intervju fredag" in json.dumps(ev("() => JSON.parse(localStorage.getItem('lpe_status'))"), ensure_ascii=False))
                # oppfølging: simuler 8 dager gammel sendt søknad
                ev("(no) => { const s=JSON.parse(localStorage.getItem('lpe_status')); s[no]={...(s[no]||{}),s:'sendt',d:'2020-01-01'}; localStorage.setItem('lpe_status',JSON.stringify(s)); ST=s; renderTracker(); }", no)
                check(f"{tag} oppfølging-påminnelse", "ikke svart" in ev("() => document.getElementById('followup').textContent") and ev("() => !!document.querySelector('.flag')"))
                # ---------- ALLE ----------
                ev("() => show('alle')")
                check(f"{tag} alle bedrifter: {1619}", ev("() => document.getElementById('a_count').textContent").startswith(str(ev("() => C.length"))))
                F.select_option("#a_prog", cfg["prog"]); pc = ev("() => document.querySelectorAll('#a_list .r[data-no]').length")
                check(f"{tag} alle: programfilter", 0 < pc <= 150)
                fopt = ev("() => document.querySelectorAll('#a_fag option')[1].value")
                F.select_option("#a_fag", fopt)
                check(f"{tag} alle: fagfilter", ev("(f) => [...document.querySelectorAll('#a_list .r[data-no]')].every(r=>CBY[r.dataset.no].fag.includes(f))", fopt))
                F.select_option("#a_prog", ""); F.select_option("#a_fag", "")
                F.fill("#a_q", cfg["q"])
                check(f"{tag} alle: søk", ev("() => document.querySelectorAll('#a_list .r[data-no]').length") > 0)
                F.fill("#a_q", "")
                F.click("#a_more")
                check(f"{tag} alle: vis flere", ev("() => document.querySelectorAll('#a_list .r[data-no]').length") == 300)
                F.select_option("#a_sort", "ans")
                check(f"{tag} alle: sorter ansatte", ev("() => { const r=[...document.querySelectorAll('#a_list .r[data-no]')].map(x=>CBY[x.dataset.no].emp||0); return r.every((v,i)=>!i||r[i-1]>=v) }"))
                F.select_option("#a_sort", "navn")
                F.click("#a_list .r[data-no] >> nth=3")
                check(f"{tag} alle: åpner detalj", ev("() => !document.getElementById('detalj').classList.contains('hidden')"))
                page.go_back(); page.wait_for_timeout(300)
                check(f"{tag} nettleserens tilbake-knapp fungerer", ev("() => !document.getElementById('alle').classList.contains('hidden')"))
                # ---------- INNSTILLINGER ----------
                F.click("header .iconbtn")
                check(f"{tag} innstillinger åpner", ev("() => !document.getElementById('innst').classList.contains('hidden')"))
                for th, want in [("light", "light"), ("dark", "dark"), ("system", None)]:
                    F.click(f"#themeSeg button[data-th={th}]")
                    got = ev("() => document.documentElement.getAttribute('data-theme')")
                    check(f"{tag} tema {th}", (got == want) if want else got in ("light", "dark"), got)
                F.click("#themeSeg button[data-th=light]")
                F = load(); ev = F.evaluate
                check(f"{tag} tema beholdes etter omlasting", ev("() => document.documentElement.getAttribute('data-theme')") == "light" and ev("() => localStorage.getItem('lpe_theme')") == "light")
                ev("() => show('innst')")
                F.click("#reset")
                check(f"{tag} slett spør først", ev("() => !!document.querySelector('.modal #cm_ok')"))
                F.click(".modal #cm_no")
                check(f"{tag} avbryt sletter ikke", ev("() => !!localStorage.getItem('lpe_profil')"))
                if it == 3:
                    F.click("#reset"); F.click(".modal #cm_ok"); page.wait_for_timeout(1500)
                    F = next(f for f in page.frames if f.url.startswith(ready["contentOrigin"] + "/_f/")); ev = F.evaluate
                    check(f"{tag} slett alt tømmer data", ev("() => !localStorage.getItem('lpe_profil') && !localStorage.getItem('lpe_status') && !localStorage.getItem('lpe_photo')"))
                # ---------- MOBIL ----------
                for w in (360, 390, 430):
                    page.set_viewport_size({"width": w, "height": 820}); page.wait_for_timeout(250)
                    F = next(f for f in page.frames if f.url.startswith(ready["contentOrigin"] + "/_f/")); ev = F.evaluate
                    for sec in ["hjem", "profil", "treff", "alle", "sok", "info", "innst", "send"]:
                        ev(f"() => show('{sec}')"); page.wait_for_timeout(80)
                        ovf = ev("() => [document.documentElement.scrollWidth, window.innerWidth]")
                        check(f"{tag} mobil {w}px: {sec} uten sideveis scroll", ovf[0] <= ovf[1], ovf)
                    ev("() => show('bedrift/'+C[5].no)"); page.wait_for_timeout(80)
                    ovf = ev("() => [document.documentElement.scrollWidth, window.innerWidth]")
                    check(f"{tag} mobil {w}px: detalj uten sideveis scroll", ovf[0] <= ovf[1], ovf)
                    check(f"{tag} mobil {w}px: fast knappelinje på bedriftsside", ev("() => getComputedStyle(document.querySelector('.actbar')).position") == "fixed")
                    ev("() => show('hjem')")
                    check(f"{tag} mobil {w}px: bunnmeny synlig", ev("() => getComputedStyle(document.querySelector('nav.tabbar')).display") == "grid")
                page.set_viewport_size({"width": 1200, "height": 800}); page.wait_for_timeout(200)
                F = next(f for f in page.frames if f.url.startswith(ready["contentOrigin"] + "/_f/")); ev = F.evaluate


            except Exception as ex:
                check(f"[{it}] KRASJ", False, repr(ex)[:300])
                F = load(); ev = F.evaluate
        # ---------- skjermbilder ----------
        if SHOTS:
            ev("() => { Object.keys(localStorage).filter(k=>k.startsWith('lpe_')).forEach(k=>localStorage.removeItem(k)); }")
            for theme in ("dark", "light"):
                for w, h in ((1200, 800), (390, 844)):
                    page.close(); page = fresh_page()
                    page.set_viewport_size({"width": w, "height": h})
                    F = load(); ev = F.evaluate
                    ev(f"() => {{ THEME='{theme}'; localStorage.setItem('lpe_theme','{theme}'); applyTheme('{theme}'); }}")
                    if not ev("() => P.fag.length"):
                        ev("() => show('hjem')"); page.wait_for_timeout(300); page.screenshot(path=f"{out}/{theme}-{w}-start.png")
                        F.click(".ptile[data-p='ELELE1']"); page.wait_for_timeout(200); page.screenshot(path=f"{out}/{theme}-{w}-fagvalg.png")
                        F.click(".flist [data-f] >> nth=0")
                        ev("() => { P.navn='Ola Nordmann'; P.post='0580'; saveP(); }")
                    ev("() => { show('hjem'); }"); page.wait_for_timeout(300); page.screenshot(path=f"{out}/{theme}-{w}-hjem.png")
                    ev("() => { show('profil'); }"); page.wait_for_timeout(300); page.screenshot(path=f"{out}/{theme}-{w}-meg.png")
                    ev("() => { show('treff'); PICK=[];savePick(); }"); page.wait_for_timeout(300); page.screenshot(path=f"{out}/{theme}-{w}-treff.png")
                    ev("() => { show('bedrift/'+cur[0].c.no); document.getElementById('d_write').click(); window.scrollTo(0,0) }"); page.wait_for_timeout(400); page.screenshot(path=f"{out}/{theme}-{w}-detalj.png")
                    ev("() => show('alle')"); page.wait_for_timeout(300); page.screenshot(path=f"{out}/{theme}-{w}-alle.png")
                    ev("() => show('innst')"); page.wait_for_timeout(300); page.screenshot(path=f"{out}/{theme}-{w}-innst.png")
        check("ingen JavaScript-feil i konsollen", not errors, errors[:5])
finally:
    serve.terminate()
    try: serve.wait(timeout=10)
    except Exception: pass

fails = [r for r in RESULTS if not r[1]]
print(json.dumps({"total": len(RESULTS), "passed": len(RESULTS) - len(fails), "failed": [(n, i) for n, _, i in fails], "shots": out}, ensure_ascii=False, indent=1))
