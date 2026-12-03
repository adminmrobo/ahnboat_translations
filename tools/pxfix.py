# -*- coding: utf-8 -*-
"""그림 픽셀 깨짐 보정(px-fix v1) — 공용 모듈.

기본은 부드럽게, 실제 표시 배율이 2배 이상인 그림만 각진 픽셀로 그린다.
윈도 화면 배율 125%·150%나 브라우저 확대에서 image-rendering:pixelated 그림이 들쭉날쭉 깨져 보이는 현상을 막는다.
원문: ahnboat_lab_explainer 본 스킬 18-15-3. 판정 기준은 ahnboat_lab_cover_status/scripts/pixel_check.py와 같다.
"""
import os
import re

MARK = "<!-- px-fix v1 -->"
BLOCK = (MARK + '<style id="px-fix">img{image-rendering:auto!important}</style>'
         '<script id="px-fix-js">(function(){var R=window.ResizeObserver;'
         'function f(i){var n=i.naturalWidth,w=i.getBoundingClientRect().width;if(!n||!w)return;'
         'var s=w*(window.devicePixelRatio||1)/n;i.style.setProperty("image-rendering",s>=1.95?"pixelated":"auto","important")}'
         'var ro=R?new R(function(es){es.forEach(function(e){f(e.target)})}):null;'
         'function a(i){if(i.__px)return;i.__px=1;i.addEventListener("load",function(){f(i)});if(ro)ro.observe(i);f(i)}'
         'function all(r){(r||document).querySelectorAll&&(r||document).querySelectorAll("img").forEach(a)}'
         'function go(){all();if(window.MutationObserver)new MutationObserver(function(ms){ms.forEach(function(m){m.addedNodes.forEach(function(n){if(n.nodeType!==1)return;if(n.tagName==="IMG")a(n);else all(n)})})}).observe(document.documentElement,{childList:true,subtree:true});'
         'window.addEventListener("resize",function(){document.querySelectorAll("img").forEach(f)})}'
         'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",go);else go()})();</script><!-- /px-fix -->')

PIX_WORDS = ("pixelated", "crisp-edges")
SKIP_DIRS = {"build", "scripts", "tools", "node_modules", "old_skill", ".github", "templates", "src", "_src",
             ".lp_tmp", "dist_lp_tmp"}
PAGE_RE = re.compile(r"<(?:head|body|html)[\s>]", re.I)


def has_fix(text):
    return MARK in text or 'id="px-fix"' in text


def has_pix(text):
    t = text.lower()
    return any(w in t for w in PIX_WORDS)


def is_page(text):
    return bool(PAGE_RE.search(text[:20000]))


def skip_path(rel):
    parts = rel.replace(os.sep, "/").split("/")
    return any(x in SKIP_DIRS or x.startswith(".") for x in parts[:-1])


def apply(text):
    """보정 코드를 </head> 앞에(없으면 <body> 바로 뒤에) 넣는다. 이미 있거나 페이지가 아니면 그대로."""
    if has_fix(text) or not is_page(text):
        return text
    m = re.search(r"</head\s*>", text, re.I)
    if m:
        return text[:m.start()] + BLOCK + text[m.start():]
    m = re.search(r"<body[^>]*>", text, re.I)
    if m:
        return text[:m.end()] + BLOCK + text[m.end():]
    return text


def sweep(root):
    """저장소 폴더 전체: 각진 픽셀을 쓰는 저장소면 모든 페이지에 보정 코드를 넣는다. 바꾼 파일 수를 돌려준다."""
    pages, side = [], False
    for dp, dn, fn in os.walk(root):
        rel = os.path.relpath(dp, root)
        rel = "" if rel == "." else rel
        dn[:] = [d for d in dn if not skip_path(os.path.join(rel, d, "x"))]
        for f in fn:
            p = os.path.join(dp, f)
            if f.endswith((".html", ".htm")):
                pages.append(p)
            elif f.endswith((".css", ".js")) and not side:
                try:
                    side = has_pix(open(p, encoding="utf-8", errors="ignore").read())
                except OSError:
                    pass
    n = 0
    for p in pages:
        try:
            t = open(p, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        if has_fix(t) or not is_page(t) or not (side or has_pix(t)):
            continue
        t2 = apply(t)
        if t2 != t:
            open(p, "w", encoding="utf-8").write(t2)
            n += 1
    return n
