# Tracking plan (taxonomy) format

Two CSV files in `hackle-tracking-plan/` at the repository root, unless the project keeps its docs elsewhere. UTF-8, a header row, one row per event or property. The CSV files are what the repository keeps and what code is written from; people review a spreadsheet laid out like Hackle's taxonomy template (see "Review copy").

## `events.csv`

```csv
event_key,screen,description,trigger,value,properties,location,source,status
sign_up,회원가입 화면 > 가입 완료 버튼,회원가입 완료,가입 API가 성공을 돌려준 직후,,signup_method,src/auth/signup.ts:submitSignup,new,proposed
add_to_cart,상품 상세 > 장바구니 담기 버튼,장바구니 담기,장바구니 담기 버튼을 눌러 담기가 끝난 직후,상품 가격,product_id;product_name;category,src/cart/cart.tsx:add,new,proposed
purchase,주문서 > 결제하기 버튼,결제 완료,결제 승인 응답을 받은 직후,결제 총액,order_id;item_count;product_ids,src/checkout/pay.ts:pay,existing:GA4,proposed
```

| Column | Content |
| --- | --- |
| `event_key` | The key Hackle receives, including a prefix a wrapper adds. Up to 128 characters, one naming style for the whole plan. A key built at runtime keeps its placeholder in braces (`footer_{link}_click`) |
| `screen` | Where in the product the user is and what they touch, in words a PO or marketer uses: screen or menu, then the element (`상품 상세 > 장바구니 담기 버튼`, `앱 전체`, `서버: 결제 승인`). Only the place: what happens goes in `description`, so the two never repeat each other. When platforms label it differently, name each (`웹: 내 예약 > 취소 버튼 / 앱: 예약 상세 > 취소`). Use the names the product shows (menu labels, button text), not component, file or function names. A reviewer who has not read the code finds the feature by this column |
| `description` | What the event means, in the user's language. A row from an existing call whose definition the plan changes starts with `변경: <what changes>`; an existing call kept as it is does not |
| `trigger` | Exactly when it fires (after success, on click, on screen show). The most common source of wrong numbers is two people reading the same name with different moments in mind |
| `value` | What goes in the numeric `value` field, or empty |
| `properties` | Property keys, separated by `;`. Each one is defined in `properties.csv` |
| `location` | `file:function` of the call site (not a tracking wrapper), for developers. Several places: separate them with `; ` in the same row |
| `source` | `new`; `existing:<tool>` when the name comes from tracking already in the code, where `<tool>` is the vendor (`existing:GA4`, `existing:hackle`) or, for an in-house logger, its function name (`existing:logEvent`); or `hackle:<experiment or in-app message name>` when a Hackle experiment or campaign needs it |
| `status` | `proposed` → `approved` → `implemented`; `implemented` means Hackle receives it now, so calls of another tool or an in-house logger start as `proposed`. `excluded`: something that exists in the code but the plan keeps out of Hackle on purpose (an event that duplicates an automatic one such as `$app_open`, a key declared but never sent, a personal-data property awaiting the user's decision); its `description` says why. Rows the user removes are deleted, not kept as `rejected` |

## `properties.csv`

```csv
scope,property_key,type,example,description,trigger,personal_data,status
add_to_cart,product_id,string,p1,상품 ID,,no,proposed
purchase,order_id,string,20261215-0042,주문 번호. 숫자 ID도 문자열로 보낸다,,no,proposed
user,$userId,string,M10293,회원 번호,sign_up; login; 앱 시작 시 저장된 로그인 복원,no,proposed
user,grade,string,VIP,회원 등급,login; 등급이 바뀐 직후,no,proposed
crm,push_marketing,string,SUBSCRIBED,푸시 마케팅 수신 동의,sign_up; login; 설정 화면에서 동의를 바꾼 직후,no,proposed
```

| Column | Content |
| --- | --- |
| `scope` | The `event_key` the property belongs to; `user` for `$userId`, `$deviceId` or a user property; `identifier` for a custom identifier the app sets (`workspaceId` in the SDK's identifiers, written as the app names it, without a `$`); `crm` for a CRM property (phone number, subscription status) |
| `property_key` | Up to 128 characters, case-insensitive: two keys that differ only by case are one property |
| `type` | `string`, `number`, `boolean`, or `array` (elements are strings or numbers only). No objects: flatten them |
| `example` | A realistic value |
| `description` | What it means |
| `trigger` | `user`, `identifier` and `crm` rows: when the value is set or updated. Name the events it is set at by their exact `event_key`, with any prefix a wrapper adds (`msg_login_success`, not `login_success`), or the row is not shown under that event; then any other moment in words a PO uses (`등급이 바뀐 직후`, `앱을 열 때마다`), not component or function names. Words around the keys, such as a `추정:` prefix, do not stop the match. Empty for an event property, which is sent with its event |
| `personal_data` | `yes` for anything that identifies a person (email, phone, name, address). Those rows need the user's explicit decision before they are sent |
| `status` | As in `events.csv` |

A property used by several events gets one row per event, so each event's definition can be read on its own.

Columns people review (`screen`, `description`, `trigger`) are written for a PO: no component, file, hook or function names there; `location` carries the code. A cell you could only guess from a key or function name, not read from what the code does around the call or from a comment, starts with `추정:` (`추정: 버튼을 누른 직후`), so the reviewer knows which ones to check. A large existing plan will have many: count them in the review message rather than writing a confident guess.

User properties stay on the user once set: the SDK sends them with every later event, so they are set at the moments in `trigger`, not on every screen. Typical moments: sign-up, login and session restore (the values the server returns about the member), and the moment the value changes (a grade, a plan, a setting).

CRM rows, when the service sends push, Kakao or SMS messages through Hackle: the phone number (`phone_number`, personal data) and the subscription status per channel and kind (`push_marketing`, `push_information`, `kakao_marketing`, `kakao_information`, `sms_marketing`, `sms_information`, values `SUBSCRIBED` / `UNSUBSCRIBED`). Their `trigger` is where the app learns or changes the consent: sign-up, login (the stored consent from the server) and the consent setting. A status never set stays `UNKNOWN`, and campaigns that require consent skip that user. These are set with the SDK's phone number and subscription functions, not as user properties; the rows record what is set and when.

## Review copy

`scripts/tracking_plan.py export` writes an `.xlsx` laid out like Hackle's taxonomy template:

- **`이벤트` sheet**: one row per event (화면, 이벤트 키, 이벤트 설명, 트리거, value, 상태, 코드 위치, 출처), followed by one row per property of that event (속성 유형 `Event Property`, 속성 이름, 속성 설명, 타입, 예시 값, 개인정보, 상태). Under an event, the user identifiers, user properties and CRM properties whose `trigger` names it are also listed (속성 유형 `User Identifier`, `User Property`, `CRM`), so a reader sees what each event updates about the user. Those rows are a mirror: they are edited in `사용자`.
- **`사용자` sheet**: every `user`, `identifier` and `crm` row (유형, 이름, 설명, 수집 시점, 타입, 예시 값, 개인정보, 상태).

Event rows are bold on a grey fill, the header row is frozen, and 상태, 타입, 개인정보, 속성 유형 and 유형 have dropdowns. Every cell is text, so long IDs stay exact.

| Command | What it does |
| --- | --- |
| `tracking_plan.py export <plan_dir> [-o file.xlsx]` | CSV → the review `.xlsx` above |
| `tracking_plan.py import <file.xlsx> <plan_dir>` | Reviewed `.xlsx` → CSV. Prints the rows added, removed and changed. Keeps the CSV files' BOM and line endings, and any column the reviewer added. Exits 2 and writes nothing when a sheet or a required column is missing, a property comes before any event, or a key is duplicated |
| `tracking_plan.py bom <plan_dir>` | Adds a UTF-8 BOM to the CSV files so Excel opens Korean text correctly |

In the review copy, a reviewer adds a property by inserting a row under its event (속성 유형 may stay empty), and a user or CRM property by adding a row to `사용자`. Sheet and column names must stay as exported. Tests: `python3 -m pytest scripts/test_tracking_plan.py` (needs pytest and openpyxl).

## Google Sheet

When a Google Drive tool is available, make the review copy a Google Sheet with the same layout: run `export`, then upload the `.xlsx` with Drive `create_file` (content type `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`), which converts it to a Google Sheet with both sheets, the dropdowns and the frozen header. Give the link. Do not rebuild the layout cell by cell.

When the review is done, download the sheet as `.xlsx` (Drive `download_file_content` with `exportMimeType` `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`), save it, and run `import` on it, so the repository and the sheet agree. Never ask the user to paste a sheet's contents into the chat when a tool can read it.
