#!/usr/bin/env python3
"""유실 검사 — 자동 작업이 끝난 페이지에서 원래 있던 내용이 사라졌는지 커밋 전에 확인한다.

2026-12-25 사고: 자동 교체 구역(<!-- i18n:switcher -->, <!-- lab-kg:… -->) 안에 들어 있던
3D 보드 스크립트·모의고사 애니메이션·표지 스타일이 구역과 함께 지워진 채 올라갔다(statistics_note).

  before = snapshot(폴더)      # 자동 작업 전
  lost   = compare(before, 폴더)  # 자동 작업 후. 빈 dict면 통과

한국어 원본: 태그·글·스타일 규칙·스크립트가 하나라도 줄면 유실이다(늘거나 자리만 옮긴 것은 괜찮다).
외국어판: 번역으로 글이 바뀌므로 스크립트 파일·스타일 규칙·id·그림·차트 자리만 본다.
          한국어 원본에 아직 있는데 외국어판에서 사라진 것만 유실로 친다.
자동 작업이 스스로 만드는 것(지식 색인, 언어 메뉴, 그림 보정, 서지 메타)은 세지 않는다.

  python3 tools/loss_guard.py 전폴더 후폴더   # 두 폴더를 직접 비교
"""
import glob, os, re, sys
from collections import Counter

LANG = r'(?:en|zh|ja|ru|uz|vi)'
SKIP_DIR = ('/.git/', '/.lp_tmp/', '/dist_lp_tmp/')
GEN_ID = re.compile(r'^(?:kg|export|kg-mount|export-mount|kg-raw|kg-ld|refs-csl|page-meta|px-fix|px-fix-js|i18n.*)$')
GEN_SRC = re.compile(r'(?:^|/)kgx(?:\.%s)?\.js$' % LANG)
VOID_META = re.compile(r'name="(?:citation_|dc\.|dcterms\.)|rel="alternate"|^<html\b|^<!--|^<!doctype', re.I)


def is_lang(rel):
    return bool(re.search(r'\.%s\.html$' % LANG, rel) or re.search(r'(?:^|/)%s/' % LANG, rel))


def origin(rel):
    """외국어판 경로 → 한국어 원본 경로"""
    if re.search(r'\.%s\.html$' % LANG, rel):
        return re.sub(r'\.%s\.html$' % LANG, '.html', rel)
    return re.sub(r'(^|/)%s/' % LANG, r'\1', rel, count=1)


def css_rules(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css):
        sel = re.sub(r'\s+', ' ', m.group(1)).strip()
        if 'i18n' not in sel:
            yield '스타일 ' + sel + '{' + re.sub(r'\s+', '', m.group(2)).rstrip(';') + '}'


def attr(tag, name):
    m = re.search(r'\s%s="([^"]*)"' % name, tag)
    return m.group(1) if m else ''


def tokens(html):
    """(원본용 전체 조각, 외국어판용 언어와 상관없는 조각)"""
    full, neutral = Counter(), set()
    html = re.sub(r'<section class="kgx kgx-sec".*?</section>', '', html, flags=re.S)

    def style(m):
        if attr(m.group(1), 'id') != 'px-fix':
            for r in css_rules(m.group(2)):
                full[r] += 1; neutral.add(r)
        return ' '

    def script(m):
        tag, body = m.group(1), m.group(2)
        src = attr(tag, 'src').split('?')[0]
        if 'data-i18n' in tag or GEN_ID.match(attr(tag, 'id') or '-') or GEN_SRC.search(src):
            return ' '
        if src:
            key = '스크립트 파일 ' + re.sub(r'\.%s\.js$' % LANG, '.js', src)
            full[key] += 1; neutral.add(key)
        elif body.strip():
            full['스크립트 ' + re.sub(r'\s+', ' ', body).strip()] += 1
        return ' '
    # 스크립트 먼저 — 스크립트 문자열 속 <style>을 스타일로 세지 않게
    html = re.sub(r'(<script\b[^>]*>)(.*?)</script\s*>', script, html, flags=re.S | re.I)
    html = re.sub(r'(<style\b[^>]*>)(.*?)</style\s*>', style, html, flags=re.S | re.I)
    html = re.sub(r'<!--.*?-->', ' ', html, flags=re.S)
    for t in re.findall(r'<[^>]+>|[^<]+', html):
        t = re.sub(r'\s+', ' ', t).strip()
        if not t or t.startswith('</') or VOID_META.search(t):
            continue
        if not t.startswith('<'):
            if len(t) > 1:
                full['글 ' + t] += 1
            continue
        i = attr(t, 'id')
        if i and GEN_ID.match(i):
            continue
        full['태그 ' + t] += 1
        if i:
            neutral.add('id #' + i)
        if re.match(r'<(img|video|audio|iframe|source)\b', t, re.I) and attr(t, 'src') and not attr(t, 'src').startswith('data:'):
            neutral.add('그림·영상 ' + os.path.basename(attr(t, 'src').split('?')[0]))
    return full, neutral


def snapshot(d):
    snap = {}
    for f in glob.glob(os.path.join(d, '**', '*.html'), recursive=True):
        p = f.replace(os.sep, '/')
        if any(s in p for s in SKIP_DIR):
            continue
        h = open(f, encoding='utf-8', errors='replace').read()
        if 'ahnboat-i18n-404' in h:
            continue  # 자동으로 만드는 404 안내
        rel = os.path.relpath(f, d).replace(os.sep, '/')
        full, neutral = tokens(h)
        snap[rel] = neutral if is_lang(rel) else (full, neutral)
    return snap


def compare(before, d):
    after, lost = snapshot(d), {}
    for rel, a in before.items():
        if is_lang(rel):
            ko = after.get(origin(rel))
            if rel not in after or not ko:
                continue
            miss = sorted((a - after[rel]) & ko[1])
        elif rel not in after:
            miss = ['페이지가 통째로 사라짐']
        else:
            miss = [k for k, n in (a[0] - after[rel][0]).items() for _ in range(n)]
        if miss:
            lost[rel] = miss
    return lost


def report(lost, pages=8, items=4):
    out = ['내용이 줄어든 페이지 %d쪽, 사라진 조각 %d개 — 올리지 않음' % (len(lost), sum(map(len, lost.values())))]
    for rel, miss in sorted(lost.items(), key=lambda x: (is_lang(x[0]), -len(x[1])))[:pages]:
        # 알아보기 쉬운 것(스크립트 파일·글)부터
        miss = sorted(miss, key=lambda s: (not s.startswith('스크립트 파일'), not s.startswith('글'), not s.startswith('스타일')))
        out.append('  %s (%d개): %s' % (rel, len(miss), ' / '.join(m[:70] for m in miss[:items])))
    return '\n'.join(out)


if __name__ == '__main__':
    l = compare(snapshot(sys.argv[1]), sys.argv[2])
    print(report(l) if l else '통과: 사라진 내용 없음')
    sys.exit(1 if l else 0)
