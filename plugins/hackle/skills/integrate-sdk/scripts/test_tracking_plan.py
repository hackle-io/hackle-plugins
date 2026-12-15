"""Tests for tracking_plan.py. Run: python3 -m pytest scripts/test_tracking_plan.py

openpyxl is used only here, to read and edit the .xlsx the way a spreadsheet app would.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import tracking_plan as tp

openpyxl = pytest.importorskip("openpyxl")

EVENTS = (
    "event_key,description,trigger,value,properties,location,source,status\r\n"
    "sign_in,로그인 완료,로그인 처리 직후,,,lib/auth.tsx:login,new,proposed\r\n"
    "purchase,결제 완료,\"결제 승인 직후, 장바구니 비우기 전\",결제 총액,order_id;item_count,app/checkout/page.tsx:pay,new,proposed\r\n"
)
PROPERTIES = (
    "scope,property_key,type,example,description,personal_data,status\r\n"
    "purchase,order_id,string,1765779600000,주문 번호,no,proposed\r\n"
    "purchase,item_count,number,2,상품 수,no,proposed\r\n"
    "user,grade,string,VIP,회원 등급,no,proposed\r\n"
)


@pytest.fixture
def plan_dir(tmp_path: Path) -> Path:
    d = tmp_path / "hackle-tracking-plan"
    d.mkdir()
    (d / "events.csv").write_bytes(("﻿" + EVENTS).encode("utf-8"))
    (d / "properties.csv").write_bytes(PROPERTIES.encode("utf-8"))
    return d


def export(plan_dir: Path) -> Path:
    out = plan_dir / "tracking-plan.xlsx"
    assert tp.main(["export", str(plan_dir), "-o", str(out)]) == 0
    return out


def test_export_writes_a_workbook_spreadsheet_apps_can_read(plan_dir: Path) -> None:
    wb = openpyxl.load_workbook(export(plan_dir))

    assert wb.sheetnames == ["events", "properties"]
    events = wb["events"]
    assert [c.value for c in events[1]] == tp.SHEETS["events"]["columns"]
    assert events["C3"].value == "결제 승인 직후, 장바구니 비우기 전"
    assert events.freeze_panes == "A2"
    props = wb["properties"]
    assert props["D2"].value == "1765779600000"  # long IDs stay text, not 1.7657796E12
    status_dv = [dv for dv in props.data_validations.dataValidation if "G2" in str(dv.sqref)]
    assert status_dv and status_dv[0].formula1 == '"proposed,approved,implemented"'


def test_round_trip_without_edits_changes_nothing(plan_dir: Path) -> None:
    before = {p.name: p.read_bytes() for p in plan_dir.glob("*.csv")}
    xlsx = export(plan_dir)

    report = tp.import_xlsx(xlsx, plan_dir)

    assert "added 0, removed 0, changed 0" in report
    assert {p.name: p.read_bytes() for p in plan_dir.glob("*.csv")} == before  # BOM and CRLF kept


def test_import_applies_spreadsheet_edits_and_reports_them(plan_dir: Path) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    events = wb["events"]
    events["A2"] = "login"  # rename sign_in
    events["D3"] = None  # remove the value of purchase
    events.append(["view_product", "상품 상세 조회", "상세 페이지 열림", "", "product_id", "app/p.tsx:Page", "new", "approved"])
    props = wb["properties"]
    props.delete_rows(4)  # drop the user property grade
    props["D3"] = 3  # typed as a number, as Excel stores it
    props["D2"] = 1765779600000
    wb.save(xlsx)

    report = tp.import_xlsx(xlsx, plan_dir)

    assert "[events] added 2, removed 1, changed 1" in report
    assert "+ login" in report and "+ view_product" in report and "- sign_in" in report
    assert "~ purchase.value: '결제 총액' -> ''" in report
    assert "[properties] added 0, removed 1, changed 1" in report
    assert "~ purchase/item_count.example: '2' -> '3'" in report
    _, rows, style = tp.read_csv(plan_dir / "properties.csv")
    assert [r["example"] for r in rows] == ["1765779600000", "3"]
    assert style == {"bom": False, "newline": "\r\n"}


def test_import_refuses_a_sheet_without_required_columns(plan_dir: Path, capsys: pytest.CaptureFixture) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    wb["events"].delete_cols(3)  # trigger
    wb.save(xlsx)
    before = (plan_dir / "events.csv").read_bytes()

    code = tp.main(["import", str(xlsx), str(plan_dir)])

    assert code == 2
    assert "missing column(s): trigger" in capsys.readouterr().err
    assert (plan_dir / "events.csv").read_bytes() == before


def test_import_refuses_duplicate_event_keys(plan_dir: Path) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    wb["events"]["A3"] = "sign_in"
    wb.save(xlsx)

    with pytest.raises(tp.PlanError, match="duplicate rows for: sign_in"):
        tp.import_xlsx(xlsx, plan_dir)


def test_import_keeps_extra_columns_the_reviewer_added(plan_dir: Path) -> None:
    xlsx = export(plan_dir)
    wb = openpyxl.load_workbook(xlsx)
    events = wb["events"]
    events["I1"] = "owner"
    events["I2"] = "마케팅팀"
    wb.save(xlsx)

    tp.import_xlsx(xlsx, plan_dir)

    header, rows, _ = tp.read_csv(plan_dir / "events.csv")
    assert header[-1] == "owner" and rows[0]["owner"] == "마케팅팀"


def test_bom_is_added_once(plan_dir: Path) -> None:
    tp.add_bom(plan_dir)
    tp.add_bom(plan_dir)

    for name in ("events.csv", "properties.csv"):
        raw = (plan_dir / name).read_bytes()
        assert raw.startswith("﻿".encode("utf-8"))
        assert not raw[3:].startswith("﻿".encode("utf-8"))


@pytest.mark.parametrize("raw, expected", [("2", "2"), ("2.0", "2"), ("1.7657796E12", "1765779600000"), ("0.5", "0.5"), ("abc", "abc")])
def test_number_text_normalizes_excel_numbers(raw: str, expected: str) -> None:
    assert tp.number_text(raw) == expected
