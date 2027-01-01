#!/usr/bin/env python3
"""Bygger nettstedet fra kilde/. Kjør: python3 kilde/build.py [mappe for artefaktene, standard /tmp/laerlingjakt-art]
Skriver index.html + kopier til repo-roten, og art_james/ (demodata) og art_friend/ til mappen."""
import os, shutil, sys
K=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(K)
OUT=sys.argv[1] if len(sys.argv)>1 else '/tmp/laerlingjakt-art'
rd=lambda n:open(os.path.join(K,n),encoding='utf8').read()
b=rd('app.html').replace('__LOGO__',rd('logo.svg.txt')).replace('__DATE__',rd('date.txt').strip())
art=b.replace('<!--PWA-->\n','<meta name="claude:search" content="Norwegian app for finding an apprenticeship (læreplass) in Norway. A student picks county and trade, sees approved companies, calls or applies, and keeps track of applications. Calm green and white design with four tabs.">\n')
pwa='''<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" type="image/png" href="favicon.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="Lærlingjakt">
<script src="teller.js" defer></script>
'''
DEL='''<link rel="canonical" href="https://laerlingjakt.no/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Lærlingjakt">
<meta property="og:locale" content="nb_NO">
<meta property="og:url" content="https://laerlingjakt.no/">
<meta property="og:title" content="Finn læreplassen din">
<meta property="og:description" content="Alle godkjente lærebedrifter i Norge. Gratis. Ingen innlogging.">
<meta property="og:image" content="https://laerlingjakt.no/deling.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
'''
art=art.replace('<!--DEL-->\n','')
w=b.replace('__DEMO__','false').replace('<!--DEL-->\n',DEL).replace('<!--PWA-->\n',pwa).replace('</body>',"<script>if('serviceWorker' in navigator){addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}))}</script>\n</body>")
open(os.path.join(ROOT,'index.html'),'w',encoding='utf8').write(w)
FILES=[f for f in ('robots.txt','sitemap.xml','bedrift.html','sb.js','personvern.html','qr.js','statistikk.html','teller.js') if os.path.exists(os.path.join(K,f))]
for f in FILES: shutil.copy(os.path.join(K,f),os.path.join(ROOT,f))
for m in ('lang','pdfjs'): shutil.copytree(os.path.join(K,m),os.path.join(ROOT,m),dirs_exist_ok=True)
for d,demo in (('art_james','true'),('art_friend','false')):
    d=os.path.join(OUT,d);shutil.rmtree(d,ignore_errors=True);os.makedirs(d)
    open(d+'/index.html','w',encoding='utf8').write(art.replace('__DEMO__',demo))
    shutil.copytree(os.path.join(ROOT,'data'),d+'/data')
    for m in ('lang','pdfjs'): shutil.copytree(os.path.join(K,m),d+'/'+m)
    for f in FILES:
        if f not in ('statistikk.html','robots.txt','sitemap.xml','teller.js'): shutil.copy(os.path.join(K,f),d+'/'+f)
import subprocess;subprocess.run([sys.executable,os.path.join(K,'build_fag.py')],check=True)  # laereplass/ og hele sitemap.xml
print('Bygget:',ROOT,OUT)
