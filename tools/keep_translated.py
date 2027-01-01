#!/usr/bin/env python3
"""번역 지키기 — 새로 조립한 외국어판에 한국어로 남은 글을, 저장소의 예전 외국어판에 있던 번역으로 채운다.

2026-12-25 사고: '구조 분해' 안내, '런웨이' 카드처럼 이 도구 밖에서 번역해 넣은 글은 번역 메모리에 없다.
그래서 다시 조립할 때 한국어로 돌아갔고, 이미 있던 번역을 덮었다.

하는 일
  1. 외국어 페이지가 바뀐 커밋을 새것부터 몇 개 보며, 그 시점의 한국어 원본과 외국어판을 자리끼리 짝짓는다
     (바깥 태그 순서가 똑같을 때만. 다르면 <!-- 이름:link --> 같은 표시 구역끼리만 짝짓는다)
  2. 새 외국어판에 남은 한국어 글이 그 짝에 **글자까지 똑같이** 있으면 예전 번역을 넣는다. 원문이 바뀐 문장은 채우지 않는다
  3. 표시 구역은 한국어 원본이 예전과 같으면 통째로 되살린다 (구역 안의 외국어 페이지 링크까지 함께)
API를 부르지 않으므로 비용이 들지 않는다.

  python3 tools/keep_translated.py 저장소폴더   # 이미 덮인 저장소를 그 자리에서 고치기 (전체 기록이 있는 복제본)
"""
import glob, os, re, subprocess, sys

HG = re.compile('[가-힣]')
CUT = re.compile(r'(<(?:script|style)\b.*?</(?:script|style)\s*>|<!--.*?-->|<[^>]+>)', re.S | re.I)
BLOCK = re.compile(r'<!-- ([\w-]+:[\w-]+) -->.*?<!-- /\1 -->', re.S)
ATTR = re.compile(r'\s([\w-]+)="([^"]*)"')
INLINE = re.compile(r'</?(?:a|b|i|em|strong|span|code|small|sub|sup|u|s|mark|br|kbd|img|q|abbr|wbr)\b', re.I)
AUTO = ('i18n:', 'lab-kg:')          # 자동 관리 구역은 언어팩이 맡는다
SCRIPT = {'zh': '[\u4e00-\u9fff]', 'ja': '[\u3040-\u30ff\u4e00-\u9fff]', 'ru': '[\u0400-\u04ff]'}
DEPTH = 8                             # 거슬러 볼 커밋 수


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


def split(html):
    """(조각 목록, 화면에 보이는 태그·글 조각의 번호)"""
    a = CUT.split(html)
    return a, [i for i, x in enumerate(a) if x.strip() and not re.match(r'<(?:script|style|!)', x, re.I)]


def regions(html):
    """바깥 태그(문단·항목·구획)로 나눈 [('태그', 조각) | ('글', 조각들)]. <b>·<a>처럼 문장 안에 드는 태그는 문장에 붙여 둔다.
    언어마다 어순이 달라 <b>의 자리가 바뀌므로, 조각이 아니라 문장째로 짝짓기 위해서다."""
    out = []
    for x in CUT.split(html):
        if not x:
            continue
        if re.match(r'<(?:script|style|!)', x, re.I):
            out.append(('제외', x))
        elif x[0] == '<' and not INLINE.match(x):
            out.append(('태그', x))
        elif out and out[-1][0] == '글':
            out[-1][1].append(x)
        else:
            out.append(('글', [x]))
    return out


def outline(R):
    """바깥 태그 순서와, 그 사이에 있는 문장: (태그 목록, 태그 번호 → 그 뒤 문장)"""
    tags, text = [], {}
    for k, v in R:
        if k == '태그':
            tags.append(v)
        elif k == '글' and ''.join(v).strip():
            text.setdefault(len(tags), []).append(v)
    return tags, text


def name_of(tag):
    m = re.match(r'</?[\w-]+', tag)          # '값 < 0.05 …' 처럼 태그가 아닌 부등호는 이름이 없다
    return m.group(0).lower() if m else '<'


def whole(v, i):
    """조각 i가 한 태그의 내용 전부인가 (<span>제목</span>). 문장 토막은 False"""
    a, b = (v[i - 1] if i else ''), (v[i + 1] if i + 1 < len(v) else '')
    return bool(a) and bool(b) and a[0] == '<' and a[1] != '/' and b == '</' + name_of(a)[1:] + '>'


def body(t):
    i = t.find('<body')
    return t[i:] if i >= 0 else t


def right_lang(L, ko, tr):
    """번역으로 쓸 수 있나: 한글이 없고, 긴 글이면 그 언어의 글자가 들어 있어야 한다"""
    if not tr.strip() or HG.search(tr):
        return False
    return L not in SCRIPT or len(norm(ko)) < 8 or bool(re.search(SCRIPT[L], tr))


def text_of(h):
    return re.sub(r'<[^>]+>', '', h)


def attrs(ko, tr, L, M):
    q = dict(ATTR.findall(tr))
    for k, v in ATTR.findall(ko):
        if HG.search(v) and right_lang(L, v, q.get(k, '')):
            M.setdefault(norm(v), q[k])


def pair(ko, tr, L, M):
    """같은 자리의 한국어 문장과 번역을 M에 모은다. 먼저 넣은 것(새 커밋)이 이긴다"""
    (a, x), (b, y) = outline(regions(ko)), outline(regions(tr))
    if [name_of(t) for t in a] != [name_of(t) for t in b]:
        return False
    for p, q in zip(a, b):
        if HG.search(p):
            attrs(p, q, L, M)
    for k in x:
        if len(x[k]) != len(y.get(k, [])):
            continue
        for v, w in zip(x[k], y[k]):
            h, g = ''.join(v), ''.join(w)
            if HG.search(text_of(h)) and right_lang(L, text_of(h), text_of(g)) and not any(HG.search(z) for _, z in ATTR.findall(g)):
                M.setdefault(norm(h), g.strip())
            v, w = [s for s in v if s.strip()], [s for s in w if s.strip()]
            if [s[0] == '<' and name_of(s) for s in v] == [s[0] == '<' and name_of(s) for s in w]:
                for i, s in enumerate(v):
                    if s[0] == '<':
                        attrs(s, w[i], L, M)
                    elif HG.search(s) and whole(v, i) and right_lang(L, s, w[i]):
                        M.setdefault(norm(s), w[i].strip())
    return True


def blocks(t):
    return {m.group(1): m.group(0) for m in BLOCK.finditer(t) if not m.group(1).startswith(AUTO)}


def seen(html):
    """화면에 보이는 한국어 글이 남아 있나"""
    a, ix = split(html)
    return any(HG.search(a[i]) for i in ix if a[i][0] != '<')


def show(repo, commit, path):
    r = subprocess.run(['git', 'show', '%s:%s' % (commit, path)], cwd=repo, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.stdout if r.returncode == 0 else ''


def history(repo, rel, ko_rel, L):
    """예전 번역 짝: (글 → 번역, 구역 이름 → [(한국어 구역, 번역 구역)])"""
    M, B = {}, {}
    log = subprocess.run(['git', 'log', '--format=%H', '-%d' % DEPTH, '--', rel], cwd=repo, capture_output=True, text=True).stdout.split()
    for c in log:
        ko, tr = show(repo, c, ko_rel), show(repo, c, rel)
        if not ko or not tr:
            continue
        kb, tb = blocks(ko), blocks(tr)
        done = pair(body(ko), body(tr), L, M)
        for n in kb:
            if n in tb:
                if not done:
                    pair(kb[n], tb[n], L, M)
                if not seen(tb[n]):
                    B.setdefault(n, []).append((norm(kb[n]), tb[n]))
    return M, B


def fill(repo, rel, ko_rel, new, ko_now, L):
    """새로 조립한 외국어판 new에 남은 한국어를 예전 번역으로 채운다 → (고친 글, 채운 수, 아직 한국어인 글)"""
    i = new.find('<body')
    if i < 0 or not HG.search(new):
        return new, 0, []
    head, t = new[:i], new[i:]
    a, ix = split(t)
    if not any(HG.search(a[k]) for k in ix):
        return new, 0, []
    M, B = history(repo, rel, ko_rel, L)
    n, kb = 0, blocks(ko_now)
    for name, cur in blocks(t).items():
        old = next((tr for ko, tr in B.get(name, []) if ko == norm(kb.get(name, ''))), None)
        if old and seen(cur):
            t = t.replace(cur, old, 1); n += 1
    left, out = [], []

    def attr(m):
        nonlocal n
        v = M.get(norm(m.group(2))) if HG.search(m.group(2)) else None
        if v is None:
            return m.group(0)
        n += 1
        return m.group(0).replace(m.group(2), v)

    def put(s):
        nonlocal n
        n += 1
        return re.match(r'\s*', s).group(0) + M[norm(s)] + re.search(r'\s*$', s).group(0)
    for k, v in regions(t):
        if k == '태그':
            out.append(ATTR.sub(attr, v) if HG.search(v) else v)
        elif k == '제외':
            out.append(v)
        else:
            h = ''.join(v)
            if HG.search(h) and norm(h) in M:
                out.append(put(h)); continue
            solid = [s for s in v if s.strip()]
            for s in v:
                if not HG.search(s):
                    pass
                elif s[0] == '<':
                    s = ATTR.sub(attr, s)
                elif norm(s) in M and any(z is s and whole(solid, i) for i, z in enumerate(solid)):
                    s = put(s)
                elif norm(s) != '한국어':
                    left.append(norm(s))
                out.append(s)
    return head + ''.join(out), n, left


def main(d):
    import loss_guard
    for f in sorted(glob.glob(os.path.join(d, '**', '*.html'), recursive=True)):
        rel = os.path.relpath(f, d).replace(os.sep, '/')
        if not loss_guard.is_lang(rel):
            continue
        ko = os.path.join(d, loss_guard.origin(rel))
        if not os.path.exists(ko):
            continue
        L = re.search(r'(?:\.|^|/)(en|zh|ja|ru|uz|vi)(?:\.html$|/)', rel).group(1)
        new = open(f, encoding='utf-8').read()
        t, n, left = fill(d, rel, loss_guard.origin(rel), new, open(ko, encoding='utf-8').read(), L)
        if t != new:
            open(f, 'w', encoding='utf-8').write(t)
        if n or left:
            print('%s 채움 %d · 아직 한국어 %d %s' % (rel, n, len(left), left[:2]))


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main(sys.argv[1])
