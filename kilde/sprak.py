#!/usr/bin/env python3
"""Språksjekk. Kjør: python3 kilde/sprak.py
Finner all tekst i app.html som skal oversettes, og sammenligner med kilde/lang/<kode>.json.
Feiler hvis noe mangler, er til overs, har feil {felt} eller mangler flertallsformer.
python3 kilde/sprak.py --keys skriver ut alle nøklene."""
import json, os, re, sys
from html.parser import HTMLParser
K=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(K)
CODES=['en','pl','uk','ru','ar','fa','so']
FORMS={'en':['one','other'],'so':['one','other'],'fa':['one','other'],'pl':['one','few','many'],'uk':['one','few','many'],'ru':['one','few','many'],'ar':['zero','one','two','few','many','other']}
# tekst som bare finnes i artefakten med Gmail og KI, og derfor ikke trenger oversettelse
ONLY_ART={'Gmail er ikke tilgjengelig her','Alle har e-post','Finn manglende e-postadresser med KI'}
# slås opp med variabler i koden
DYN=['God morgen','God kveld','Hei','i dag','i morgen','på søndag','på mandag','på tirsdag','på onsdag','på torsdag','på fredag','på lørdag',
 'Si dette på norsk','Dette betyr det','@kort','@manus','@intervju',
 'Bedrift','Org.nr.','Telefon','E-post','Adresse','Status','Dato','Notat','Fikk ikke lastet bedriftene','Sjekk nettet og prøv igjen.','Prøv igjen']
def keys():
    s=open(os.path.join(K,'app.html'),encoding='utf8').read()
    i=s.index('<script type="text/plain"');js=s[i:s.index('</script>',i)];body=s[s.index('<body>'):i]
    one,many={},{}
    q=r"'((?:[^'\\]|\\.)*)'"
    un=lambda x:x.replace('\\n','\n').replace("\\'","'")
    for a,b in re.findall(r"\bTN\("+q+","+q,js): many[un(b)]=1
    for a in re.findall(r"\bT\("+q,js): one[un(a)]=1
    for a in re.findall(r"\bT\(`([^`$]*)`",js): one[a]=1
    for a,b in re.findall(r"\?\s*'([^']*)'\s*:\s*'([^']*)'",js): pass
    for m in re.findall(r"const STATUS=\[(.*?)\];",js): 
        for a in re.findall(r"','([^']+)'\]",m): one[a]=1
    m=re.search(r"const INTERESTS=\{(.*?)\n\};",js,re.S).group(1)
    for a in re.findall(r"^  '([^']+)':",m,re.M): one[a]=1
    m=re.search(r"function askCall\(no\).*?const o=\[(.*?)\];",js,re.S).group(1)
    for a in re.findall(r"','([^']+)'\]",m): one[a]=1
    for a in DYN: one[a]=1
    class H(HTMLParser):
        skip=0
        def handle_starttag(self,t,at):
            if t in('svg',): self.skip+=1
            for k,v in at:
                if k in('placeholder','title','aria-label') and v and re.search('[A-Za-zÆØÅæøå]{2}',v): one[v]=1
        def handle_endtag(self,t):
            if t=='svg': self.skip-=1
        def handle_data(self,d):
            d=re.sub(r'\s+',' ',d.strip())
            if not self.skip and re.search('[A-Za-zÆØÅæøå]{2}',d): one[d]=1
    H().feed(body.replace('__DATE__',open(os.path.join(K,'date.txt')).read().strip()).replace('__LOGO__',''))
    for a in ONLY_ART|{'lærlingjakt','Norsk','Auto','Språk / Language','navn@epost.no','CV','FINN','NAV'}: one.pop(a,None)
    for a in many: one.pop(a,None)
    return sorted(one,key=lambda x:list(one).index(x)),list(many)
def names():
    import glob
    P,F=[],[]
    for f in sorted(glob.glob(os.path.join(ROOT,'data','f*.json'))):
        d=json.load(open(f,encoding='utf8'))
        for p in d['progs']:
            P.append(p['n']);P+=[v['n'] for v in p['v']]
        F+=[v[0] for v in d['fag'].values()]
    P=list(dict.fromkeys(P));return P+sorted(set(F)-set(P))
def ph(x): return sorted(re.findall(r'\{\w+\}|</?\w+>',x))
def main():
    one,many=keys();nm=names()
    if '--keys' in sys.argv:
        for n,k in enumerate(one+many): print(f"{n}|{'*' if n>=len(one) else ''}{k!r}")
        print();[print(f'{n}|{k}') for n,k in enumerate(nm)];return
    bad=[]
    pvn=len(re.findall(r'<\w+ data-t\b',open(os.path.join(K,'personvern.html'),encoding='utf8').read()))
    for c in CODES:
        fn=os.path.join(K,'lang',c+'.json')
        if not os.path.exists(fn): bad.append(c+': fila mangler');continue
        d=json.load(open(fn,encoding='utf8'));S=d['s']
        for k in one+many:
            if k not in S: bad.append(f'{c}: mangler {k!r}');continue
            v=S[k];vs=[v] if isinstance(v,str) else list(v.values())
            if k in many and not isinstance(v,str):
                for f in FORMS[c]:
                    if f not in v: bad.append(f'{c}: {k!r} mangler formen {f}')
            if k in one and not isinstance(v,str): bad.append(f'{c}: {k!r} skal være tekst')
            for x in vs:
                if not x.strip(): bad.append(f'{c}: tom {k!r}')
                if not k.startswith('@') and set(ph(x))-{'{n}'}!=set(ph(k))-{'{n}'}: bad.append(f'{c}: felt i {k!r} -> {x!r}')
        bad+=[f'{c}: til overs {k!r}' for k in S if k not in one and k not in many]
        bad+=[f'{c}: navn mangler {k!r}' for k in nm if k not in d['f']]+[f'{c}: navn til overs {k!r}' for k in d['f'] if k not in nm]
        if len(d.get('pv',[]))!=pvn: bad.append(f"{c}: personvern har {len(d.get('pv',[]))} avsnitt, skal ha {pvn}")
    print('\n'.join(bad) or f'OK: {len(CODES)} språk, {len(one)+len(many)} tekster, {len(nm)} fagnavn');sys.exit(bool(bad))
if __name__=='__main__': main()
