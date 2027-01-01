#!/usr/bin/env python3
"""번역 배우기 — 저장소에 이미 올라가 있는 외국어판에서 번역을 거꾸로 읽어 번역 메모리(repos/<저장소>/tm)에 넣는다.

이 도구 밖에서(사람이나 AI가 저장소에서 직접) 번역해 넣은 글은 번역 메모리에 없다. 그래서 다시 조립하면
한국어로 돌아갈 수 있다. keep_translated.py가 본문은 되살리지만 README와 스크립트 속 글은 되살리지 못한다.

하는 일
  1. 한국어 원본과 외국어판을 언어팩과 같은 방법으로 조각내어 같은 자리끼리 짝짓는다 (API를 부르지 않는다)
  2. 메모리에 없는 문장만 넣는다. 한글이 남았거나 자리표시({0})가 다른 짝은 넣지 않는다
     --prefer-live: 메모리와 올라간 번역이 다르면 올라간 쪽으로 바꾼다
번역판을 저장소에서 직접 고쳤다면, '한 번에 올리기' 전에 이것을 먼저 돌린다.

  python3 tools/learn_tm.py 저장소이름 저장소폴더 [--prefer-live] [--dry]
"""
import collections, difflib, json, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HG = re.compile('[가-힣ㄱ-ㅎㅏ-ㅣ]')
ANY = re.compile(r'(?s).')


def load_pack(name, repo):
    """언어팩을 임시 폴더에서 이 저장소의 설정으로 연다 (저장소에는 아무것도 쓰지 않는다)"""
    tmp = tempfile.mkdtemp(prefix='learn_')
    lp = os.path.join(tmp, 'langpack')
    shutil.copytree(os.path.join(HERE, 'langpack'), lp)
    cfg = json.load(open(os.path.join(ROOT, 'repos', name, 'config.json'), encoding='utf-8'))
    cfg['projectDir'] = os.path.abspath(repo)
    cfg['distDir'] = 'dist_lp_tmp'
    json.dump(cfg, open(os.path.join(lp, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    sys.path.insert(0, lp)
    import langpack as P
    return P, tmp


def pieces(P, text, page=None, md=False):
    """[(짝짓기 표식, 열쇠, 종류)] — 한글이 없는 글까지 모두 뽑아 두 언어의 순서를 맞춘다"""
    U = P.Units()
    P.HANGUL = ANY
    P.NOJS_NOW[0] = page in P.NOJS_PAGES
    try:
        sp = P.extract_md(text, U) if md else P.extract_page(text, U)
    finally:
        P.HANGUL = HG
        P.NOJS_NOW[0] = False
    by = {u['id']: u for u in U.list()}
    out = []
    for s, e, kind, uid, extra in sp:
        if kind in ('data', 'json', 'jattr'):
            out.append(((kind,), (kind, uid, text[s:e]), kind)); continue
        before = re.sub(r'\s+', '', re.split('["\'`]', text[max(0, s - 40):s])[-1])[-6:] if kind in ('js', 'jsx') else \
            ' '.join(re.findall(r'<(/?\w+)', text[max(0, s - 200):s])[-1:])
        if md:
            before = re.sub(r'[^|#>*-]', '', text[text.rfind('\n', 0, s) + 1:s])
        before = re.sub(r'[^\x00-\x7f]', '', before) if kind in ('js', 'jsx') else before
        out.append(((kind, before), extra if kind == 'jsx' else (by[uid], extra), kind))
    return out


def nested(P, a, b, put):
    """템플릿 식 안에 겹쳐 든 문자열"""
    if len(a) != len(b):
        return
    for x, y in zip(a, b):
        p, q = P.js_strings(x, 0), P.js_strings(y, 0)
        if len(p) != len(q):
            continue
        for m, n in zip(p, q):
            put(m[3], n[3], 'js')
            nested(P, m[4], n[4], put)


def walk(x, y, put):
    if isinstance(x, str) and isinstance(y, str):
        put(x, y, 'json')
    elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
        for p, q in zip(x, y):
            walk(p, q, put)
    elif isinstance(x, dict) and isinstance(y, dict):
        for k in x:
            if k in y:
                walk(x[k], y[k], put)


def unq(s):
    return s.replace('&quot;', '"').replace('&#39;', "'").replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')


def match(P, A, B, L, put):
    sm = difflib.SequenceMatcher(None, [x[0] for x in A], [x[0] for x in B], autojunk=False)
    for op, i, i2, j, j2 in sm.get_opcodes():
        if op != 'equal':
            continue
        for (_, u, k), (_, v, k2) in zip(A[i:i2], B[j:j2]):
            if k != k2:
                continue
            if k in ('data', 'json', 'jattr'):
                try:
                    x, y = (json.loads(unq(t) if k == 'jattr' else t) for t in (u[2], v[2]))
                except ValueError:
                    continue
                if k != 'data':
                    walk(x, y, put)
                elif 'nodes' in x:
                    byid = {n.get('id'): n for n in y.get('nodes', [])}
                    for n in x['nodes']:
                        for f in ('label', 'definition'):
                            p, q = n.get(f), byid.get(n.get('id'), {}).get(f)
                            if isinstance(p, dict) and isinstance(q, dict) and p.get('ko') == q.get('ko'):
                                put(p.get('ko', ''), q.get(L, ''), 'kg')
                else:
                    for f in P.CFG.get('metaFields', ['title', 'series']):
                        walk(x.get(f), y.get(f), lambda a, b, c: put(a, b, 'kg'))
            elif k == 'jsx':
                nested(P, u['exprs'], v['exprs'], put)
            else:
                put(P.tmkey(u[0]), v[0]['t'], u[0].get('ctx', ''))
                if k == 'js' and u[1] and v[1]:
                    nested(P, u[1].get('exprs') or [], v[1].get('exprs') or [], put)


def norm(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>|[\\"\'“”‘’«»]', '', s)).strip()


def readme_part(t, L):
    m = re.search(r'<a id="%s"></a>\n*(.*?)(?=\n---\s*\n+<a id="|\Z)' % L, t, re.S)
    return m.group(1) if m else ''


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    live, dry = '--prefer-live' in sys.argv, '--dry' in sys.argv
    name, repo = args
    P, tmp = load_pack(name, repo)
    try:
        for L in P.LANGS:
            warn, seq = collections.Counter(), []
            tp = os.path.join(ROOT, 'repos', name, 'tm', L + '.json')
            raw = open(tp, encoding='utf-8').read()
            tm = json.loads(raw)

            def put(ko, tr, ctx):
                if not ko or not HG.search(ko) or not isinstance(tr, str) or ko in P.CFG.get('skipStrings', []):
                    return
                if '\\' not in ko:                      # 스크립트 안에서 붙은 따옴표 앞 역빗금은 조립 때 다시 붙는다
                    tr = re.sub(r'\\(["\'`])', r'\1', tr)
                if ctx == 'md':                        # 언어별 페이지 링크는 조립 때 다시 바뀐다
                    tr = tr.replace('.%s.html' % L, '.html')
                bad = P.check_one(ko.split('\u0001')[0], tr, L, ctx)
                stop = [b for b in bad if b in ('빈 번역', '한글 남음', '자리표시', '다른 언어로 번역됨')]
                if stop:
                    warn[stop[0]] += 1
                    return
                seq.append((ko, tr, not bad))
            for p in P.pages():
                f = P.out_name(p, L)
                f = f if os.path.isabs(f) else os.path.join(P.PROJ, f)
                if not os.path.exists(f):
                    warn['외국어판 없음'] += 1; continue
                r = P.rel(p).replace(os.sep, '/')
                match(P, pieces(P, P.strip_previous(P.load(p)), r), pieces(P, P.strip_previous(P.load(f)), r), L, put)
            if P.CFG.get('readme') and os.path.exists(P.readme_path()):
                tr = readme_part(P.load(P.readme_path()), L)
                if tr:
                    match(P, pieces(P, P.readme_source(), md=True), pieces(P, tr, md=True), L, put)
            # 자리가 밀린 짝을 거른다: 앞뒤에서 가장 가까운 '이미 아는 문장'의 번역이 메모리와 같을 때만 믿는다.
            # 짧은 낱말은 자리마다 번역이 달라 근거로 쓰지 않는다
            # (한쪽만 같으면 숫자·태그·이스케이프 검사까지 모두 통과해야 한다)
            ok = [None if k not in tm or len(k) < 8 else norm(tm[k]) == norm(v) for k, v, _ in seq]
            back, fwd, last = [], [], True
            for x in ok:
                last = last if x is None else x
                back.append(last)
            last = True
            for x in reversed(ok):
                last = last if x is None else x
                fwd.append(last)
            fwd.reverse()
            votes = collections.defaultdict(collections.Counter)
            for (k, v, clean), x, a, b in zip(seq, ok, back, fwd):
                if k not in tm and not (a and b or clean and (a or b)):
                    warn['자리가 밀린 듯함'] += 1; continue
                votes[k][v] += 1
            new = {k: c.most_common(1)[0][0] for k, c in votes.items() if k not in tm}
            diff = {k: c.most_common(1)[0][0] for k, c in votes.items() if k in tm and tm[k] not in c}
            print('%s: 짝 %d · 새로 배움 %d · 메모리와 다름 %d%s · 넣지 않음 %s' % (L, len(votes), len(new), len(diff), ' (바꿈)' if live else '', dict(warn)))
            if os.environ.get('SHOW'):
                for k, v in list(diff.items())[:int(os.environ['SHOW'])]:
                    print('   ', repr(k[:90]), '\n      메모리', repr(tm[k][:90]), '\n      올라감', repr(v[:90]))
            if os.environ.get('NEW'):
                json.dump(new, open(os.environ['NEW'] + '.%s.%s.json' % (name, L), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            tm.update(new)
            if live:
                tm.update(diff)
            if not dry:
                sep = (',', ':') if '\n' not in raw and '": "' not in raw[:2000] else None
                json.dump(tm, open(tp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0 if '\n' in raw else None, separators=sep)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
