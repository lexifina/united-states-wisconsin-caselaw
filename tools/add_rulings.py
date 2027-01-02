"""Adds the rulings of one state that its public repository lacks: one file and one commit per ruling, then the index and the pages.
  python pub/build.py <repo short name, e.g. arizona> [--dry]
Runs on the server in ~/state-supreme-2025. Works in pub/repos/<name>.git (a shallow bare copy). Never pushes. History is only added to.
Left out: what CourtListener keeps out of search engines, sources without clear permission (HOLD), texts with a social security number or a
publisher's notice, and every ruling whose text the repository already has."""
import sys,re,json,gzip,subprocess,collections,os,datetime,hashlib,time
NAME=sys.argv[1]; DRY='--dry' in sys.argv; TODAY='2027-01-02'; slug=lambda s:re.sub(r'-+','-',re.sub(r'[^A-Za-z0-9]+','-',s)).strip('-')
RP=json.load(open('pub/where_repos.json')); CS=[c for c,r in RP.items() if r['repo']==f'united-states-{NAME}-caselaw']; assert CS,NAME
REPO=f'pub/repos/{NAME}.git'; URL=f'https://github.com/lexifina/united-states-{NAME}-caselaw.git'
def git(*a,inp=None,text=True):
    r=subprocess.run(['git','-C',REPO,'-c','core.quotePath=false',*a],input=inp,capture_output=True)
    if r.returncode: raise SystemExit(f'git {a[0]}: '+r.stderr.decode(errors='replace')[-500:])
    return r.stdout.decode('utf8','replace') if text else r.stdout
if not os.path.isdir(REPO): subprocess.run(['git','clone','-q','--bare','--depth','1','--branch','main',URL,REPO],check=True)
git('fetch','-q','--depth','1','origin','+refs/heads/main:refs/remotes/origin/main'); BASE=git('rev-parse','refs/remotes/origin/main').strip(); git('update-ref','refs/heads/main',BASE)
W=lambda t:re.findall(r'[a-z0-9]+',t.lower()); NN=lambda s:[w for w in W(s) if w not in('v','vs','the','of','in','re','et','al','and','state','commonwealth','people','ex','parte','rel','matter','inc','co','llc','corp','no')]
SSN=re.compile(r'(?<![\d-])(?!000|666|9)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])'); PUBL=re.compile(r'©\s*\d{4}\s*(?:Thomson|West|Lexis)|KeyCite (?:Yellow|Red) Flag'); SEAL=re.compile(r'(?im)^\W*(?:filed )?under seal\W*$')
HOLD=('ournevadajudges.com','Rutgers','FindLaw')
# texts taken from a court's own website go out only where its terms leave room for it: CLEAR lists those courts (terms read on 2 January 2027)
SITE=('court site','court docket','Michigan Courts','Delaware Courts','Montana Supreme Court docket','West Virginia Judiciary','Hawaii Judiciary','Louisiana Supreme Court','Nebraska Appellate','South Dakota court','Virginia court'); CLEAR=json.load(open('pub/clear.json')) # court -> its own web addresses
REPUB=re.compile(r'findlaw|justia|leagle|casetext|vlex|anylaw|ott\.law|casemine|courtlistener',re.I); host=lambda u:(re.match(r'https?://([^/:]+)',u or '') or ['',''])[1].lower()
DOB=re.compile(r'(?i)\b(?:D\.?O\.?B\.?|dates? of birth|birth ?date)\b[:\s,)(is]{0,12}(?:\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2},? \d{4})')
def sh(w,k=6): return {hash(tuple(w[i:i+k])) for i in range(max(1,len(w)-k+1))} if w else set()
# ---- what the repository holds since 2000
dirs={c:RP[c]['dir'] for c in CS}; ls=[l.split('\t') for l in git('ls-tree','-r','main','decisions').splitlines()]; old={p:m.split()[2] for m,p in ls}
new2k={p:s for p,s in old.items() if p.split('/')[2]>='2000'}
def blobs(S):
    p=subprocess.Popen(['git','-C',REPO,'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE); import threading
    threading.Thread(target=lambda:(p.stdin.write(('\n'.join(S)+'\n').encode()),p.stdin.close()),daemon=True).start()
    for s in S: n=int(p.stdout.readline().split()[2]); b=p.stdout.read(n); p.stdout.read(1); yield b.decode('utf8','replace')
inv=collections.defaultdict(list); F={}; short=collections.defaultdict(list)
for p,t in zip(new2k,blobs(list(new2k.values()))):
    h,_,b=t.partition('\n---\n'); nm=re.search(r'(?m)^# (.*)$',b); d=re.search(r'decided: "([^"]+)"',h); dk=re.search(r'docket: "([^"]+)"',h); w=W(re.sub(r'(?m)^#+ .*$','',b)); s=sh(w); F[p]=(nm[1] if nm else '',d[1] if d else '',dk[1] if dk else '',s,len(w))
    for x in s:
        if x%8==0: inv[x].append(p)
    short[d[1] if d else ''].append(p)
# ---- what we hold
I={}
for l in open('y2k/final_index.tsv',encoding='utf8'):
    a=l.rstrip('\n').split('\t')
    if a[1] in CS and not a[8] and a[6] in('opinion','order') and a[2][:4]>='2000': I[a[0]]=a
blk={}; slugs={}; A={l.split('\t',1)[0]:l.rstrip('\n').split('\t') for l in open('y2k/final_index.tsv',encoding='utf8')}; DN=lambda d:re.sub(r'^(nos?|docket|cause)+','',re.sub(r'[^a-z0-9]','',d.lower())); bd=set()
for l in open('pub/blocked.tsv',encoding='utf8'):
    a=l.rstrip('\n').split('\t'); 
    if a[0] in I: blk[a[0]]=blk.get(a[0]) or a[1]=='t'; slugs[a[0]]=a[4]
    x=A.get(a[0])
    if a[1]=='t' and x and x[1] in CS: # a private ruling stays private in every copy: the copy we kept, and the same docket from another source
        k=x
        for _ in range(5):
            if not k[8]: break
            k=A.get(k[8],k)
        blk[k[0]]=True; len(DN(x[3]))>3 and bd.add((x[1],DN(x[3])))
MAP=json.load(open('pub/map.json')); cit=collections.defaultdict(list)
for l in open('pub/cites.tsv',encoding='utf8'):
    a=l.rstrip('\n').split('\t')
    if a[0] in I: cit[a[0]].append(a[1])
rows=collections.defaultdict(list)
for c in CS:
    for l in gzip.open(f'y2k/final/{c}.jsonl.gz','rt',encoding='utf8'):
        r=json.loads(l); k=r['case'] if r['case'] in I or r['case'].isdigit() else r['id']
        if k in I: rows[k].append(r)
HD={'010combined':'Opinion','015unamimous':'Unanimous opinion','020lead':'Majority','025plurality':'Plurality','030concurrence':'Concurrence','035concurrenceinpart':'Concurrence in part','040dissent':'Dissent','050addendum':'Addendum','070rehearing':'Rehearing'}
rk=json.load(open('pub/robots_ok.json')) if os.path.exists('pub/robots_ok.json') else []; rk=set(rk)
HAVE={l.split('\t')[0]:l.split('\t')[1] for l in '\n'.join(git('show','main:'+x) for x in git('ls-tree','--name-only','main').split() if x.startswith('decision-index')).split('\n') if re.match(r'(?:cl|ls)-\w+\t',l)} # rulings an earlier run added
n=collections.Counter(); add=[]; log=open(f'pub/log/{NAME}.tsv','w',encoding='utf8')
say=lambda i,w,x='':(n.update([w]),log.write(f'{i}\t{I[i][1]}\t{I[i][2]}\t{w}\t{x}\n'))
for i,a in I.items():
    R=rows.get(i)
    if not R: say(i,'no text row'); continue
    if i.isdigit() and i not in blk: say(i,'hold: no privacy flag found'); continue
    if blk.get(i) or not i.isdigit() and (a[1],DN(a[3])) in bd: say(i,'hold: kept out of search engines at CourtListener'); continue
    g=f'cl-{i}' if i.isdigit() else 'ls-'+hashlib.sha1(i.encode()).hexdigest()[:12]
    if g in HAVE: say(i,'already public',HAVE[g]); continue
    if i.startswith('cap-'): say(i,'already public'); continue
    if a[7].startswith(HOLD) or any(h in a[7] for h in HOLD): say(i,'hold: private collection'); continue
    if not i.isdigit(): # the address decides, not the label: no republisher's copy, and a court website only where its terms were read
        hs={host(r['url']) for r in R}-{''}
        if any(REPUB.search(h) for h in hs): say(i,"hold: a republisher's copy"); continue
        if a[7].startswith(SITE+('Common Crawl',)) and (not any(h.endswith(tuple(CLEAR.get(a[1],['-']))) for h in hs) or any(not h.endswith(tuple(CLEAR[a[1]])) for h in hs)) and not (not hs and a[1] in CLEAR and not a[7].startswith('court site')): say(i,'hold: court website, terms not cleared'); continue
    if a[7].startswith('Common Crawl') and i not in rk: say(i,'hold: robots rules not known'); continue
    R.sort(key=lambda r:r['type']); txt='\n'.join(r['text'] for r in R)
    if SSN.search(txt): say(i,'hold: social security number'); continue
    if DOB.search(txt): say(i,'hold: a date of birth'); continue
    if PUBL.search(txt) or SEAL.search(txt[:3000]): say(i,'hold: publisher notice or seal'); continue
    if txt.count('\ufffd')>20: say(i,'hold: damaged text'); continue
    w=W(txt); s=sh(w); hit=''
    if len(w)<3: say(i,'hold: no words'); continue
    c=collections.Counter(p for x in s if x%8==0 for p in inv.get(x,()))
    for p in [p for p,_ in c.most_common(4)]+[q.split('/',1)[1] for q in MAP.get(i,())]+(short.get(a[2],[]) if len(w)<120 else []):
        if p not in F: continue
        nm,d,dk,t,k=F[p]; same=len(s&t)/max(1,min(len(s),len(t))); x,y=set(NN(nm)),set(NN(a[4])); name=len(x&y)/max(1,min(len(x),len(y))); dq=bool(set(re.findall(r'\d{2,}',dk))&set(re.findall(r'\d{2,}',a[3])))
        # the same ruling: the same words in a text of some length; or the same case on the same day with the docket or much of the text
        cov=len(s&t)/max(1,len(s)) # how much of our text the file has: a one-line table entry, a stock order or an earlier version is not this ruling
        if len(w)>=150 and not (cov>=.6 or (name>=.5 and cov>=.3)): continue
        if (same>=.6 and min(len(w),k)>=120 and min(len(w),k)/max(len(w),k)>.25) or (same>=.5 and name>=.5 and abs((datetime.date.fromisoformat((d+'-01-01')[:10])-datetime.date.fromisoformat(a[2])).days)<=31) or (d==a[2] and name>=.5 and (dq or same>=.2)): hit=p; break
    if hit: say(i,'already public',hit); continue
    add.append((a[2],i,a,R,w))
add.sort(key=lambda x:(x[0],x[1])); print(NAME,len(I),'held;',dict(n),'; to add',len(add))
# ---- the files and commits
CN={c:None for c in CS}; 
for p in new2k:
    for c in CS:
        if CN[c] is None and p.split('/')[1]==dirs[c]: CN[c]=re.search(r'(?m)^court: "([^"]+)"',next(blobs([new2k[p]])))[1]
cc=collections.Counter(x for _,i,*_ in add for x in cit.get(i,())); used={p.lower() for p in old}; idx=[]; ST={'Published':'published','Unpublished':'unpublished','Errata':'errata','Separate':'separate opinion','In-chambers':'in chambers','Relating-to':'relating to orders','Unknown':'unknown'}
SRC=lambda i,a:('CourtListener bulk data of 31 December 2026 (Free Law Project), free of known copyright restrictions' if i.isdigit() else 'US-LegalKit, Hugging Face, https://huggingface.co/datasets/HFforLegal/case-law (CC BY 4.0)' if 'LegalKit' in a[7] else 'world_caselaw dataset, marked public domain' if 'world_caselaw' in a[7] else 'Common Crawl copy of the court website' if 'Common Crawl' in a[7] else 'the court\'s own website or docket')
def commits():
    w=[]; prev=BASE
    yield b'feature done\nreset refs/heads/build\nfrom %s\n\n'%BASE.encode()
    for day,i,a,R,_ in add:
        court=CN[a[1]]; C=sorted(set(cit.get(i,())),key=lambda c:(cc[c]>1,'WL' in c or 'LEXIS' in c,len(c),c)); cite=next((c for c in C if 'LEXIS' not in c and 'WL' not in c),None); docket=re.sub(r'^\s*(?:Nos?\.|Docket\s+(?:No\.?)?)\s*','',a[3]).strip(); ident=f'cl-{i}' if i.isdigit() else 'ls-'+hashlib.sha1(i.encode()).hexdigest()[:12]
        key=(slug(cite) if cite else (slug(docket)[:48].strip('-') or 'order')); p=f'decisions/{dirs[a[1]]}/{day[:4]}/{key}.md'
        if not cite or cc[cite]>1 or p.lower() in used: p=f'decisions/{dirs[a[1]]}/{day[:4]}/{key}--{ident}.md'
        assert p.lower() not in used,p; used.add(p.lower())
        url=f'https://www.courtlistener.com/opinion/{i}/{slugs.get(i) or "x"}/' if i.isdigit() else next((r['url'] for r in R if r['url'].startswith('http')),'')
        st=ST.get(R[0]['status'],None) if i.isdigit() else None
        fm=dict(court=court,docket=docket or None,decided=day,citations=C or None,precedential_status=st,precedential_note='as CourtListener records it' if st else None,source_url=url or None,court_url=next((r['url'] for r in R if r['url'].startswith('http') and r['url']!=url),None),source=SRC(i,a),cl_id=int(i) if i.isdigit() else None)
        L=['---']+[f'{k}: {json.dumps(v,ensure_ascii=False)}' for k,v in fm.items() if v not in(None,'',[])]+['---','',f'# {a[4].strip() or docket or ident}','']
        for r in R: h=HD.get(r['type'],'Order' if a[6]=='order' else 'Opinion'); h='Order' if h=='Opinion' and a[6]=='order' else h; L+=[f"## {h}"+(f" ({r['author'].strip()})" if 0<len(r['author'].strip())<=80 and chr(10) not in r['author'].strip() else ''),'',r['text'].replace('\r\n','\n').replace('\x00','').strip(),'']
        body='\n'.join(L).encode('utf8'); ats=int(datetime.datetime.fromisoformat(day+'T17:00:00+00:00').timestamp()); lab=cite or docket or ident
        au=re.sub(r'[<>\n]','',f'{court} {lab}')[:200]; em=(slug(lab).lower()[:60].strip('-') or ident)+'@caselaw.invalid'; tr=['Kind: court',f'In-force: {day}',f'Decided: {day}',f'Court: {court}']+([f'Docket: {docket}'] if docket else [])+[f'Citation: {c}' for c in C[:6]]+([f'Source: {url}'] if url else [f'Source: {SRC(i,a)}'])
        msg=(re.sub(r'\s+',' ',f'{a[4].strip()}, {lab}')[:200]+'\n\n'+'\n'.join(re.sub(r'\s+',' ',x) for x in tr)+'\n').encode('utf8')
        idx.extend((re.sub(r'\s+',' ',x),p) for x in {*C,*([docket] if re.search(r'\d',docket) and len(docket)<=80 else []),ident})
        yield b'commit refs/heads/build\nauthor %s <%s> %d -0500\ncommitter Lexifina <corpus@lexifina.com> %d -0500\ndata %d\n%s\nM 100644 inline %s\ndata %d\n%s\n'%(au.encode('utf8'),em.encode(),ats,ats,len(msg),msg,p.encode('utf8'),len(body),body)
    yield b'done\n'
if not DRY and add:
    fi=subprocess.Popen(['git','-C',REPO,'fast-import','--quiet','--done','--force'],stdin=subprocess.PIPE)
    for b in commits(): fi.stdin.write(b)
    fi.stdin.close(); assert fi.wait()==0
    json.dump(dict(base=BASE,added=len(add),by=collections.Counter(SRC(i,a) for _,i,a,*_ in add),last=max(x[0] for x in add),n=n,idx=idx,courts={c:[CN[c],sum(a[1]==c for _,_,a,*_ in add)] for c in CS}),open(f'pub/log/{NAME}.json','w')); print('commits',git('rev-list','--count',f'{BASE}..build').strip())
else:
    for _,i,a,R,w in add[:6]: print(i,a[2],a[4],len(w))
