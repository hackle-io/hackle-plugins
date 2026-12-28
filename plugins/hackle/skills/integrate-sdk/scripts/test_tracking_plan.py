"""Tests for tracking_plan.py. Run: python3 -m pytest scripts/test_tracking_plan.py

openpyxl is used only here, to read and edit the .xlsx the way a spreadsheet app would.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import tracking_plan as tp

openpyxl = pytest.importorskip("openpyxl")

EVENTS = (
    "event_key,screen,description,trigger,value,properties,location,source,status\r\n"
    "sign_in,로그인 화면 > 카카오 로그인 버튼,로그인 완료,로그인 처리 직후,,,lib/auth.tsx:login,new,proposed\r\n"
    "purchase,주문서 > 결제하기 버튼,결제 완료,\"결제 승인 직후, 장바구니 비우기 전\",결제 총액,order_id;item_count,app/checkout/page.tsx:pay,new,proposed\r\n"
)
PROPERTIES = (
    "scope,property_key,type,example,description,trigger,personal_data,status\r\n"
    "purchase,order_id,string,1765779600000,주문 번호,,no,proposed\r\n"
    "purchase,item_count,number,2,상품 수,,no,proposed\r\n"
    "user,$userId,string,U123,회원 번호,\"sign_in, 회원가입 완료\",no,proposed\r\n"
    "user,grade,string,VIP,회원 등급,로그인 시와 등급 변경 시,no,proposed\r\n"
    "identifier,workspaceId,string,641,워크스페이스 ID (커스텀 식별자),sign_in,no,proposed\r\n"
    "crm,push_marketing,string,SUBSCRIBED,푸시 마케팅 수신 동의,sign_in; 동의 설정 변경 시,no,proposed\r\n"
)
HEADERS = [h for h, *_ in tp.EVENT_SHEET_COLUMNS]


@pytest.fixture
def plan_dir(tmp_path: Path) -> Path:
    d = tmp_path / "hackle-tracking-plan"
    d.mkdir()
    (d / "events.csv").write_bytes(("\ufeff" + EVENTS).encode("utf-8"))
    (d / "properties.csv").write_bytes(PROPERTIES.encode("utf-8"))
    return d


def export(plan_dir: Path) -> Path:
    out = plan_dir / "tracking-plan.xlsx"
    assert tp.main(["export", str(plan_dir), "-o", str(out)]) == 0
    return out


def column(name: str) -> int:
    return HEADERS.index(name) + 1


def rows_of(sheet) -> list[dict[str, str]]:
    header = [c.value for c in sheet[1]]
    return [dict(zip(header, (c.value or "" for c in row))) for row in sheet.iter_rows(min_row=2)]


def test_export_nests_properties_under_their_event_like_the_hackle_template(plan_dir: Path) -> None:
    wb = openpyxl.load_workbook(export(plan_dir))

    assert wb.sheetnames == ["이벤트", "사용자"]
    events = wb["이벤트"]
    assert [c.value for c in events[1]] == HEADERS
    assert events.freeze_panes == "A2"
    rows = rows_of(events)
    layout = [(r["이벤트 키"], r["속성 유형"], r["속성 이름"]) for r in rows]
    assert layout == [
        ("sign_in", "", ""),
        ("", "User Identifier", "$userId"),
        ("", "User Identifier", "workspaceId"),
        ("", "CRM", "push_marketing"),
        ("purchase", "", ""),
        ("", "Event Property", "order_id"),
        ("", "Event Property", "item_count"),
    ]
    assert rows[0]["화면"] == "로그인 화면 > 카카오 로그인 버튼"
    assert rows[1]["속성 설명"] == "회원 번호" + tp.MIRROR_NOTE
    assert rows[4]["트리거"] == "결제 승인 직후, 장바구니 비우기 전"
    assert rows[5]["예시 값"] == "1765779600000"  # long IDs stay text, not 1.7657796E12
    status_col = openpyxl.utils.get_column_letter(column("상태"))
    status_dv = [dv for dv in events.data_validations.dataValidation if f"{status_col}2" in str(dv.sqref)]
    assert status_dv and status_dv[0].formula1 == '"proposed,approved,implemented,excluded"'


def test_export_lists_user_and_crm_properties_with_when_they_are_set(plan_dir: Path) -> None:
    users = rows_of(openpyxl.load_workbook(export(plan_dir))["사용자"])

    assert [(r["유형"], r["이름"], r["수집 시점"]) for r in users] == [
        ("User Identifier", "$userId", "sign_in, 회원가입 완료"),
        ("User Property", "grade", "로그인 시와 등급 변경 시"),
        ("User Identifier", "workspaceId", "sign_in"),
        ("CRM", "push_marketing", "sign_in; 동의 설정 변경 시"),
    ]


def test_round_trip_without_edits_changes_nothing(plan_dir: Path) -> None:
    before = {p.name: p.read_bytes() for p in plan_dir.glob("*.csv")}
    xlsx = export(plan_dir)

    report = tp.import_xlsx(xlsx, plan_dir)

    assert "[events] added 0, removed 0, changed 0" in report
    assert "[properties] added 0, removed 0, changed 0" in report
    assert {p.name: p.read_bytes() for p in plan_dir.glob("*.csv")} == before  # BOM and CRLF kept


def test_import_applies_spreadsheet_edits_and_reports_them(plan_dir: Path) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    events = wb["이벤트"]
    events.cell(2, column("이벤트 키"), "login")  # rename sign_in
    events.cell(6, column("value")).value = None  # remove the value of purchase
    events.cell(8, column("예시 값"), 3)  # item_count example, typed as a number as Excel stores it
    events.cell(3, column("속성 설명"), "바꿔도 무시된다")  # a mirror row: edited in 사용자, not here
    new_event = {"화면": "상품 상세", "이벤트 키": "view_product", "이벤트 설명": "상품 상세 조회", "트리거": "상세 페이지 열림", "상태": "approved"}
    new_prop = {"속성 유형": "Event Property", "속성 이름": "product_id", "타입": "string", "예시 값": "P1", "상태": "approved"}
    events.append([new_event.get(h, "") for h in HEADERS])
    events.append([new_prop.get(h, "") for h in HEADERS])
    wb["사용자"].delete_rows(3)  # drop the user property grade
    wb.save(xlsx)

    report = tp.import_xlsx(xlsx, plan_dir)

    assert "[events] added 2, removed 1, changed 1" in report
    assert "+ login" in report and "+ view_product" in report and "- sign_in" in report
    assert "~ purchase.value: '결제 총액' -> ''" in report
    assert "[properties] added 1, removed 1, changed 1" in report
    assert "+ view_product/product_id" in report and "- user/grade" in report
    assert "~ purchase/item_count.example: '2' -> '3'" in report
    _, rows, _ = tp.read_csv(plan_dir / "events.csv")
    assert [r["properties"] for r in rows] == ["", "order_id;item_count", "product_id"]
    _, props, style = tp.read_csv(plan_dir / "properties.csv")
    assert props[3]["description"] == "회원 번호"
    assert style == {"bom": False, "newline": "\r\n"}


def test_import_refuses_a_sheet_without_required_columns(plan_dir: Path, capsys: pytest.CaptureFixture) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    wb["이벤트"].delete_cols(column("트리거"))
    wb.save(xlsx)
    before = (plan_dir / "events.csv").read_bytes()

    code = tp.main(["import", str(xlsx), str(plan_dir)])

    assert code == 2
    assert "missing column(s): 트리거" in capsys.readouterr().err
    assert (plan_dir / "events.csv").read_bytes() == before


def test_import_refuses_duplicate_event_keys_and_writes_nothing(plan_dir: Path) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    wb["이벤트"].cell(6, column("이벤트 키"), "sign_in")
    wb.save(xlsx)
    before = {p.name: p.read_bytes() for p in plan_dir.glob("*.csv")}

    with pytest.raises(tp.PlanError, match="duplicate rows for: sign_in"):
        tp.import_xlsx(xlsx, plan_dir)
    assert {p.name: p.read_bytes() for p in plan_dir.glob("*.csv")} == before


def test_import_refuses_a_property_before_any_event(plan_dir: Path) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    events = wb["이벤트"]
    events.insert_rows(2)
    events.cell(2, column("속성 이름"), "orphan")
    wb.save(xlsx)

    with pytest.raises(tp.PlanError, match="'orphan' comes before any event"):
        tp.import_xlsx(xlsx, plan_dir)


def test_import_keeps_extra_columns_the_reviewer_added(plan_dir: Path) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    events = wb["이벤트"]
    owner = len(HEADERS) + 1
    events.cell(1, owner, "owner")
    events.cell(2, owner, "마케팅팀")
    wb.save(xlsx)

    tp.import_xlsx(xlsx, plan_dir)

    header, rows, _ = tp.read_csv(plan_dir / "events.csv")
    assert header[-1] == "owner" and rows[0]["owner"] == "마케팅팀"
    assert "owner" not in tp.read_csv(plan_dir / "properties.csv")[0]


def test_bom_is_added_once(plan_dir: Path) -> None:
    tp.add_bom(plan_dir)
    tp.add_bom(plan_dir)

    for name in ("events.csv", "properties.csv"):
        raw = (plan_dir / name).read_bytes()
        assert raw.startswith("\ufeff".encode("utf-8"))
        assert not raw[3:].startswith("\ufeff".encode("utf-8"))


@pytest.mark.parametrize("raw, expected", [("2", "2"), ("2.0", "2"), ("1.7657796E12", "1765779600000"), ("0.5", "0.5"), ("abc", "abc")])
def test_number_text_normalizes_excel_numbers(raw: str, expected: str) -> None:
    assert tp.number_text(raw) == expected
