import json, collections, re, os, sys
NAT = json.load(open('/home/claude/all/nat.json', encoding='utf8'))
UD = json.load(open('/home/claude/all/lj_udn.json')); O = json.load(open('/home/claude/all/lj_offices.json'))
U = UD['U']; tree = UD['tree']; Bb = NAT['B']; Pp = NAT['P']
ALIAS = {'DHFRI3':'FDFRI3','DHMTF3':'DTMBT3','SSSLG3':'SRSLG3','SSSIK3':'SRSIK3','SSYRK3':'TPYRK3'}
fagname = dict(NAT['fagNames'])
old = json.load(open('/home/claude/all/lj_nlr.json'))['fag']
for k, v in old.items():
    fagname.setdefault(k, v['name'])
PFX = {'NA':'NANAB1','RM':'RMRMF1','TP':'TPTIP1','DH':'IMIKM1','BA':'BABAT1','EL':'ELELE1','FD':'FDFBI1','HS':'HSHSF1','DT':'DTDTH1','IM':'IMIKM1','SR':'SRSSR1'}

def pretty(s):
    s = re.sub(r'\s+', ' ', s.strip())
    return s
def fmt_phone(p):
    d = re.sub(r'\D', '', p or '')
    if d.startswith('47') and len(d) == 10: d = d[2:]
    if len(d) == 8: return f'{d[:2]} {d[2:4]} {d[4:6]} {d[6:]}' if d[0] in '2367' else f'{d[:3]} {d[3:5]} {d[5:]}'
    return (p or '').strip()

cos = []
for no, c in NAT['co'].items():
    b = Bb.get(no, {})
    if b.get('konk') or b.get('sl'): continue
    if not c.get('fy') or c.get('fy')=='25': continue
    fl = []
    for f in c['f']:
        f = ALIAS.get(f, f)
        if f in fagname and f not in fl: fl.append(f)
    if not fl: continue
    cos.append((no, c, fl))

# Oslo enrichment (offices, apprentices) as before
ocount = collections.Counter(o for no, c, fl in cos if c['fy'] == '03' for o in U.get(no, {}).get('o', []))
OFF = []; offidx = {}
def oid(o):
    if o not in offidx:
        name, num = (o.split('|') + [''])[:2]; b = O.get(num, {})
        ad = ', '.join(x for x in [b.get('ad', ''), (b.get('pn', '') + ' ' + b.get('ps', '')).strip()] if x)
        nm = re.sub(r'\s+', ' ', name.strip()).title()
        short = nm.replace('Opplæringskontoret', 'OK').replace('Opplæringskontor', 'OK')
        OFF.append([nm, short, num, (b.get('m') or '').lower(), fmt_phone(b.get('t', '')), b.get('w', ''), ad, ocount[o]]); offidx[o] = len(OFF) - 1
    return offidx[o]

def collect(n, acc, active):
    if n['c'] in active: acc.add(n['c'])
    for k in n['k']: collect(k, acc, active)

def build_progs(active):
    progs = []
    for p in tree:
        if p['x']: continue
        vg2s = []
        for v in p['k']:
            if v['x']: continue
            acc = set(); collect(v, acc, active)
            if acc: vg2s.append({'c': v['c'], 'n': v['n'], 'f': sorted(acc, key=lambda c: fagname[c])})
        if vg2s: progs.append({'c': p['c'], 'n': p['n'], 'v': vg2s})
    cov = set(f for p in progs for v in p['v'] for f in v['f'])
    extra = collections.defaultdict(list)
    for k in sorted(active - cov):
        pc = PFX.get(k[:2]) or PFX.get(NAT['progOf'].get(k, ''))
        if pc: extra[pc].append(k)
    for p in progs:
        if p['c'] in extra: p['v'].append({'c': 'X' + p['c'], 'n': 'Andre fag', 'f': sorted(extra[p['c']], key=lambda c: fagname[c])})
    return progs

byfy = collections.defaultdict(list)
fyname = {}
for no, c, fl in cos:
    byfy[c['fy']].append((no, c, fl)); fyname[c['fy']] = c['fyn'].split(' - ')[0].strip()
fylker = sorted([[k, fyname[k], len(v)] for k, v in byfy.items()], key=lambda x: x[1])
os.makedirs('/home/claude/web/data', exist_ok=True)
total = 0
for fy, lst in byfy.items():
    rows = []
    for no, c, fl in sorted(lst, key=lambda x: x[1]['n'].lower()):
        b = Bb.get(no, {}); u = U.get(no, {}) if fy == '03' else {}; par = Pp.get(b.get('par', ''), {})
        ad = b.get('ad', ''); pn = b.get('pn', '') or u.get('z', ''); ps = b.get('ps', '') or (c.get('kon') or '').upper()
        addr = ', '.join(x for x in [ad, (pn + ' ' + ps.upper()).strip()] if x)
        tlf = fmt_phone(u.get('p') or b.get('t') or b.get('mo') or par.get('t') or par.get('mo'))
        mail = (b.get('m') or par.get('m') or '').strip().lower(); msrc = 'b' if b.get('m') else ('p' if par.get('m') else '')
        web = (b.get('w') or u.get('w') or par.get('w') or '').strip()
        emp = b.get('e') if b.get('e') is not None else u.get('e')
        appr = u.get('a', ''); appr = str(appr) if appr not in ('', None) else ''
        if fy == '03':
            ol = sorted(u.get('o', []), key=lambda o: -ocount[o]); good = [o for o in ol if ocount[o] >= 3] or ol[:1]
            offs = [oid(o) for o in good[:3]]
        else:
            offs = []
        rows.append([no, pretty(c['n']), fl, addr, pn, tlf, mail, msrc, web, emp, appr, offs, u.get('i', 0), b.get('nb') or c.get('nace', '')])
    cnt = collections.Counter(f for r in rows for f in r[2]); active = set(cnt)
    D = {'progs': build_progs(active), 'fag': {k: [fagname[k], cnt[k]] for k in sorted(active)}, 'off': OFF if fy == '03' else [],
         'co': rows, 'date': sys.argv[1] if len(sys.argv) > 1 else '', 'fy': fy, 'fyn': fyname[fy], 'fylker': fylker}
    s = json.dumps(D, ensure_ascii=False, separators=(',', ':'))
    open(f'/home/claude/web/data/f{fy}.json', 'w', encoding='utf8').write(s)
    total += len(s.encode())
    print(fy, fyname[fy], len(rows), 'fag', len(active), round(len(s.encode()) / 1024), 'KB')
print('companies', sum(len(v) for v in byfy.values()), 'total', round(total / 1024), 'KB')
