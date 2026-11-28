# ahnboat_translations

ahnboat.xyz 공개 콘텐츠의 외국어판(en·zh·ja·ru·uz·vi)을 만드는 작업 보관소입니다. 사이트에 보이는 저장소가 아닙니다.

- `batches_state.json` — 보낸 번역 일괄 요청(Batch) 목록과 요청 번호 → 저장소·묶음 대응
- `repos/<저장소>/config.json` — 저장소별 언어팩 설정(번역 대상 페이지 목록)
- `repos/<저장소>/work/` — 번역 결과(`*.out.json`)와 사용 기록(`cost.csv`) — 결과가 오면 채워집니다
- `tools/` — 일괄 요청 보내기·상태 보기·결과 수거 스크립트

도구: [ahnboat_lab_langpack](https://github.com/adminmrobo/ahnboat_lab_langpack). 번역 모델: Claude Haiku 5.5(6개 언어), 재시도는 한 단계 위.
uz·ru·vi는 원어민 검수 전입니다.
