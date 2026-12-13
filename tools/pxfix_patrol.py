#!/usr/bin/env python3
"""그림 보정 순찰 — 모든 콘텐츠 저장소에서 픽셀 깨짐 보정 코드(px-fix v1)가 빠진 페이지를 찾아 다시 넣는다.

왜: 조립 스크립트로 페이지를 다시 만들거나 번역판·404 같은 새 페이지가 들어오면 보정 코드가 빠질 수 있다
(2026-11-25 micro_economics 재조립, 2026-11-29~30 번역 도구 404 틀 → 그림 점검 '보정 권장' 166곳).
순찰이 하루 한 번, 그리고 번역판 올리기가 끝날 때마다 돌아 스스로 되돌린다.

  PUSH_TOKEN=... python3 tools/pxfix_patrol.py            # 찾아서 고치고 올린다
  PUSH_TOKEN=... python3 tools/pxfix_patrol.py --dry      # 찾기만
  python3 tools/pxfix_patrol.py --only a,b

커밋 작성자는 이 기계의 git 설정(user.name·user.email)을 그대로 쓴다 — 워크플로가 이 저장소의 마지막 커밋 작성자로 맞춘다.
판정은 ahnboat_lab_cover_status/scripts/pixel_check.py와 같다: 보정 코드가 없고, 그 페이지나 같은 저장소의
CSS·JS에 pixelated(또는 crisp-edges)가 있으면 '보정 필요'. 조각 파일과 조립 원본 폴더는 건너뛴다.
바뀌지 않은 저장소(pushed_at 같음)와 파일(sha 같음)은 다시 받지 않는다 — 상태는 logs/pxfix_state.json.
"""
# 2026-12-11: 토큰 교체 뒤 다시 돌기 (3)
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import pxfix  # noqa: E402

OWNER = "adminmrobo"
REPOS_URL = "https://raw.githubusercontent.com/adminmrobo/ahnboat_lab_cover_status/main/data/repos.json"
STATE = os.path.join(ROOT, "logs", "pxfix_state.json")
LOG = os.path.join(ROOT, "logs", "pxfix_patrol_log.json")
WORK = os.path.join(ROOT, "work_px")
SELF = {"ahnboat_translations"}


def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")


def http(url, token=None, raw=False, tries=4):
    for k in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": "pxfix-patrol"})
        if token and "api.github.com" in url:
            req.add_header("Authorization", "Bearer " + token)
            req.add_header("Accept", "application/vnd.github+json")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                return b.decode("utf-8", "ignore") if raw else json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code in (404, 409, 451):
                return None
            time.sleep(2 + 3 * k)
        except Exception:
            time.sleep(2 + 3 * k)
    return None


def git(args, cwd):
    return subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)


def git_tree(name, branch, token):
    """API가 막혔을 때: 내용 없이 얕게 복제해 파일 목록(경로·sha)만 읽는다."""
    d = os.path.join(WORK, "_tree_" + name)
    shutil.rmtree(d, ignore_errors=True)
    url = "https://x-access-token:%s@github.com/%s/%s.git" % (token, OWNER, name) if token else "https://github.com/%s/%s.git" % (OWNER, name)
    r = git(["clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", "-b", branch, url, d], ROOT)
    if r.returncode:
        shutil.rmtree(d, ignore_errors=True)
        return None
    r = git(["ls-tree", "-r", "HEAD"], d)
    shutil.rmtree(d, ignore_errors=True)
    out = []
    for line in r.stdout.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3:
            out.append({"type": parts[1], "sha": parts[2], "path": path})
    return {"tree": out} if out else None


def scan(repo, token, prev):
    """반환: (상태, 보정 필요 경로 목록)"""
    name, branch, pushed = repo["repo"], repo.get("default_branch") or "main", repo.get("pushed_at")
    if prev and prev.get("pushed_at") == pushed and "files" in prev:
        return prev, prev.get("need", [])
    tree = http("https://api.github.com/repos/%s/%s/git/trees/%s?recursive=1" % (OWNER, name, branch), token, tries=2)
    if not tree:
        tree = http("https://api.github.com/repos/%s/%s/git/trees/%s?recursive=1" % (OWNER, name, branch), None, tries=1)
    if not tree:
        tree = git_tree(name, branch, token)
    if not tree:
        return {"pushed_at": None, "error": "파일 목록을 못 받음"}, []
    old = (prev or {}).get("files", {})
    files, need = {}, []
    items = [(t["path"], t["sha"]) for t in tree.get("tree", [])
             if t.get("type") == "blob" and t["path"].endswith((".html", ".htm", ".css", ".js")) and not pxfix.skip_path(t["path"])]

    def look(item):
        p, sha = item
        o = old.get(p)
        if o and o[0] == sha:
            return p, o
        t = http("https://raw.githubusercontent.com/%s/%s/%s/%s" % (OWNER, name, branch, urllib.request.quote(p)), raw=True)
        if t is None:
            return p, [sha, "x"]
        if p.endswith((".css", ".js")):
            return p, [sha, "p" if pxfix.has_pix(t) else "-"]
        if not pxfix.is_page(t):
            return p, [sha, "f"]
        return p, [sha, ("F" if pxfix.has_fix(t) else "") + ("p" if pxfix.has_pix(t) else "") or "-"]
    with cf.ThreadPoolExecutor(12) as ex:
        for p, v in ex.map(look, items):
            files[p] = v
    side = any(v[1] == "p" for p, v in files.items() if p.endswith((".css", ".js")))
    for p, v in files.items():
        if p.endswith((".html", ".htm")) and v[1] not in ("f", "x") and "F" not in v[1] and ("p" in v[1] or side):
            need.append(p)
    return {"pushed_at": pushed, "files": files, "need": sorted(need)}, sorted(need)


def fix(repo, paths, token, dry):
    name, branch = repo["repo"], repo.get("default_branch") or "main"
    d = os.path.join(WORK, name)
    shutil.rmtree(d, ignore_errors=True)
    url = "https://x-access-token:%s@github.com/%s/%s.git" % (token, OWNER, name) if token else "https://github.com/%s/%s.git" % (OWNER, name)
    r = git(["clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", "-b", branch, url, d], ROOT)
    if r.returncode:
        return {"state": "실패", "error": "clone: " + r.stderr[-300:].replace(token or "~", "***")}
    git(["sparse-checkout", "set", "--no-cone"] + ["/" + p for p in paths], d)
    r = git(["checkout", "-q", branch], d)
    if r.returncode:
        return {"state": "실패", "error": "checkout: " + r.stderr[-300:]}
    n = 0
    for p in paths:
        f = os.path.join(d, p)
        if not os.path.exists(f):
            continue
        t = open(f, encoding="utf-8", errors="surrogateescape").read()
        t2 = pxfix.apply(t)
        if t2 != t:
            open(f, "w", encoding="utf-8", errors="surrogateescape").write(t2)
            n += 1
    if not n:
        shutil.rmtree(d, ignore_errors=True)
        return {"state": "바뀐 것 없음"}
    if dry:
        shutil.rmtree(d, ignore_errors=True)
        return {"state": "고칠 것(dry)", "pages": n}
    git(["add", "-A"], d)
    msg = ("그림 픽셀 깨짐 보정 코드 다시 넣기 — %d페이지 (ahnboat_translations 보정 순찰)\n\n"
           "조립·번역 등으로 빠진 px-fix v1을 다시 넣음: 실제 표시 배율 2배 이상만 각진 픽셀, 나머지는 부드럽게" % n)
    r = git(["commit", "-q", "-m", msg], d)
    if r.returncode:
        return {"state": "실패", "error": "commit: " + r.stderr[-300:]}
    r = git(["push", "-q", "origin", "HEAD:" + branch], d)
    if r.returncode:
        return {"state": "실패", "error": "push: " + r.stderr[-300:].replace(token or "~", "***")}
    sha = git(["rev-parse", "--short", "HEAD"], d).stdout.strip()
    shutil.rmtree(d, ignore_errors=True)
    return {"state": "고침", "pages": n, "commit": sha}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    token = (os.environ.get("PUSH_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    repos = json.loads(http(REPOS_URL, raw=True) or "[]")
    repos = [r for r in repos if r["repo"] not in SELF]
    if a.only:
        want = set(a.only.split(","))
        repos = [r for r in repos if r["repo"] in want]
    state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
    os.makedirs(WORK, exist_ok=True)
    results, todo = {}, []
    with cf.ThreadPoolExecutor(4) as ex:
        futs = {ex.submit(scan, r, token, state.get(r["repo"])): r for r in repos}
        for fu in cf.as_completed(futs):
            r = futs[fu]
            st, need = fu.result()
            state[r["repo"]] = st
            if need:
                todo.append((r, need))
    print("보정 필요: %d곳, %d페이지" % (len(todo), sum(len(n) for _, n in todo)), flush=True)
    for i, (r, need) in enumerate(sorted(todo, key=lambda x: x[0]["repo"]), 1):
        try:
            res = fix(r, need, token, a.dry)
        except Exception as e:
            res = {"state": "실패", "error": str(e)[-300:]}
        results[r["repo"]] = res
        if res["state"] == "고침":
            state[r["repo"]]["pushed_at"] = None   # 다음 순찰 때 다시 확인
        print("[%d/%d] %s — %s %s" % (i, len(todo), r["repo"], res["state"], res.get("pages", res.get("error", ""))), flush=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    if not a.dry:
        json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    log = json.load(open(LOG, encoding="utf-8")) if os.path.exists(LOG) else []
    c = {}
    for v in results.values():
        c[v["state"]] = c.get(v["state"], 0) + 1
    log.append({"at": now(), "dry": a.dry, "need_repos": len(todo), "need_pages": sum(len(n) for _, n in todo),
                "result": c, "repos": results})
    json.dump(log[-60:], open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    shutil.rmtree(WORK, ignore_errors=True)
    print("끝:", c)
    if c.get("실패"):
        sys.exit(1)


if __name__ == "__main__":
    main()
