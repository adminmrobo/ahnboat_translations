#!/usr/bin/env python3
"""콘텐츠 저장소에 올릴 토큰을 고른다 (GitHub Actions에서 실행).

1) Secrets의 PUSH_TOKEN
2) 콘텐츠 관리실에 등록한 토큰 — ahnboat_lab_cover_status/data/admin_vault.enc 를
   관리자 비밀번호(HUB_KEY = ADMIN_PASSWORD)로 풀어서 꺼냄
살아 있고 쓰기 권한이 있는 첫 토큰을 GITHUB_ENV의 GOOD_TOKEN으로 넘긴다. 토큰 값은 화면에 남기지 않는다.
"""
import json, os, sys, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
VAULT = "https://raw.githubusercontent.com/adminmrobo/ahnboat_lab_cover_status/main/data/admin_vault.enc"
CHECK_REPO = os.environ.get("CHECK_REPO", "drawing_lab_13")


def api(path, t):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "Authorization": "Bearer " + t, "Accept": "application/vnd.github+json"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        return r.status, json.loads(r.read() or b"{}"), r.headers.get("github-authentication-token-expiration")
    except urllib.error.HTTPError as e:
        return e.code, {}, None


def test(name, t):
    if not t:
        print("%s: 없음" % name); return False
    print("::add-mask::%s" % t)
    code, me, exp = api("/user", t)
    if code != 200:
        print("%s: GitHub에서 거부됨(HTTP %d) — 만료·삭제·재발급된 옛 값" % (name, code)); return False
    code, repo, _ = api("/repos/adminmrobo/%s" % CHECK_REPO, t)
    push = (repo.get("permissions") or {}).get("push")
    print("%s: 살아 있음(주인 %s, 만료 %s), %s 쓰기 권한=%s" % (name, me.get("login"), exp or "없음", CHECK_REPO, push))
    return bool(push)


def vault_token():
    key = os.environ.get("HUB_KEY", "")
    if not key:
        print("관리실 토큰: 이 저장소 Secrets에 ADMIN_PASSWORD(또는 HUB_KEY)가 없어 금고를 못 엶"); return ""
    try:
        import hubcrypt
        blob = urllib.request.urlopen(VAULT, timeout=30).read()
        return (json.loads(hubcrypt.decrypt(blob, key)).get("token") or "").strip()
    except Exception as e:
        print("관리실 토큰: 금고를 열지 못함(%s) — 관리자 비밀번호가 다름" % type(e).__name__); return ""


def main():
    good = ""
    t = (os.environ.get("PUSH_TOKEN") or "").strip()
    if test("PUSH_TOKEN", t):
        good = t
    else:
        t = vault_token()
        if test("관리실 토큰(admin_vault)", t):
            good = t
    if not good:
        print("::error::쓸 수 있는 토큰이 없습니다. 위 줄의 이유를 보세요(비밀번호 없음 / 토큰 거부 / 쓰기 권한 없음).")
        sys.exit(1)
    with open(os.environ["GITHUB_ENV"], "a") as f:
        f.write("GOOD_TOKEN=%s\n" % good)
    print("토큰 확인 통과")


if __name__ == "__main__":
    main()
