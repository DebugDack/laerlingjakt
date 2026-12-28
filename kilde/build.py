import re, os, shutil
t=open('/home/claude/all/app.html',encoding='utf8').read()
logo=open('/home/claude/all/logo.svg.txt',encoding='utf8').read()
b=t.replace('__LOGO__',logo).replace('__DATE__',open('/home/claude/all/date.txt').read().strip() if os.path.exists('/home/claude/all/date.txt') else '')
art=b.replace('<!--PWA-->\n','')
pwa='''<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" type="image/png" href="favicon.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="Lærlingjakt">
'''
w=b.replace('__DEMO__','false').replace('<!--PWA-->\n',pwa).replace('</body>',"<script>if('serviceWorker' in navigator){addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}))}</script>\n</body>")
open('/home/claude/web/index.html','w',encoding='utf8').write(w)
for d,demo in (('/home/claude/art_james','true'),('/home/claude/art_friend','false')):
    os.makedirs(d,exist_ok=True)
    open(d+'/index.html','w',encoding='utf8').write(art.replace('__DEMO__',demo))
    if os.path.isdir('/home/claude/web/data'):
        shutil.rmtree(d+'/data',ignore_errors=True); shutil.copytree('/home/claude/web/data',d+'/data')
js=re.findall(r'<script type="text/plain" id="appjs">\n\'use strict\';([\s\S]*?)</script>',b)[0];open('/tmp/a.js','w').write(js)

import shutil
for d in ['/home/claude/web','/home/claude/art_james','/home/claude/art_friend']:
    for f in ('bedrift.html','sb.js','personvern.html'):
        shutil.copy('/home/claude/all/'+f,d+'/'+f)
print('bedrift copied')
