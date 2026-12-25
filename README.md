# ahnboat_translations

ahnboat.xyz 공개 콘텐츠의 외국어판(en·zh·ja·ru·uz·vi)과 지식 색인(온톨로지)을 콘텐츠 저장소에 **한 번에 올리기** 위한 작업 보관소입니다. 사이트에 보이는 저장소가 아닙니다.

## 들어 있는 것
- `repos/<저장소>/config.json` — 언어팩 설정(번역할 원본 페이지 목록)
- `repos/<저장소>/tm/<언어>.json` — 번역 메모리(검사를 통과한 번역). 페이지는 실행할 때 이것으로 조립합니다
- `partial/<저장소>/` — 이미 몇 개 언어가 있던 저장소의 빠진 언어(대개 vi) 설정·번역 메모리. 실행기가 `tools/add_langs.py`로 새 언어판을 만들고 기존 번역판의 언어 메뉴에만 새 언어를 더함(본문은 그대로)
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
- `config.json`의 `noJsPages`: 번역하면 스크립트가 깨지는 페이지(한국어 낱말을 데이터 열쇠로 쓰는 실습 등). 화면 글만 옮기고 스크립트 속 글은 한국어로 둡니다.
- 언어팩 패치(이 저장소판): JSON 데이터 블록 번역, 숫자 검사(만·억·조, 나라별 천 단위), 태그 속성 비교, 스크립트 조회 열쇠 보호, `noJsPages`.
- 지식 색인 패널(kg/kgx.js)은 언어별 사본(kgx.en.js 등)을 만들어 번역판이 읽게 합니다(사전: `tools/kgx_ui.json`).
- 번역 모델: Claude Haiku 5.5, 검사에서 걸린 문장은 Sonnet 5.5로 다시. uz·ru·vi는 원어민 검수 전입니다.
- 바깥 파일(`assets/*.js`)에 들어 있는 화면 글자는 언어팩이 옮기지 않습니다(일부 저장소의 지식 색인 패널 글씨 등).
- 이미 외국어판이 있던 저장소에 새로 붙인 지식 색인은 한국어 원본에만 들어갑니다.

## 2026-11-29 보강
- **휴대폰 가로 넘침 보정**: 번역판(한국어 원본 제외)에만 줄바꿈 보정 스타일(`<style id="i18n-wrap">`)을 넣는다. 긴 낱말은 줄바꿈하고, 표는 자기 안에서만 가로로 스크롤한다. 메뉴는 여러 줄로 감거나 자기 안에서 스크롤한다. 넘치던 57쪽 중 56쪽을 바로잡았다.
- **바깥 스크립트 화면 글**: `repos/<저장소>/ext_ui.json`(29개 저장소, 64개 파일)의 사전으로 `assets/x.<언어>.js` 사본을 만들고, 번역판이 그 사본을 읽게 한다. 조회 열쇠로 쓰는 문자열은 옮기지 않는다.
- **지식 색인 패널**: `kg/kgx.js`뿐 아니라 `assets/kgx.js`도 언어별 사본을 만든다.
- **퀴즈 속성**: `data-q`·`data-fx`·`data-rl` 속성에 든 JSON의 한글 값을 옮긴다(언어팩 `jsonAttrs`).
- **숫자 검사**: '12월'처럼 달 이름이 낱말로 바뀌는 경우를 허용한다.

## 2026-11-29 (2) 끊긴 언어 링크·남은 문장
- **빠진 쪽 채우기**: 이미 있던 언어인데 몇 쪽만 없던 저장소(Fish Market 5쪽, 데이터 시각화 강의 12쪽)는 `partial/<저장소>/config.json`의 `fill`에 적은 쪽만 새로 만든다(있는 파일은 건드리지 않음).
- **폴더형 하위 폴더 자리**: `site/x.html`의 언어판은 `site/<언어>/x.html`에 둔다(예전 `vi/site/` 자리는 치운다). 바깥 파일 경로도 그 자리에 맞춘다.
- **404 안내**: 번역판이 없는 주소로 가면 그 언어로 "아직 번역판이 없다"고 알리고, 한국어 원본과 그 언어 목차로 가는 링크를 보여 준다(`404.html`, 저장소가 직접 만든 404는 그대로).
- **검사 완화(재번역 없이 통과)**: `&#x27;` 같은 문자 참조의 숫자, `&gt;`·`&quot;`를 글자로 쓴 것, 서수(11차), 앞뒤 공백, 언어 목록의 '한국어'.
- 남은 미번역: 약 7,200단위(0.4%).

## 2026-12-25 GPT 이미지 갤러리·식구 이미지 라이브러리 추가
- **그림 목록 사전**: 글이 `catalog.json` 같은 바깥 JSON에 있는 저장소는 `repos/<저장소>/data_dict.json`에 옮길 열쇠를 적는다. 실행기가 `tools/data_dict.py`로 `i18n/<언어>.json` 사전을 만들고, 번역판이 목록을 읽은 뒤 덧입힌다. 원본 JSON은 그대로다. 새 그림의 설명은 번역하기 전까지 한국어로 보인다.
- **겹친 템플릿**: `${조건?`…장 더 보기`:'없음'}`처럼 식 안에 든 문자열도 뽑아 옮긴다.
- **이름표**: `rules/glossary/05_characters.json`에 작화선생·초파리 연구실 표기를 정했다.
