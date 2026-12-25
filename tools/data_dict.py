"""바깥 JSON(catalog.json 등)에 든 화면 글을 옮기는 언어별 사전 만들기.

repos/<저장소>/data_dict.json 예:
  {"out":"i18n/{L}.json","files":{"catalog.json":["alt","style"],"taxonomy.json":["name"]},"parts":{"catalog.json":["prompt_source"]}}
- files: 그 이름의 열쇠에 든 한글 문자열 전체를 한 단위로 옮긴다.
- parts: 파일 경로가 섞인 문자열이라, 그 안의 한글 설명 조각만 옮긴다.
원본 JSON은 고치지 않는다. 번역이 없는 글(새로 더한 그림 등)은 사전에 없으므로 화면에 한국어로 보인다.
"""
import html, json, os, re
H = re.compile('[가-힣]')


def part_list(v):
    out = [m for m in re.findall(r'\(([^()]*[가-힣][^()]*)\)', v)]
    out = [re.split(r'\s+\S*images/', x)[0] for x in out]
    m = re.match(r'(원본 그림) ', v)
    if m: out.append(m.group(1))
    m = re.search(r'— ([^()]*[가-힣][^()]*)$', v)
    if m: out.append(m.group(1))
    return [x.strip() for x in out if x.strip()]


def strings(root, spec):
    full, parts = set(), set()
    def walk(o, keys, take):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in keys and isinstance(v, str):
                    if H.search(v): take(v)
                elif not isinstance(v, str): walk(v, keys, take)
        elif isinstance(o, list):
            for v in o:
                if not isinstance(v, str): walk(v, keys, take)
    for kind, take in (('files', full.add), ('parts', lambda v: parts.update(part_list(v)))):
        for f, keys in spec.get(kind, {}).items():
            walk(json.load(open(os.path.join(root, f), encoding='utf-8')), set(keys), take)
    return full, parts


def unit(s):   # 번역 메모리의 열쇠 모양
    return re.sub(r'\s+', ' ', html.escape(html.unescape(s), quote=False)).strip()


def source_page(root, spec):
    a, b = strings(root, spec)
    us = sorted({unit(s) for s in a | b})
    return ('<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>x</title></head><body>\n'
            + '\n'.join('<p>%s</p>' % u for u in us) + '\n</body></html>'), len(us)


def write(root, spec, tms):
    """tms: {언어: 번역 메모리}. 언어별 사전을 쓰고 빠진 단위 수를 돌려준다."""
    a, b = strings(root, spec); miss = {}
    for L, tm in tms.items():
        get = lambda s: html.unescape(tm[unit(s)]) if unit(s) in tm else None
        d = {'s': {s: get(s) for s in sorted(a) if get(s)}, 'p': [[s, get(s)] for s in sorted(b, key=lambda x: (-len(x), x)) if get(s)]}
        miss[L] = len(a) + len(b) - len(d['s']) - len(d['p'])
        f = os.path.join(root, spec['out'].replace('{L}', L)); os.makedirs(os.path.dirname(f), exist_ok=True)
        json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return miss
