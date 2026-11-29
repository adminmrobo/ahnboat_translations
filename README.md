# ahnboat_translations

ahnboat.xyz 공개 콘텐츠의 외국어판(en·zh·ja·ru·uz·vi)과 지식 색인(온톨로지)을 콘텐츠 저장소에 **한 번에 올리기** 위한 작업 보관소입니다. 사이트에 보이는 저장소가 아닙니다.

## 들어 있는 것
- `repos/<저장소>/config.json` — 언어팩 설정(번역할 원본 페이지 목록)
- `repos/<저장소>/tm/<언어>.json` — 번역 메모리(검사를 통과한 번역). 페이지는 실행할 때 이것으로 조립합니다
- `repos/<저장소>/kg/` — 지식 색인 초안(자동 색인 `auto: autokg-…` 또는 AI 초안 `auto: llmkg-…`, 신뢰도 low)과 다시 붙이기 도구
- `tools/apply_to_repos.py` — 한 번에 올리기 실행기 · `tools/langpack/` — 언어팩(JSON 데이터 블록 번역 패치 포함)
- `batches_state.json` · `repos/<저장소>/cost.csv` — 번역 요청 기록과 실제 토큰 사용량

## 올리는 법 (둘 중 하나)

**A. GitHub에서 버튼으로 (권장)**
1. GitHub → Settings → Developer settings → Fine-grained tokens → 새 토큰: Repository access = All repositories, Permissions → Contents: Read and write
2. 이 저장소 Settings → Secrets and variables → Actions → `PUSH_TOKEN`으로 등록
3. Actions → "한 번에 올리기" → Run workflow (처음엔 `dry` 체크로 시험, 그다음 그대로 실행)
4. 끝나면 `logs/apply_log.json`에 저장소별 결과가 남습니다

**B. 집 컴퓨터에서**
```
git clone https://github.com/adminmrobo/ahnboat_translations
cd ahnboat_translations
python3 tools/apply_to_repos.py --dry --only blockchain_finance_ch01   # 시험
python3 tools/apply_to_repos.py                                         # 전부
```

## 실행기가 하는 일
저장소마다: 받기 → 지식 색인 붙이기(본문은 그대로) → 6개 언어판 조립(`이름.en.html` 등, 언어 전환 메뉴 포함) → 7개 언어 README → 커밋(작성자·커미터 adminmrobo) → 푸시. 바뀐 것이 없으면 건너뜁니다.

## 알아 둘 점
- 번역 모델: Claude Haiku 5.5, 검사에서 걸린 문장은 Sonnet 5.5로 다시. uz·ru·vi는 원어민 검수 전입니다.
- 바깥 파일(`assets/*.js`)에 들어 있는 화면 글자는 언어팩이 옮기지 않습니다(일부 저장소의 지식 색인 패널 글씨 등).
- 이미 외국어판이 있던 저장소에 새로 붙인 지식 색인은 한국어 원본에만 들어갑니다.
