# Hackle Plugin

AI 코딩 도구에서 Hackle 을 분석가·연동 엔지니어처럼 쓰게 해 주는 플러그인. [Hackle MCP 서버](https://mcp.hackle.io/mcp) 연결 설정과, 그 도구들을 엮어 쓰는 스킬 9개를 함께 설치한다.

MCP 만 연결하면 "도구 목록"이 생기고, 이 플러그인을 설치하면 "실험 결과 분석해줘" 같은 요청에 맞는 **분석 절차**가 따라온다.

## 설치

### Claude Code

```
/plugin marketplace add hackle-io/hackle-plugins
/plugin install hackle@hackle-plugins
/reload-plugins
```

설치 후 `/mcp` 에서 `plugin:hackle:hackle` 을 선택하고, 브라우저 인증 화면에 Hackle API 키를 입력한다.

> 이미 `claude mcp add ... https://mcp.hackle.io/mcp` 로 Hackle MCP 를 직접 추가해 두었다면 같은 도구가 두 번 보인다. 둘 중 하나를 지운다.

### 로컬에서 바로 써 보기

```bash
claude --plugin-dir ./plugins/hackle
```

## 스킬

요청하면 알맞은 스킬이 자동으로 실행된다. `/hackle:<스킬 이름>` 으로 직접 부를 수도 있다.

### SDK 연동

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `integrate-sdk` | 코드베이스의 플랫폼을 감지해 Hackle SDK 설치·초기화·사용자 식별·이벤트 트래킹까지 연동하고 검증 | "핵클 SDK 연동해줘", "이벤트 트래킹 붙여줘" |
| `migrate-sdk` | Amplitude·Braze 호출을 모두 찾아 매핑표로 정리하고, 래퍼로 병행 수집한 뒤 기능 플래그로 기존 SDK 를 끄는 4단계 마이그레이션 | "앰플리튜드에서 핵클로 옮겨줘", "병행 수집 결과 비교해줘" |

두 스킬은 고객 코드를 수정한다. SDK 키·Admin API 키 같은 비밀 값은 대화나 코드에 쓰지 않고 자리표시로 남긴다.

### A/B 테스트

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `analyze-experiment` | 실험 하나의 설정·유효성·지표별 결과를 보고 배포 / 개선 / 계속 진행 / 중단을 권고 | "장바구니 실험 결과 분석해줘", "이 실험 배포해도 돼?" |
| `monitor-experiments` | 진행 중·일시 정지·최근 종료 실험을 훑어 결정이 필요한 실험을 정리 | "실험 현황 알려줘", "실험 점검해줘" |

### 데이터 분석

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `analyze-chart` | 퍼널·데이터 인사이트·리텐션·사용자 경로 차트 하나를 깊게 분석하고 변화 원인을 추정 | "구매 퍼널 어디서 이탈해?", "이 지표 왜 떨어졌어?" |
| `analyze-data-report` | 데이터 리포트의 모든 차트를 읽고 핵심 요약·우려 지점·회의용 포인트를 정리 | "주간 리포트 요약해줘" |
| `analyze-user-metrics` | 활성 사용자(DAU/WAU/MAU)·리텐션·고착도 추이를 해석 | "DAU 추이 알려줘", "리텐션 어때?" |

### CRM

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `analyze-crm-campaign` | 푸시·인앱·카카오·문자 메시지의 발송·클릭·전환·매출·비용 성과를 캠페인 단위 또는 채널 전체로 분석 | "지난주 푸시 성과 알려줘", "캠페인 전환율 비교해줘" |

### 브리핑

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `brief` | 사용자 지표·실험·CRM 캠페인의 변화를 일간 또는 주간으로 요약하고 우선순위를 제안 | "오늘 브리핑 해줘", "이번 주 요약해줘" |

## 알아둘 점

- SDK 연동 스킬을 뺀 나머지는 조회만 한다. 실험 시작/종료, 차트 수정, 메시지 발송, 기능 플래그 생성은 대시보드에서 한다.
- SDK 연동 스킬은 코드를 쓰기 전에 docs.hackle.io 의 해당 플랫폼 문서를 읽는다. 플랫폼별 정확한 문법과 버전 조건은 문서가 기준이다.
- 연동 후 이벤트가 Hackle 에 도착했는지는 MCP 로 확인할 수 없다. 스킬은 빌드·디버그 로그·네트워크 요청까지 확인하고, 도착 여부는 대시보드에서 볼 항목으로 넘긴다.
- MCP 가 지원하지 않는 요청을 받으면 스킬이 `feedback-submit` 으로 Hackle 팀에 피드백을 보낼지 묻는다.

## 요구 사항

- Claude Code
- Hackle 계정과 API 키

## 저장소 구조

```text
.claude-plugin/
  marketplace.json          # 마켓플레이스 카탈로그
plugins/
  hackle/
    .claude-plugin/
      plugin.json           # 플러그인 매니페스트 (버전은 여기서 관리)
    .mcp.json               # Hackle MCP 서버 연결 설정
    skills/
      analyze-chart/
      analyze-crm-campaign/
      analyze-data-report/
      analyze-experiment/
      analyze-user-metrics/
      brief/
      integrate-sdk/
        references/platforms.md     # 플랫폼 판별표, 문서 경로, JS 기준 API
      migrate-sdk/
        references/                 # 단계별 절차(mapping, wrapper, app, cutover)와 Amplitude·Braze 대응표
        examples/                   # 웹·Android·iOS 래퍼 예제 코드
      monitor-experiments/
```

## 스킬을 고치거나 추가할 때

- 스킬은 `plugins/<플러그인>/skills/<이름>/SKILL.md` 한 파일이다. frontmatter 의 `description` 이 실행 조건이므로, 사용자가 실제로 쓸 한국어 표현을 함께 적는다.
- 스킬 본문에는 Hackle MCP 서버가 실제로 제공하는 도구 이름만 쓴다.
- 수정 후 `claude plugin validate .` 로 매니페스트를 검증한다.
