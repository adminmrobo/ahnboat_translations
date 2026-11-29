"""kgx.js 지역화: 언어팩의 JS 문자열 찾기 규칙을 그대로 옮겨, 설정 파일 없이 쓴다."""
import re

HANGUL = re.compile(r'[가-힣]')


def js_strings(src):
    """'…' "…" `…` 문자열 위치. 주석·정규식은 건너뛴다(간단판)."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == '/' and i + 1 < n and src[i + 1] == '/':
            j = src.find('\n', i); i = n if j < 0 else j; continue
        if c == '/' and i + 1 < n and src[i + 1] == '*':
            j = src.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        if c in '\'"`':
            j = i + 1; depth = 0
            while j < n:
                if src[j] == '\\':
                    j += 2; continue
                if c == '`' and src[j] == '$' and j + 1 < n and src[j + 1] == '{':
                    depth += 1; j += 2; continue
                if c == '`' and depth and src[j] == '}':
                    depth -= 1; j += 1; continue
                if src[j] == c and not depth:
                    break
                if src[j] == '\n' and c != '`':
                    break
                j += 1
            out.append((i, j + 1, c, src[i + 1:j]))
            i = j + 1; continue
        i += 1
    return out


def is_key(src, a, b):
    i = a - 1
    while i >= 0 and src[i] in ' \t': i -= 1
    j = b
    while j < len(src) and src[j] in ' \t': j += 1
    prev, nxt = (src[i] if i >= 0 else ''), (src[j] if j < len(src) else '')
    if prev == '[' and nxt == ']':
        k = i - 1
        while k >= 0 and src[k] in ' \t': k -= 1
        if k >= 0 and (src[k].isalnum() or src[k] in '_$)]'): return True
    if prev in '{,' and nxt == ':': return True
    return False


def localize(src, d, L=None):
    out = src
    if L:   # 노드 이름·정의도 그 언어 값을 먼저 (번역판 kg-raw 에 언어팩이 넣어 둠)
        out = out.replace('n.label.ko||n.label.en', 'n.label.%s||n.label.en||n.label.ko' % L)
        out = re.sub(r'n\.definition\.ko(?![\w|])', '(n.definition.%s||n.definition.ko)' % L, out)
    if not d:
        return out
    src = out
    for a, b, q, raw in sorted(js_strings(src), key=lambda x: -x[0]):
        if not HANGUL.search(raw) or is_key(src, a, b) or '${' in raw:
            continue
        tr = d.get(raw)
        if tr is None:
            continue
        esc = tr.replace('\\', '\\\\').replace(q, '\\' + q).replace('\n', '\\n') if q != '`' else tr.replace('`', '\\`')
        out = out[:a] + q + esc + q + out[b:]
    return out
