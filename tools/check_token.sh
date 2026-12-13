#!/usr/bin/env bash
# PUSH_TOKEN이 살아 있고 콘텐츠 저장소에 쓸 수 있는지 먼저 확인한다.
# 토큰 값은 찍지 않는다. 실패하면 무엇을 고칠지 한국어로 알려 주고 멈춘다.
set -u
T="$(printf '%s' "${PUSH_TOKEN:-}" | tr -d '[:space:]')"
RAW_LEN=${#PUSH_TOKEN}
if [ -z "$T" ]; then echo "::error::Secrets에 PUSH_TOKEN이 없습니다"; exit 1; fi
[ "$RAW_LEN" != "${#T}" ] && echo "::warning::PUSH_TOKEN 앞뒤에 공백·줄바꿈이 섞여 있습니다(자동으로 지우고 씀). Secrets에 다시 붙여 넣을 때 공백 없이 넣어 주세요."
case "$T" in
  ghp_*) KIND="classic 토큰(ghp_)";;
  github_pat_*) KIND="fine-grained 토큰(github_pat_)";;
  *) KIND="알 수 없는 형식(ghp_ 또는 github_pat_로 시작해야 함 — 토큰 이름이나 다른 값을 넣었을 수 있음)";;
esac
echo "토큰 형식: $KIND, 길이 ${#T}"
CODE=$(curl -s -o /tmp/u.json -w '%{http_code}' -H "Authorization: Bearer $T" https://api.github.com/user)
if [ "$CODE" != "200" ]; then
  echo "::error::PUSH_TOKEN이 GitHub에서 거부됨(HTTP $CODE). 만료·삭제됐거나 값이 잘못 붙여 넣어졌습니다. 새 토큰을 만들어 이 저장소 Settings → Secrets and variables → Actions → PUSH_TOKEN에 다시 넣어 주세요."
  exit 1
fi
echo "토큰 주인: $(python3 -c 'import json;print(json.load(open("/tmp/u.json")).get("login"))')"
EXP=$(curl -sI -H "Authorization: Bearer $T" https://api.github.com/user | grep -i '^github-authentication-token-expiration:' | cut -d' ' -f2- | tr -d '\r')
[ -n "$EXP" ] && echo "토큰 만료일: $EXP"
# 쓰기 권한 확인: 저장소 하나에 대해 push 권한이 있는지
R="${CHECK_REPO:-ahn_boat_lab_town}"
PUSH=$(curl -s -H "Authorization: Bearer $T" "https://api.github.com/repos/adminmrobo/$R" | python3 -c 'import json,sys;d=json.load(sys.stdin);print((d.get("permissions") or {}).get("push"))')
if [ "$PUSH" != "True" ]; then
  echo "::error::토큰은 살아 있지만 adminmrobo/$R 에 쓸 권한이 없습니다(push=$PUSH). classic이면 repo 범위, fine-grained면 All repositories + Contents: Read and write 로 만들어 주세요."
  exit 1
fi
echo "토큰 확인 통과: 콘텐츠 저장소에 쓸 수 있음"
