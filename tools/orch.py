"""전 저장소 번역 일괄 처리: submit / status / collect"""
import sys,json,os,subprocess,glob,time
import anthropic
ROOT='/home/claude/tr'; ST='/home/claude/trbatch/state.json'
PRICE={'claude-haiku-5-5':(0.05,0.25),'claude-sonnet-5-5':(1,5)}   # Batch $/MTok
def st(): return json.load(open(ST)) if os.path.exists(ST) else {'batches':[],'repos':[]}
def save(s): json.dump(s,open(ST,'w'),ensure_ascii=False,indent=1)
def client():
    os.environ['ANTHROPIC_API_KEY']=open('/home/claude/.anthropic_key').read().strip(); return anthropic.Anthropic()
def ok_repos():
    S=json.load(open('/home/claude/tr_stats.json')); return sorted(k for k,v in S.items() if not any(v['rc'].values()))
def submit(langs, tag, repos=None):
    s=st(); repos=repos or ok_repos(); c=client()
    if not s['repos']: s['repos']=repos
    reqs=[];m={}
    for i,r in enumerate(s['repos']):
        if r not in repos: continue
        out=subprocess.run(['python3','/home/claude/trbatch/dump_jobs.py'],input=' '.join(langs),cwd=f'{ROOT}/{r}',capture_output=True,text=True)
        if out.returncode: print('dump 실패',r,out.stderr[-300:]); continue
        for line in out.stdout.splitlines():
            j=json.loads(line); cid='r%03d-%s'%(i,j['cid'])
            reqs.append({'custom_id':cid,'params':j['params']}); m[cid]=[r,j['L'],j['name']]
    print('요청',len(reqs))
    for k in range(0,len(reqs),3000):
        part=reqs[k:k+3000]
        b=c.messages.batches.create(requests=part)
        s['batches'].append({'id':b.id,'tag':tag,'n':len(part),'map':{x['custom_id']:m[x['custom_id']] for x in part},'collected':False})
        save(s); print('batch',b.id,len(part))
def status():
    s=st(); c=client()
    for b in s['batches']:
        x=c.messages.batches.retrieve(b['id']); print(b['tag'],b['id'],x.processing_status,x.request_counts,'수거' if b['collected'] else '')
def cost_so_far():
    tot=0
    for f in glob.glob(f'{ROOT}/*/langpack/work/cost.csv'):
        for line in open(f):
            p=line.strip().split(',')
            if len(p)<13 or p[6] not in PRICE: continue
            pr=PRICE[p[6]]; batch='batch' in p[7]; k=1 if batch else 2
            i,o,cw,cr=map(int,p[9:13]); tot+=(i*pr[0]+cw*pr[0]*1.25+cr*pr[0]*0.1+o*pr[1])*k/1e6
    return tot
def collect():
    s=st(); c=client()
    for b in s['batches']:
        if b['collected']: continue
        x=c.messages.batches.retrieve(b['id'])
        if x.processing_status!='ended': print('대기',b['id']); continue
        res={}
        for r in c.messages.batches.results(b['id']):
            repo,L,name=b['map'][r.custom_id]
            if r.result.type=='succeeded':
                m=r.result.message; t=''.join(getattr(k,'text','') for k in m.content if getattr(k,'type','')=='text')
                u=m.usage; usage={'input_tokens':u.input_tokens,'output_tokens':u.output_tokens,'cache_write_tokens':u.cache_creation_input_tokens or 0,'cache_read_tokens':u.cache_read_input_tokens or 0}
                res.setdefault(repo,[]).append((L,name,t,usage,m.model,m.stop_reason))
            else: res.setdefault(repo,[]).append((L,name,'',{'input_tokens':0,'output_tokens':0,'cache_write_tokens':0,'cache_read_tokens':0},'',r.result.type))
        for repo,items in res.items():
            json.dump(items,open(f'{ROOT}/{repo}/langpack/work/_batch_in.json','w'),ensure_ascii=False)
            out=subprocess.run(['python3','-c','''
import sys,json,os;sys.argv=["x"];sys.path.insert(0,"langpack")
import langpack as LP
for L,name,t,u,model,stop in json.load(open(os.path.join(LP.WORK,"_batch_in.json"))):
    cid=name[:-5]; out=os.path.join(LP.WORK,cid+".out.json"); open(out,"w",encoding="utf-8").write(t)
    u["total"]=sum(u.values()); LP.cost_add(L,name,u["total"],1,model or "fail",runner="api-batch",usage={k:u[k] for k in u if k!="total"})
    if t: LP.check(L,out,name)
'''],cwd=f'{ROOT}/{repo}',capture_output=True,text=True)
            if out.returncode: print('수거 실패',repo,out.stderr[-400:])
        b['collected']=True; save(s); print('수거',b['id'],len(res),'저장소')
    print('누적 비용 $%.2f'%cost_so_far())
if __name__=='__main__':
    a=sys.argv[1]
    if a=='submit':
        rl=json.load(open(sys.argv[4])) if len(sys.argv)>4 else None
        for L in sys.argv[3].split(','): submit([L],sys.argv[2]+'-'+L,rl)
    elif a=='status': status()
    elif a=='collect': collect()
    elif a=='cost': print('$%.2f'%cost_so_far())

# ---------- 재시도 (실패 문장만, Sonnet) ----------
DUMP_RETRY='''
import sys,json,os,glob;sys.argv=["x"];sys.path.insert(0,"langpack")
import api_translate as A, langpack as LP
fs=sorted(f for f in glob.glob(os.path.join(LP.WORK,"retry_*.json")) if not f.endswith(".out.json"))
if fs:
    f=fs[-1]; tasks=json.load(open(f,encoding="utf-8"))["tasks"]
    for L,t in tasks.items():
        p={"model":"claude-sonnet-5-5","max_tokens":32000,"thinking":{"type":"between_tools"},"system":A.system_blocks(L),
           "messages":[{"role":"user","content":json.dumps({"lang":L,**t},ensure_ascii=False,indent=0)}]}
        print(json.dumps({"cid":"retry_"+L,"L":L,"name":os.path.basename(f),"params":p},ensure_ascii=False))
'''
def submit_retry(tag):
    s=st(); c=client(); reqs=[]; m={}
    for i,r in enumerate(s['repos']):
        d=f'{ROOT}/{r}'
        subprocess.run(['python3','langpack/langpack.py','retry'],cwd=d,capture_output=True,text=True)
        out=subprocess.run(['python3','-c',DUMP_RETRY],cwd=d,capture_output=True,text=True)
        for line in out.stdout.splitlines():
            j=json.loads(line); cid='r%03d-%s'%(i,j['cid']); reqs.append({'custom_id':cid,'params':j['params']}); m[cid]=[r,j['L'],j['name']]
    print('재시도 요청',len(reqs))
    if reqs:
        b=c.messages.batches.create(requests=reqs)
        s['batches'].append({'id':b.id,'tag':tag,'n':len(reqs),'map':m,'collected':False,'retry':True}); save(s); print('batch',b.id)
COLLECT_RETRY='''
import sys,json,os;sys.argv=["x"];sys.path.insert(0,"langpack")
import langpack as LP
items=json.load(open(os.path.join(LP.WORK,"_retry_in.json")))
f=os.path.join(LP.WORK,items[0][1]); outs={}
for L,name,t,u,model,stop in items:
    outs[L]=LP.read_out_text(t) if t else {}
    u["total"]=sum(u.values()); LP.cost_add(L,name,u["total"],1,model or "fail",runner="api-retry-batch",usage={k:u[k] for k in u if k!="total"})
out=f[:-5]+".out.json"; json.dump(outs,open(out,"w",encoding="utf-8"),ensure_ascii=False,indent=0); LP.check_retry(out)
'''
def collect_retry():
    s=st(); c=client()
    for b in s['batches']:
        if b['collected'] or not b.get('retry'): continue
        x=c.messages.batches.retrieve(b['id'])
        if x.processing_status!='ended': print('대기',b['id']); continue
        res={}
        for r in c.messages.batches.results(b['id']):
            repo,L,name=b['map'][r.custom_id]
            if r.result.type=='succeeded':
                mm=r.result.message; t=''.join(getattr(k,'text','') for k in mm.content if getattr(k,'type','')=='text'); u=mm.usage
                res.setdefault(repo,[]).append((L,name,t,{'input_tokens':u.input_tokens,'output_tokens':u.output_tokens,'cache_write_tokens':u.cache_creation_input_tokens or 0,'cache_read_tokens':u.cache_read_input_tokens or 0},mm.model,mm.stop_reason))
        for repo,items in res.items():
            json.dump(items,open(f'{ROOT}/{repo}/langpack/work/_retry_in.json','w'),ensure_ascii=False)
            o=subprocess.run(['python3','-c',COLLECT_RETRY],cwd=f'{ROOT}/{repo}',capture_output=True,text=True)
            if o.returncode: print('재시도 수거 실패',repo,o.stderr[-300:])
        b['collected']=True; save(s); print('재시도 수거',len(res))
    print('누적 비용 $%.2f'%cost_so_far())
if __name__=='__main__' and sys.argv[1] in ('submit_retry','collect_retry'):
    (submit_retry if sys.argv[1]=='submit_retry' else collect_retry)(*sys.argv[2:])
