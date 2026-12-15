# Tracking plan (taxonomy) format

Two CSV files in `hackle-tracking-plan/` at the repository root, unless the project keeps its docs elsewhere. UTF-8, a header row, one row per event or property. CSV opens in Excel and Google Sheets and stays reviewable in a pull request.

## `events.csv`

```csv
event_key,description,trigger,value,properties,location,source,status
sign_up,회원가입 완료,가입 API가 성공을 돌려준 직후,,signup_method,src/auth/signup.ts:submitSignup,new,proposed
add_to_cart,장바구니 담기,장바구니 담기 버튼을 눌러 담기가 끝난 직후,상품 가격,product_id;product_name;category,src/cart/cart.tsx:add,new,proposed
purchase,결제 완료,결제 승인 응답을 받은 직후,결제 총액,order_id;item_count;product_ids,src/checkout/pay.ts:pay,existing:GA4,proposed
```

| Column | Content |
| --- | --- |
| `event_key` | The key sent to Hackle. Up to 128 characters, one naming style for the whole plan |
| `description` | What the event means, in the user's language |
| `trigger` | Exactly when it fires (after success, on click, on screen show). The most common source of wrong numbers is two people reading the same name with different moments in mind |
| `value` | What goes in the numeric `value` field, or empty |
| `properties` | Property keys, separated by `;`. Each one is defined in `properties.csv` |
| `location` | `file:function` where the call goes |
| `source` | `new`, `existing:<tool>` when the name comes from an analytics tool already in the code, or `hackle:<experiment or in-app message name>` when a Hackle experiment or campaign needs it |
| `status` | `proposed` → `approved` → `implemented`. Rows the user removes are deleted, not kept as `rejected` |

## `properties.csv`

```csv
scope,property_key,type,example,description,personal_data,status
add_to_cart,product_id,string,p1,상품 ID,no,proposed
add_to_cart,category,string,audio,상품 카테고리,no,proposed
purchase,order_id,string,20261215-0042,주문 번호. 숫자 ID도 문자열로 보낸다,no,proposed
user,grade,string,VIP,회원 등급,no,proposed
```

| Column | Content |
| --- | --- |
| `scope` | The `event_key` the property belongs to, or `user` for a user property |
| `property_key` | Up to 128 characters, case-insensitive: two keys that differ only by case are one property |
| `type` | `string`, `number`, `boolean`, or `array` (elements are strings or numbers only). No objects: flatten them |
| `example` | A realistic value |
| `description` | What it means |
| `personal_data` | `yes` for anything that identifies a person (email, phone, name, address). Those rows need the user's explicit decision before they are sent |
| `status` | As in `events.csv` |

A property used by several events gets one row per event, so each event's definition can be read on its own.

## Google Sheet

When a Google Sheets or Google Drive tool is connected and the user wants a sheet, create one spreadsheet with two tabs, `events` and `properties`, holding exactly the CSV columns above. Give the link. When the review is done, read the sheet back, update the CSV files from it, and implement from the CSV files, so the repository and the sheet agree. Never ask the user to paste a sheet's contents into the chat when a tool can read it.

## Excel file

Without a Google tool, `scripts/tracking_plan.py` (Python 3 standard library only) converts between the CSV files and one `.xlsx`:

| Command | What it does |
| --- | --- |
| `tracking_plan.py export <plan_dir> [-o file.xlsx]` | CSV → `.xlsx` with an `events` and a `properties` sheet, header row frozen, dropdowns for `status`, `type` and `personal_data`. Every cell is text, so long IDs stay exact |
| `tracking_plan.py import <file.xlsx> <plan_dir>` | Reviewed `.xlsx` → CSV. Prints the rows added, removed and changed. Keeps the CSV files' BOM and line endings, and any column the reviewer added. Exits 2 and writes nothing when a sheet or a required column is missing or a key is duplicated |
| `tracking_plan.py bom <plan_dir>` | Adds a UTF-8 BOM to the CSV files so Excel opens Korean text correctly |

The sheet and column names must stay as exported; rows can be added, removed, reordered and edited freely. Tests: `python3 -m pytest scripts/test_tracking_plan.py` (needs pytest and openpyxl).
