#!/usr/bin/env python3
"""저자 이름 고정 — 모든 외국어판에서 '안상선'은 Ahn Sangsun 하나로 적는다.
번역 모델이 이름을 安相善, Ан Сансун, An Sangsun처럼 옮기거나 다른 이름으로 지어내는 것을 바로잡는다.
  fix_unit(원문, 번역)  번역 한 문장 (원문에 '안상선'이 있을 때만 손댄다)
  fix_page(글)          조립된 외국어 페이지·README
본문 속 학술 인용 'Ahn (2012)'는 그대로 둔다.
  python3 author_name.py 폴더            폴더 안의 외국어판(이름.en.html, en/이름.html)과 README를 고친다
  python3 author_name.py --tm tm폴더 …   번역 기억(<언어>.json)을 고친다"""
import glob, json, os, re, sys
KO, NAME = '안상선', 'Ahn Sangsun'
LANGS = ('en', 'zh', 'ja', 'ru', 'uz', 'vi')
_LAT = r"(?:An|Ahn|Anh|Anhn|Ann|Anxn|Anx|Anga|Anu|Anʼ|An'|Anʻ|Anon|Anna|Anvar|Anshan|Anсан|Ansan|Aн)"
ONE = (r'(?:安 ?[相尚尙商上常祥] ?[善宣仙船选選先鲜鮮]|アン[・ ·]?サン[・ ]?[ソスサ]ン|アン・サンソン'
       r'|А(?:н|нь|хн|нг)[ -]?Сан(?:г|ъ|с|п|т)?[- ]?[Сс]{1,2}(?:о|у|ы|ё|ю|э|е|ео)нь?(?:ом|[ауеы])?(?![а-яё])|Ан Санcon'
       r"|(?<![\w])" + _LAT + r"[ -]Sang[ -]?[Ss](?:un|eon|on)(?=(?:ga|ning|ni|dan|da)?(?![\w]))|(?<![\w])An(?:x|h)?sangsun(?![\w]))")
GOOD = r'(?:Ahn Sangsun|Ahn,? Sang-?[Ss]un)'
WRONG = re.compile(r'(?:%s(?: ?[（(](?:%s|%s)[)）])?|%s ?[（(](?:%s|%s)[)）])' % (ONE, ONE, GOOD, GOOD, ONE, GOOD))
# 원문에 '안상선'이 있는 문장에서만 쓰는 넓은 그물 (지어낸 표기: Ан Санвон, Ахн Санзун, Anga Sanson, アンサンユン …)
WIDE = re.compile(r"(?<![\w])(?:А(?:н|нь|хн|нг)[ ,.-]{1,2}Сан[а-яё]*(?:[ -]С[а-яё]+)?|Ан С\.|А\. Сан[а-яё]+|Анщан[а-яё]*(?: С[а-яё]+)?|An(?:ga|u|na|eon)? San(?:son|seon|sung?)|Anseon|Анс?ан Сансон|Sangsun Ahn|(?<!\{)Ahn, Sang-?[Ss]un)(?![\w])|(?<!\{)Ahn, S\.(?= \()|アンサン[ァ-ヶー]{1,3}")
CJK = re.compile(r'[぀-ヿ一-鿿]')
YEAR = r'(?=\s*[（(]20\d\d[)）])'
CITE_PAGE = re.compile(r'("suggestedCitation"\s*:\s*"|<p id="cite-text">)[^"<(（]{1,40}?' + YEAR)
LINK = r'(?=\s*[（(,，—-]?\s*(?:\[[^\]]{1,40}\]\()?(?:<a [^>]*?href="|\(|（)?(?:https://)?(?:adminmrobo\.github\.io/who_am_i|www\.ahnboat))'
LABEL = (r'(?:Written by|By|Author|Text|作者|撰文|文|执笔|执筆|執筆|著者|Автор|Текст|Muallif|Matn|Yozuvchi|Viết bởi|Tác giả|Văn bản|Bài viết|Biên soạn|Người viết)'
         r'\s*[·・:：—–-]?\s*')


CREATOR = re.compile(r'("creator"\s*:\s*\[\s*\{\s*"name"\s*:\s*")안상선(")')   # 페이지 정보의 저자 → 화면 아래 인용 줄


def _swap(s):
    def one(m):
        a, b = s[m.start() - 1:m.start()], s[m.end():m.end() + 1]
        return (' ' if CJK.match(a) else '') + NAME + (' ' if CJK.match(b) else '')
    return WRONG.sub(one, s)


def fix_unit(src, tr):
    if KO not in src or not isinstance(tr, str) or not tr.strip():
        return tr
    t = _swap(tr)
    if NAME not in t:
        t = WIDE.sub(NAME, t)
    if src.strip() == KO:
        return NAME
    if re.match(r'\s*안상선( ?\(Ahn[^)]*\))? ?\(20\d\d\)', src):     # 인용 문구: 연도 앞은 저자 이름
        t = re.sub(r'^(\s*)[^(（]{1,40}?(?:\s*[（(](?!20\d\d)[^)）]*[)）])?' + YEAR, lambda m: m[1] + NAME, t, count=1)
    if re.match(r'\s*(?:글|저자|지은이|만든이|작성) ?[·:—-]? ?안상선', src) and NAME not in t:   # 바닥글: 표시 낱말 다음은 저자 이름
        t = re.sub(r'^(\s*' + LABEL + r')[^(（<\[·,，|]{2,30}?(?=\s*(?:[（(<\[·,，|]|$))', lambda m: m[1] + NAME, t, count=1)
    return t


def fix_page(s):
    s = CITE_PAGE.sub(lambda m: m[1] + NAME, s)
    s = CREATOR.sub(lambda m: m[1] + NAME + m[2], s)
    s = re.sub(r'("literal"\s*:\s*")안상선(")', lambda m: m[1] + NAME + m[2], s)   # 출처 목록의 저자
    return _swap(s)


def is_lang(rel):
    return bool(re.search(r'\.(?:%s)\.(?:html|md)$' % '|'.join(LANGS), rel) or re.search(r'(?:^|/)(?:%s)/.+\.html$' % '|'.join(LANGS), rel))


def fix_dir(d):
    n = 0
    for f in sorted(glob.glob(os.path.join(d, '**', '*.html'), recursive=True)) + glob.glob(os.path.join(d, 'README*.md')):
        rel = os.path.relpath(f, d).replace(os.sep, '/')
        if '/.' in '/' + rel or not (is_lang(rel) or rel.startswith('README')):
            continue
        s = open(f, encoding='utf-8', errors='surrogateescape', newline='').read()
        t = fix_page(s)
        if t != s:
            open(f, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(t)
            n += 1
    return n


def fix_tm(path):
    raw = open(path, encoding='utf-8').read()
    d = json.loads(raw)
    if not isinstance(d, dict):
        return 0
    n = 0
    for k, v in d.items():
        t = fix_unit(k, v)
        if t != v:
            d[k] = t
            n += 1
    if n:
        json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0 if raw[1:2] == '\n' else None)
    return n


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--tm']:
        print('번역 기억에서 고친 문장', sum(fix_tm(f) for p in a[1:] for f in sorted(glob.glob(os.path.join(p, '*.json')))))
    else:
        for p in a or ['.']:
            print(p, '고친 파일', fix_dir(p))
