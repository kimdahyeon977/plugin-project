# AI Incident Auto-Responder — Codex Plugin

카카오페이증권 MTS처럼 반복 전산장애를 겪는 라이브 금융 서비스를 위해,
장애를 24시간 자동 감지하고 AI(Codex)가 진단·조치·보고까지 수행하는 Codex 플러그인입니다.

## 왜 이 문제인가 (공개 근거)

- 카카오페이증권 MTS 전산장애: 2022~2025년 37건, 2026년 1~3월에만 5건 —
  [전자신문](https://www.etnews.com/20260306000240)
- 2025년 10월 한 달 4회 '먹통', 매매 체결 지연·누락 —
  [네이트뉴스](https://news.nate.com/view/20251027n02780),
  [다음(단독)](https://v.daum.net/v/20251008005022298)
- 금융감독원 IT 현장점검 실시 — [FETV](https://www.fetv.co.kr/news/articleView.html?idxno=300324)
- 반복 장애로 경영 신뢰 문제까지 확산 —
  [한국반도체신문](https://hbnpress.com/news/view/1065576061259490),
  [더팩트](https://news.tf.co.kr/read/economy/2298511.htm)
- 산업 전반: 가입자 500만+ 증권사 9곳 전산장애 194건(2022~2025) —
  [녹색경제신문](https://www.greened.kr/news/articleView.html?idxno=337700)

내부 시스템 접근 권한이 없으므로, 공개된 장애 패턴(매매 체결 지연, 접속 지연/먹통)을
재현하는 모의 MTS 서비스에 대해 전체 파이프라인을 검증하는 **범용 AIOps 도구**로 구현했습니다.

## 동작 구조

```
장애 주입 → watcher 데몬이 헬스체크 폴링으로 감지 (임계값 + 지속시간)
  → Codex(`codex exec`)가 근본원인 진단(RCA)
  → policy.yaml 정책에 따라:
      auto     → 즉시 자동 실행 (스케일아웃, 캐시 초기화, 트래픽 배제 등)
      approval → Discord 웹훅으로 승인 요청 → 타임아웃 시 에스컬레이션
  → 조치 후 헬스 재확인 통과 시에만 RESOLVED (미해소 시 ESCALATED)
  → Codex가 인시던트 리포트 자동 작성 (실패 시 템플릿 폴백)
```

- 감지 대상 패턴: `EXECUTION_DELAY`(체결 지연), `CONNECTIVITY_OUTAGE`(접속 먹통)
- 자동/승인 구분은 운영자가 `src/policy.yaml`에서 직접 지정
- 모든 판단·조치는 `var/audit.jsonl` 감사로그에 기록
- Discord 전송 실패 시 `var/undelivered.jsonl`에 로컬 폴백 기록 (알림 유실 방지)

## 실행 방법

```bash
# 1) (선택) HTTP 모의 MTS 서비스 기동 — 장애 주입 API 포함
python3 src/mock_service/server.py --port 8642

# 2) 데몬 기동 (Discord 알림을 쓰려면 DISCORD_WEBHOOK_URL 환경변수 설정)
python3 src/run.py --service-url http://127.0.0.1:8642
#   또는 in-process 모의 서비스로 바로 장애 주입:
python3 src/run.py --inject EXECUTION_DELAY

# 3) 장애 주입 (HTTP 모드)
curl -X POST http://127.0.0.1:8642/inject/CONNECTIVITY_OUTAGE

# 4) 승인 필요 조치에 대한 운영자 결정
python3 src/approve.py <incident_id> <action_id> approve   # 또는 deny
```

외부 연동은 두 가지뿐이며 모두 opt-in입니다: `DISCORD_WEBHOOK_URL`이 설정된 경우의
Discord 웹훅 전송, 그리고 로컬에 설치된 `codex` CLI 호출. 둘 다 없어도
데몬은 폴백(로컬 파일 기록, 템플릿 리포트)으로 동작합니다.

## 검증

```bash
python3 -m pytest -q   # 42 tests
```

- 모의 장애 주입 → 감지(지속 임계) → 자동/승인 분기 → 타임아웃 에스컬레이션 e2e 테스트
- 해결 재확인: 장애가 지속되면 RESOLVED 대신 ESCALATED 처리 검증
- 파일 승인 인박스, 알림 폴백, AI 리포트 폴백 단위 테스트

## 제출물 패키징

```bash
./package_submission.sh   # src/ + README.md + logs/ 만 담은 submission.zip 생성
```

`logs/`에는 개발 중 Codex CLI 세션의 원본 대화 로그가 그대로 들어갑니다 (편집·발췌 금지).
