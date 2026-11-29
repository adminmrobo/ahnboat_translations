#!/usr/bin/env python3
"""이미 몇 개 언어로 번역된 저장소에 빠진 언어(대개 vi)만 더한다 — TASK_add_lang 0-2 원칙.

- 새 언어판은 한국어 원본에서 옮긴다(중역 없음). 번역 메모리: partial/<저장소>/tm/<언어>.json
- 기존 번역판의 본문은 건드리지 않고, 언어 UI만 늘린다:
  <option value="ru">…</option> · <a … data-lang="ru">…</a> · <link rel="alternate" hreflang="ru"> 를 복제해 새 언어를 더하고,
  스크립트의 언어 목록 ['ko',…,'ru'] · 정규식 (ko|en|…|ru) · 이름표 ru:'Русский' 에 새 언어를 더한다.
- 새 언어판: 선택 표시(selected)·현재 언어(CUR/cur)를 그 언어로, 폴더 배치(vi/이름.html)면 다른 언어로 가는 UI 링크와 바깥 파일 경로에 ../ 를 붙인다.

  python3 tools/add_langs.py <저장소 폴더> <partial/저장소 폴더>      # 저장소 폴더 안에서 고친다
"""
import glob, json, os, re, shutil, subprocess, sys

NAMES = {'en': 'English', 'zh': '中文', 'ja': '日本語', 'uz': 'Oʻzbekcha', 'ru': 'Русский', 'vi': 'Tiếng Việt'}
HREF = {'uz': 'uz-Latn', 'zh': 'zh-CN'}
ORDER = ['ko', 'en', 'zh', 'ja', 'uz', 'ru', 'vi']
HERE = os.path.dirname(os.path.abspath(__file__))


def last_have(have):
    for L in reversed(ORDER):
        if L in have:
            return L


def add_ui(t, new, ref, layout):
    """페이지 t 의 언어 UI에 new 언어들을 더한다. ref = 복제할 기준 언어(있는 언어 중 마지막)."""
    for L in new:
        if re.search(r'value="%s"' % L, t) and re.search(r'data-lang="%s"|hreflang="%s"' % (L, HREF.get(L, L)), t):
            continue
        def opt(m):
            b = m.group(0).replace('value="%s"' % ref, 'value="%s"' % L).replace(' selected', '').replace('>%s<' % NAMES[ref], '>%s<' % NAMES[L])
            b = re.sub(r'lang="%s[^"]*"' % ref, 'lang="%s"' % HREF.get(L, L), b)
            return m.group(0) + b
        if 'value="%s"' % L not in t:
            t = re.sub(r'<option value="%s"[^>]*>[^<]*</option>' % ref, opt, t)

        def anc(m):
            a = m.group(0)
            b = a.replace('data-lang="%s"' % ref, 'data-lang="%s"' % L).replace('lang="%s"' % HREF.get(ref, ref), 'lang="%s"' % HREF.get(L, L))
            b = b.replace('hreflang="%s"' % HREF.get(ref, ref), 'hreflang="%s"' % HREF.get(L, L)).replace('>%s<' % NAMES[ref], '>%s<' % NAMES[L])
            b = b.replace('/%s/' % ref, '/%s/' % L).replace('"%s/' % ref, '"%s/' % L).replace('.%s.html' % ref, '.%s.html' % L)
            b = b.replace('data-l="%s"' % ref, 'data-l="%s"' % L)
            b = b.replace(' aria-current="page"', '').replace(' aria-current="true"', '').replace(' class="on"', '')
            return a + b
        if 'data-lang="%s"' % L not in t and 'data-l="%s"' % L not in t:
            t = re.sub(r'(?:<li>)?<a [^>]*data-l(?:ang)?="%s"[^>]*>[^<]*</a>(?:</li>)?' % ref, anc, t)

        def lnk(m):
            a = m.group(0)
            b = a.replace('hreflang="%s"' % HREF.get(ref, ref), 'hreflang="%s"' % HREF.get(L, L))
            b = b.replace('/%s/' % ref, '/%s/' % L).replace('"%s/' % ref, '"%s/' % L).replace('.%s.html' % ref, '.%s.html' % L)
            return a + b
        if 'hreflang="%s"' % HREF.get(L, L) not in t:
            t = re.sub(r'<link rel="alternate" hreflang="%s" href="[^"]*">' % HREF.get(ref, ref), lnk, t)
        # 스크립트 언어 목록·정규식·이름표
        t = re.sub(r"""(\[\s*(['"])ko\2\s*,[^\]]*?\2%s\2)(\s*\])""" % ref, lambda m: m.group(1) + ',' + m.group(2) + L + m.group(2) + m.group(3) if (m.group(2) + L + m.group(2)) not in m.group(0) else m.group(0), t)
        t = re.sub(r"""(\[\s*(['"])%s\2\s*,\s*(['"])%s\3\s*\])""" % (ref, re.escape(NAMES[ref])), lambda m: m.group(1) + ',[' + m.group(2) + L + m.group(2) + ',' + m.group(3) + NAMES[L] + m.group(3) + ']' if ('[' + m.group(2) + L + m.group(2) + ',') not in t else m.group(1), t)
        t = re.sub(r'\(((?:\?:)?ko\|en\|[a-z|]*?%s)\)' % ref, lambda m: '(' + m.group(1) + '|' + L + ')' if '|' + L not in m.group(1) else m.group(0), t)
        t = re.sub(r"""(\b%s\s*:\s*(['"])%s\2)""" % (ref, re.escape(NAMES[ref])), lambda m: m.group(1) + ',' + L + ':' + m.group(2) + NAMES[L] + m.group(2) if (L + ':' + m.group(2) + NAMES[L]) not in t else m.group(1), t)
        t = re.sub(r"""((['"])%s\2\s*:\s*(['"])%s\3)""" % (ref, re.escape(NAMES[ref])), lambda m: m.group(1) + ',' + m.group(2) + L + m.group(2) + ':' + m.group(3) + NAMES[L] + m.group(3) if (m.group(2) + L + m.group(2) + ':') not in t else m.group(1), t)
    return t


def make_current(t, L, layout, files_at_root, page_dir=''):
    """새 언어판을 그 언어가 '현재'인 페이지로."""
    t = re.sub(r'(<option value="ko"[^>]*?) selected', r'\1', t)
    t = re.sub(r'<option value="%s"' % L, '<option value="%s" selected' % L, t, count=1)
    # 언어 막대: 한국어(현재 표시) ↔ 새 언어(링크) 자리 바꾸기
    m = re.search(r'<a href="([^"]*)" hreflang="%s"[^>]*data-lang="%s"[^>]*>[^<]*</a>' % (HREF.get(L, L), L), t)
    cur = re.search(r'<b aria-current="true" lang="ko">([^<]*)</b>', t)
    if m and cur:
        href = m.group(1)
        ko_href = re.sub(r'(^|/)%s/' % L, r'\1', href) if layout == 'folder' else href.replace('.%s.html' % L, '.html')
        t = t.replace(cur.group(0), '<a href="%s" hreflang="ko" lang="ko" data-lang="ko">%s</a>' % (ko_href, cur.group(1)), 1)
        t = t.replace(m.group(0), '<b aria-current="true" lang="%s">%s</b>' % (HREF.get(L, L), NAMES[L]), 1)
    t = re.sub(r"""\b(CUR|cur)\s*=\s*(['"])ko\2""", lambda m: '%s=%s%s%s' % (m.group(1), m.group(2), L, m.group(2)), t, count=1)
    if layout == 'folder':
        t = re.sub(r'data-base="([^"]*)"', lambda m: m.group(0) if m.group(1).startswith('../') else 'data-base="../%s"' % m.group(1), t)
        # 언어 UI 링크(다른 언어·한국어): 한 단계 위에서 찾게
        def up(m):
            h = m.group(2)
            if re.match(r'(https?:|#|/|\.\./|data:|mailto:)', h):
                return m.group(0)
            return m.group(1) + '../' + h + m.group(3)
        t = re.sub(r'(<a [^>]*?href=")([^"]*)("[^>]*data-lang=)', up, t)
        t = re.sub(r'(<link rel="alternate" hreflang="[^"]+" href=")([^"]*)(")', up, t)
        # 바깥 파일(그림·스크립트·스타일): 한국어 페이지 옆에 있고 언어 폴더 안에는 없는 것
        def fix(m):
            h = m.group(2)
            if re.match(r'(https?:|#|/|data:|mailto:|javascript:)', h) or h.endswith('.html') or '.html#' in h:
                return m.group(0)
            if os.path.normpath(os.path.join(page_dir, h.split('?')[0].split('#')[0])) in files_at_root:
                return m.group(1) + '../' + h + m.group(3)
            return m.group(0)
        t = re.sub(r'((?:src|href)=")([^"]+)(")', fix, t)
    return t


def main(repo, part):
    cfg = json.load(open(os.path.join(part, 'config.json'), encoding='utf-8'))
    layout, new = cfg.get('layout', 'suffix'), cfg['langs']
    fill = cfg.get('fill', {})   # 이미 있는 언어인데 몇 쪽만 빠진 경우: {언어: [쪽]} — 없는 파일만 만든다
    have = [L for L in ORDER[1:] if L not in new and (os.path.isdir(os.path.join(repo, L)) or glob.glob(os.path.join(repo, '**', '*.%s.html' % L), recursive=True))]
    ref = last_have(have) or 'ru'
    # 1) 새 언어판 조립 (원본 → 번역 메모리)
    lp = os.path.join(repo, '.lp_tmp')
    shutil.copytree(os.path.join(HERE, 'langpack'), lp)
    shutil.copy(os.path.join(part, 'config.json'), os.path.join(lp, 'config.json'))
    _c = json.load(open(os.path.join(lp, 'config.json'), encoding='utf-8')); _c['distDir'] = 'dist_lp_tmp'
    _c['langs'] = list(new) + [L for L in fill if L not in new]
    json.dump(_c, open(os.path.join(lp, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for L in _c['langs']:
        f = os.path.join(part, 'tm', L + '.json')
        if os.path.exists(f):
            os.makedirs(os.path.join(lp, 'work', L), exist_ok=True); shutil.copy(f, os.path.join(lp, 'work', L, 'tm.json'))
    subprocess.run([sys.executable, '.lp_tmp/langpack.py', 'extract'], cwd=repo, capture_output=True)
    m = subprocess.run([sys.executable, '.lp_tmp/langpack.py', 'merge'], cwd=repo, capture_output=True, text=True)
    files_at_root = set()
    for dp, dn, fn in os.walk(repo):
        dn[:] = [x for x in dn if not x.startswith('.') and x not in ORDER and x not in ('langpack', 'dist')]
        files_at_root |= {os.path.relpath(os.path.join(dp, f), repo) for f in fn if not f.endswith('.html')}
    made = []
    for f in glob.glob(os.path.join(repo, 'dist_lp_tmp', '**', '*.html'), recursive=True):
        rel = os.path.relpath(f, os.path.join(repo, 'dist_lp_tmp'))
        L = rel.split('/')[0] if layout == 'folder' else (re.search(r'\.([a-z]{2})\.html$', rel) or [None, None])[1]
        if L is None:
            continue
        page = rel[len(L) + 1:] if layout == 'folder' else rel.replace('.%s.html' % L, '.html')
        # 폴더형: 하위 폴더 쪽은 <폴더>/<언어>/<파일> (기존 번역판과 같은 자리)
        out_rel = os.path.join(os.path.dirname(page), L, os.path.basename(page)) if layout == 'folder' else rel
        dst = os.path.join(repo, out_rel)
        if L in new:
            pass
        elif L in fill and page in fill[L] and not os.path.exists(dst):
            pass
        else:
            continue
        t = open(f, encoding='utf-8').read()
        if L in new:
            t = add_ui(t, new, ref, layout)
        t = make_current(t, L, layout, files_at_root, os.path.dirname(page))
        if glob.glob(os.path.join(repo, '**', 'kgx.%s.js' % L), recursive=True):   # 색인 패널 언어별 사본
            t = t.replace('kgx.js"', 'kgx.%s.js"' % L)
        if 'i18n-wrap' not in t:   # 번역판 휴대폰 줄바꿈 보정
            t = t.replace('</head>', open(os.path.join(HERE, 'i18n_wrap.html'), encoding='utf-8').read().strip() + '</head>', 1)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'w', encoding='utf-8').write(t); made.append(out_rel)
        stale = os.path.join(repo, L, page)   # 예전 판이 잘못 둔 자리(<언어>/<폴더>/<파일>) 치우기
        if layout == 'folder' and os.path.dirname(page) and os.path.exists(stale) and os.path.abspath(stale) != os.path.abspath(dst):
            os.remove(stale)
    shutil.rmtree(os.path.join(repo, 'dist_lp_tmp'), ignore_errors=True); shutil.rmtree(lp, ignore_errors=True)
    # 2) 기존 페이지(한국어 원본 + 있던 번역판)의 언어 UI에 새 언어 더하기
    touched = 0
    for f in glob.glob(os.path.join(repo, '**', '*.html'), recursive=True):
        rel = os.path.relpath(f, repo)
        if rel in made or rel.startswith(('.lp_tmp/', 'dist_lp_tmp/', 'kg/')):
            continue
        t = open(f, encoding='utf-8', errors='replace').read()
        if ('value="%s"' % ref) not in t and ('data-lang="%s"' % ref) not in t and ('hreflang="%s"' % HREF.get(ref, ref)) not in t and ("'%s'" % ref) not in t and ('"%s"' % ref) not in t:
            continue
        n = add_ui(t, new, ref, layout)
        n = n.replace('6개 언어', '%d개 언어' % (len(have) + 1 + len(new))).replace('6 languages', '%d languages' % (len(have) + 1 + len(new)))
        if n != t:
            open(f, 'w', encoding='utf-8').write(n); touched += 1
    missing = [l for l in m.stdout.splitlines() if '번역 없음' in l]
    print(json.dumps({'new': new, 'layout': layout, 'ref': ref, 'made': len(made), 'touched': touched,
                      'missing': sum(int(x.split('번역 없음')[1].split()[0]) for x in missing if x.split('번역 없음')[1].split()[0].isdigit())}, ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
