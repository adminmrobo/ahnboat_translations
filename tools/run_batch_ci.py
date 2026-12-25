"""GitHub Actions에서 번역 일괄 요청을 보내고 결과를 저장소에 남긴다.
사용: python tools/run_batch_ci.py batch_jobs/requests_XXXX.jsonl.gz  (ANTHROPIC_API_KEY 필요)"""
import gzip, json, os, sys, time
import anthropic
src = sys.argv[1]; tag = os.path.basename(src).split('.')[0].replace('requests_', '')
state_p = f'batch_jobs/state_{tag}.json'; out_p = f'batch_jobs/results_{tag}.jsonl.gz'
c = anthropic.Anthropic()
try:
    c.messages.create(model='claude-haiku-5-5', max_tokens=5, messages=[{'role': 'user', 'content': 'hi'}])
    print('시험 요청 OK')
except Exception as e:
    sys.exit('시험 요청 실패: %s' % str(e)[:300])
if os.path.exists('batch_jobs/cancel.txt'):   # 멈춰 버린 일괄 요청 취소
    for bid in open('batch_jobs/cancel.txt').read().split():
        try: c.messages.batches.cancel(bid); print('취소', bid)
        except Exception as e: print('취소 실패', bid, str(e)[:120])
    os.remove('batch_jobs/cancel.txt')
st = json.load(open(state_p)) if os.path.exists(state_p) else {'batches': []}
if not st['batches']:
    reqs = [json.loads(l) for l in gzip.open(src, 'rt', encoding='utf-8') if l.strip()]
    for i in range(0, len(reqs), 1000):
        b = c.messages.batches.create(requests=reqs[i:i + 1000]); st['batches'].append(b.id)
        print('보냄', b.id, len(reqs[i:i + 1000]), flush=True)
    json.dump(st, open(state_p, 'w'))
deadline = time.time() + float(os.environ.get('WAIT_MIN', '320')) * 60
while True:
    s = [c.messages.batches.retrieve(b) for b in st['batches']]
    print(time.strftime('%H:%M'), [(x.processing_status, x.request_counts.succeeded, x.request_counts.processing) for x in s], flush=True)
    if all(x.processing_status == 'ended' for x in s): break
    if time.time() > deadline: sys.exit('아직 처리 중 — 다시 실행하면 이어서 기다림')
    time.sleep(60)
n = 0
with gzip.open(out_p, 'wt', encoding='utf-8') as f:
    for b in st['batches']:
        for r in c.messages.batches.results(b):
            f.write(json.dumps(r.model_dump(mode='json'), ensure_ascii=False) + '\n'); n += 1
print('결과', n, '→', out_p)
