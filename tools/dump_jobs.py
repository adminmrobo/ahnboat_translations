# 저장소 폴더에서 실행: 모든 언어의 번역 묶음 요청(params)을 JSONL로 내보냄
import sys,json,os
sys.argv=['x'];sys.path.insert(0,'langpack')
import api_translate as A
langs=sys.stdin.read().split() or A.LANGS
jobs=A.collect(langs)
for cid,(L,name,p,tier) in jobs.items():
    p['model']='claude-haiku-5-5'; p['thinking']={'type':'disabled'}; p['max_tokens']=32000
    print(json.dumps({'cid':cid,'L':L,'name':name,'params':p},ensure_ascii=False))
