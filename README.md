# Hackle Plugin for Claude

Claude(웹·데스크탑 앱)와 Claude Code 에서 [Hackle](https://hackle.io) 을 데이터 분석가·연동 엔지니어처럼 쓸 수 있게 해 주는 플러그인입니다.

설치하면 두 가지가 함께 들어옵니다.

- **Hackle MCP 연결**: Claude 가 워크스페이스의 실험, 차트, 데이터 리포트, CRM 캠페인, 사용자 지표를 읽을 수 있습니다.
- **스킬 9개**: "실험 결과 분석해줘", "핵클 SDK 연동해줘" 같은 요청에 맞는 작업 절차입니다. 숫자를 잘못 읽기 쉬운 지점(덜 끝난 기간, 서로 다른 전환율 분모 등)을 걸러 내고, 다음에 할 일까지 정리합니다.

## 설치

### Claude 웹·데스크탑 앱

[claude.ai](https://claude.ai) 와 데스크탑 앱에서 같은 방법으로 설치합니다.

1. 왼쪽 사이드바에서 **Customize** 를 열고 **Plugins** 탭으로 갑니다.
2. **Add → Add marketplace → Add from a repository** 를 누르고 `hackle-io/hackle-plugins` 를 입력합니다.
3. 목록에 나온 `hackle` 플러그인을 선택해 **Add** 를 누릅니다.
4. Hackle 연결 인증 화면이 뜨면 Hackle API 키를 입력합니다.

데스크탑 앱의 **Code** 탭에서는 입력창 옆 **+ → Plugins → Browse plugins** 에서도 설치할 수 있습니다. 메뉴 이름은 앱 버전에 따라 조금 다를 수 있습니다.

### Claude Code

Claude Code 에서 아래 명령을 차례로 입력합니다.

```
/plugin marketplace add hackle-io/hackle-plugins
/plugin install hackle@hackle-plugins
/reload-plugins
```

그다음 `/mcp` 에서 `plugin:hackle:hackle` 을 선택하고, 브라우저에 뜨는 인증 화면에 Hackle API 키를 입력합니다.

> Hackle MCP 를 `claude mcp add ... https://mcp.hackle.io/mcp` 로 이미 직접 추가했다면 같은 도구가 두 번 보입니다. 둘 중 하나를 지워 주세요.

### 조직 전체에 배포 (Team·Enterprise)

조직 Owner 가 **Organization settings → Plugins & skills** 의 **Marketplaces** 탭에서 `hackle-io/hackle-plugins` 를 추가하고, **Inventory** 탭에서 `hackle` 의 **Default access** 를 지정하면 구성원 모두에게 설치됩니다. Cowork 와 Skills 가 먼저 켜져 있어야 합니다.

### 업데이트 (Claude Code)

터미널에서 실행한 뒤 Claude Code 를 다시 시작합니다.

```bash
claude plugin marketplace update hackle-plugins
claude plugin update hackle@hackle-plugins
```

## 사용법

원하는 일을 말하면 알맞은 스킬이 자동으로 실행됩니다. `/hackle:<스킬 이름>` 으로 직접 부를 수도 있습니다.

### A/B 테스트

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `analyze-experiment` | 실험 하나의 설정·유효성·지표별 결과를 보고 배포 / 개선 / 계속 진행 / 중단을 권고합니다 | "장바구니 실험 결과 분석해줘", "이 실험 배포해도 돼?" |
| `monitor-experiments` | 진행 중·일시 정지·최근 종료된 실험을 훑어 결정이 필요한 실험을 정리합니다 | "실험 현황 알려줘", "실험 점검해줘" |

### 데이터 분석

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `analyze-chart` | 퍼널·데이터 인사이트·리텐션·사용자 경로 차트 하나를 깊게 분석하고 변화 원인을 추정합니다 | "구매 퍼널 어디서 이탈해?", "이 지표 왜 떨어졌어?" |
| `analyze-data-report` | 데이터 리포트의 모든 차트를 읽고 핵심 요약·우려 지점·회의용 포인트를 정리합니다 | "주간 리포트 요약해줘" |
| `analyze-user-metrics` | 활성 사용자(DAU/WAU/MAU)·리텐션·고착도 추이를 해석합니다 | "DAU 추이 알려줘", "리텐션 어때?" |

### CRM

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `analyze-crm-campaign` | 푸시·인앱·카카오·문자 메시지의 발송·클릭·전환·매출·비용 성과를 캠페인 단위 또는 채널 전체로 분석합니다 | "지난주 푸시 성과 알려줘", "캠페인 전환율 비교해줘" |

### 브리핑

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `brief` | 사용자 지표·실험·CRM 캠페인의 변화를 일간 또는 주간으로 요약하고 우선순위를 제안합니다 | "오늘 브리핑 해줘", "이번 주 요약해줘" |

### SDK 연동

| 스킬 | 하는 일 | 이렇게 말하면 실행 |
| --- | --- | --- |
| `integrate-sdk` | 코드베이스의 플랫폼을 감지해 Hackle SDK 설치·초기화·사용자 식별을 연동하고, 트래킹 플랜(이벤트·속성 정의)을 CSV 나 구글 시트로 먼저 만들어 검토를 받은 뒤 이벤트를 넣고 검증합니다 | "핵클 SDK 연동해줘", "이벤트 트래킹 붙여줘" |
| `migrate-sdk` | Amplitude·Braze 호출을 모두 찾아 매핑표로 정리하고, 일정 기간 두 도구에 함께 수집해 숫자를 비교한 뒤 기능 플래그로 기존 SDK 를 끄는 4단계로 옮깁니다 | "앰플리튜드에서 핵클로 옮겨줘", "병행 수집 결과 비교해줘" |

SDK 연동 스킬은 저장소의 코드를 읽고 고치므로 Claude Code 나 데스크탑 앱의 Code 탭에서 쓰세요. 코드를 쓰기 전에 [Hackle 개발자 문서](https://docs.hackle.io)의 해당 플랫폼 페이지를 읽고, 단계마다 멈춰 검토를 요청합니다.

## 알아 두세요

- **SDK 연동 스킬만 코드를 수정합니다.** 나머지 스킬은 Hackle 데이터를 읽기만 합니다. 실험 시작·종료, 차트 수정, 메시지 발송, 기능 플래그 생성은 Hackle 대시보드에서 해 주세요.
- **비밀 값은 대화에 넣지 마세요.** SDK 키 같은 비밀 값은 스킬이 설정 파일의 자리표시로 남기고, 값은 직접 채우도록 안내합니다.
- **소스 코드와 데이터는 AI 서비스로 전송됩니다.** Claude 가 읽은 코드와 Hackle MCP 가 가져온 데이터는 Claude 에 전달됩니다. 회사 정책을 먼저 확인해 주세요.
- **이벤트 도착 여부는 대시보드에서 확인합니다.** MCP 로는 수집된 이벤트를 볼 수 없어서, 스킬은 빌드·디버그 로그·네트워크 요청까지 확인하고 나머지는 확인할 항목으로 알려 드립니다.
- 스킬이 처리하지 못하는 요청은 Hackle 팀에 피드백으로 보낼지 묻습니다.

## 요구 사항

- Claude(웹·데스크탑 앱) 또는 [Claude Code](https://claude.com/claude-code)
- Hackle 계정과 API 키

## 라이선스

[MIT](LICENSE)

## 문의

[Hackle](https://hackle.io) 또는 이 저장소의 Issues 로 알려 주세요.
