#!/usr/bin/env python3
"""Legger én kjøring inn på agent-tavla.
Bruk: python3 logg.py TAVLE.html OPPFØRING.json
TAVLE.html er hele siden slik read_artifact ga den (uten omsluttende tagger).
OPPFØRING.json: {"agent": "bugs|tiktok|rapport|leads|data", "status": "ok|warn|fail",
                 "title": "...", "details": "...", "tiktok": {...}}  (tiktok bare for TikTok-agenten)
Tid settes automatisk. Beholder de 40 nyeste kjøringene. Skriver resultatet tilbake til TAVLE.html.
"""
import json, re, sys, datetime
from zoneinfo import ZoneInfo
page, entry = sys.argv[1], sys.argv[2]
html = open(page, encoding='utf-8').read()
m = re.search(r'(<script id="runs" type="application/json">)(.*?)(</script>)', html, re.S)
if not m:
    sys.exit('Fant ikke runs-blokken – er dette riktig side?')
runs = json.loads(m.group(2) or '[]')
e = json.load(open(entry, encoding='utf-8'))
assert e.get('agent') in ('bugs', 'tiktok', 'rapport', 'leads', 'data'), 'unknown agent'
assert e.get('status') in ('ok', 'warn', 'fail'), 'ukjent status'
e['title'] = str(e.get('title', ''))[:160]
e['details'] = str(e.get('details', ''))[:4000]
e['time'] = datetime.datetime.now(ZoneInfo('Europe/Oslo')).isoformat(timespec='seconds')
runs.append(e)
runs.sort(key=lambda r: str(r.get('time', '')), reverse=True)
runs = runs[:40]
blob = json.dumps(runs, ensure_ascii=False, indent=0).replace('</', '<\\/')
html = html[:m.start(2)] + blob + html[m.end(2):]
open(page, 'w', encoding='utf-8').write(html)
print('OK', len(runs), 'kjøringer')
