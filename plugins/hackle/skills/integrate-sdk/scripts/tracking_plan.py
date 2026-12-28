#!/usr/bin/env python3
"""Convert a Hackle tracking plan between CSV (the repository's copy) and XLSX (for review).

Standard library only, Python 3.9+.

  tracking_plan.py export <plan_dir> [-o plan.xlsx]
      Read <plan_dir>/events.csv and properties.csv, write an .xlsx in Hackle's taxonomy template
      layout: an `이벤트` sheet with each event followed by its properties (and the user and CRM
      properties that event updates), and a `사용자` sheet with the user identifiers, user properties
      and CRM properties and when each is set. Header row frozen, dropdowns for fixed values.

  tracking_plan.py import <plan.xlsx> <plan_dir>
      Read the reviewed .xlsx, print what changed against the CSV files, and rewrite them.
      Exits 2 without writing when a sheet or a required column is missing, or a key is repeated.

  tracking_plan.py bom <plan_dir>
      Add a UTF-8 BOM to the CSV files so Excel opens Korean text correctly (fallback when the
      .xlsx is not wanted).
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

EVENT_COLUMNS = ["event_key", "screen", "description", "trigger", "value", "properties", "location", "source", "status"]
PROPERTY_COLUMNS = ["scope", "property_key", "type", "example", "description", "trigger", "personal_data", "status"]
CSV_FILES = {"events": ("events.csv", EVENT_COLUMNS, ["event_key"]), "properties": ("properties.csv", PROPERTY_COLUMNS, ["scope", "property_key"])}

EVENT_PROPERTY = "Event Property"
USER_IDENTIFIER = "User Identifier"
USER_PROPERTY = "User Property"
CRM = "CRM"
USER_SCOPES = {"user", "identifier", "crm"}

# Review sheet columns: (header, which row fills it, CSV field). "kind" is derived, not a CSV field.
EVENT_SHEET = "이벤트"
EVENT_SHEET_COLUMNS = [
    ("화면", "event", "screen", 22),
    ("이벤트 키", "event", "event_key", 26),
    ("이벤트 설명", "event", "description", 28),
    ("트리거", "event", "trigger", 40),
    ("value", "event", "value", 14),
    ("속성 유형", "property", "kind", 16),
    ("속성 이름", "property", "property_key", 22),
    ("속성 설명", "property", "description", 34),
    ("타입", "property", "type", 10),
    ("예시 값", "property", "example", 20),
    ("개인정보", "property", "personal_data", 10),
    ("상태", "both", "status", 13),
    ("코드 위치", "event", "location", 40),
    ("출처", "event", "source", 18),
]
USER_SHEET = "사용자"
USER_SHEET_COLUMNS = [
    ("유형", "kind", 16),
    ("이름", "property_key", 22),
    ("설명", "description", 34),
    ("수집 시점", "trigger", 36),
    ("타입", "type", 10),
    ("예시 값", "example", 20),
    ("개인정보", "personal_data", 10),
    ("상태", "status", 13),
]
DROPDOWNS = {
    "상태": ["proposed", "approved", "implemented", "excluded"],
    "타입": ["string", "number", "boolean", "array"],
    "개인정보": ["no", "yes"],
    "속성 유형": [EVENT_PROPERTY, USER_IDENTIFIER, USER_PROPERTY, CRM],
    "유형": [USER_IDENTIFIER, USER_PROPERTY, CRM],
}
MIRROR_NOTE = " (사용자 탭에서 수정)"
MAX_ROWS = 1000  # rows covered by the dropdowns
BOM = "\ufeff"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
HEADER_STYLE, EVENT_STYLE, PLAIN_STYLE = 1, 2, 0


class PlanError(Exception):
    pass


# ---------- CSV ----------

def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]], dict]:
    """Return (header, rows as dicts, file style) for an existing CSV."""
    raw = path.read_bytes().decode("utf-8")
    style = {"bom": raw.startswith(BOM), "newline": "\r\n" if "\r\n" in raw else "\n"}
    reader = csv.reader(io.StringIO(raw.lstrip(BOM)))
    rows = [r for r in reader if any(c.strip() for c in r)]
    if not rows:
        return [], [], style
    header = [h.strip() for h in rows[0]]
    return header, [dict(zip(header, (c.strip() for c in r))) for r in rows[1:]], style


def write_csv(path: Path, columns: list[str], rows: list[dict[str, str]], style: dict) -> None:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator=style["newline"])
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row.get(c, "") for c in columns])
    text = (BOM if style["bom"] else "") + buf.getvalue()
    path.write_bytes(text.encode("utf-8"))


def split_list(value: str) -> list[str]:
    return [v.strip() for v in re.split(r"[;,]", value) if v.strip()]


def extras(header: list[str], known: list[str]) -> list[str]:
    return [h for h in header if h and h not in known]


# ---------- plan <-> review rows ----------

def user_kind(row: dict[str, str]) -> str:
    if row.get("scope") == "crm":
        return CRM
    if row.get("scope") == "identifier" or row.get("property_key", "").startswith("$"):
        return USER_IDENTIFIER
    return USER_PROPERTY


def event_property_rows(event: dict[str, str], by_scope: dict[str, list[dict[str, str]]]) -> list[dict[str, str]]:
    """The event's properties in the order its `properties` column lists them, then any others."""
    own = {r["property_key"]: r for r in by_scope.get(event["event_key"], [])}
    order = split_list(event.get("properties", ""))
    order += [k for k in own if k not in order]
    return [own.get(k, {"scope": event["event_key"], "property_key": k}) for k in order]


def mirrors_for(event_key: str, user_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """User and CRM properties whose `trigger` names this event: shown under it, edited in 사용자."""
    return [r for r in user_rows if event_key in re.findall(r"[\w$.{}-]+", r.get("trigger", ""))]


def review_event_rows(events, properties, extra_columns):
    by_scope: dict[str, list[dict[str, str]]] = {}
    for p in properties:
        by_scope.setdefault(p["scope"], []).append(p)
    user_rows = [p for p in properties if p["scope"] in USER_SCOPES]
    rows = []
    for event in events:
        rows.append(("event", {h: event.get(f, "") for h, w, f, _ in EVENT_SHEET_COLUMNS if w != "property"} | {c: event.get(c, "") for c in extra_columns}))
        for prop in event_property_rows(event, by_scope):
            cells = {h: prop.get(f, "") for h, w, f, _ in EVENT_SHEET_COLUMNS if w != "event" and f != "kind"}
            rows.append(("property", cells | {"속성 유형": EVENT_PROPERTY} | {c: prop.get(c, "") for c in extra_columns}))
        for user in mirrors_for(event["event_key"], user_rows):
            cells = {h: user.get(f, "") for h, w, f, _ in EVENT_SHEET_COLUMNS if w != "event" and f != "kind"}
            cells["속성 설명"] = user.get("description", "") + MIRROR_NOTE
            rows.append(("property", cells | {"속성 유형": user_kind(user)}))
    return rows


def review_user_rows(properties, extra_columns):
    rows = []
    for p in properties:
        if p["scope"] in USER_SCOPES:
            cells = {h: p.get(f, "") for h, f, _ in USER_SHEET_COLUMNS if f != "kind"} | {"유형": user_kind(p)}
            rows.append(("plain", cells | {c: p.get(c, "") for c in extra_columns}))
    return rows


def scope_of(kind: str, name: str) -> str:
    if kind == CRM:
        return "crm"
    if kind == USER_IDENTIFIER and not name.startswith("$"):
        return "identifier"  # a custom identifier such as workspaceId
    return "user"


def plan_from_review(event_grid, user_grid):
    """Rebuild (events, properties) CSV rows from the two review sheets."""
    events, event_props, user_props = [], [], []
    current = None
    for row in event_grid:
        if row.get("이벤트 키"):
            current = {f: row.get(h, "") for h, w, f, _ in EVENT_SHEET_COLUMNS if w != "property"}
            current["properties"] = ""
            current["_extra"] = row
            events.append(current)
            continue
        if row.get("속성 유형", EVENT_PROPERTY) not in ("", EVENT_PROPERTY) or not row.get("속성 이름"):
            continue  # a user/CRM mirror, edited in the 사용자 sheet
        if current is None:
            raise PlanError(f"sheet '{EVENT_SHEET}': property '{row.get('속성 이름')}' comes before any event")
        prop = {f: row.get(h, "") for h, w, f, _ in EVENT_SHEET_COLUMNS if w != "event" and f != "kind"}
        prop["scope"] = current["event_key"]
        prop["_extra"] = row
        event_props.append(prop)
        current["properties"] = ";".join(filter(None, [current["properties"], prop["property_key"]]))
    for row in user_grid:
        if not row.get("이름"):
            continue
        prop = {f: row.get(h, "") for h, f, _ in USER_SHEET_COLUMNS if f != "kind"}
        prop["scope"] = scope_of(row.get("유형", ""), prop["property_key"])
        prop["_extra"] = row
        user_props.append(prop)
    return events, event_props + user_props


# ---------- XLSX writing ----------

def col_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def cell_xml(ref: str, value: str, style: int) -> str:
    # Every value is written as text so Excel keeps IDs and long numbers exactly.
    attr = f' s="{style}"' if style else ""
    return f'<c r="{ref}" t="inlineStr"{attr}><is><t xml:space="preserve">{escape(value)}</t></is></c>'


def sheet_xml(headers: list[str], rows: list[tuple[str, dict[str, str]]], widths: list[int]) -> str:
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths))
    lines = ['<row r="1">' + "".join(cell_xml(f"{col_letter(i)}1", h, HEADER_STYLE) for i, h in enumerate(headers)) + "</row>"]
    for n, (kind, cells) in enumerate(rows, start=2):
        style = EVENT_STYLE if kind == "event" else PLAIN_STYLE
        lines.append(f'<row r="{n}">' + "".join(cell_xml(f"{col_letter(i)}{n}", cells.get(h, ""), style) for i, h in enumerate(headers)) + "</row>")
    validations = []
    for i, h in enumerate(headers):
        if h in DROPDOWNS:
            letter = col_letter(i)
            validations.append(
                f'<dataValidation type="list" allowBlank="1" showErrorMessage="1" sqref="{letter}2:{letter}{MAX_ROWS}">'
                f'<formula1>"{",".join(DROPDOWNS[h])}"</formula1></dataValidation>'
            )
    dv = f'<dataValidations count="{len(validations)}">{"".join(validations)}</dataValidations>' if validations else ""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>'
        f"<cols>{cols}</cols><sheetData>{''.join(lines)}</sheetData>{dv}</worksheet>"
    )


STATIC_PARTS = {
    "[Content_Types].xml": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    ),
    "_rels/.rels": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    ),
    "xl/workbook.xml": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{EVENT_SHEET}" sheetId="1" r:id="rId1"/><sheet name="{USER_SHEET}" sheetId="2" r:id="rId2"/></sheets>'
        "</workbook>"
    ),
    "xl/_rels/workbook.xml.rels": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    ),
    "xl/styles.xml": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFE8EEF7"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF3F3F3"/></patternFill></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '<xf numFmtId="0" fontId="1" fillId="3" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    ),
}


def load_plan(plan_dir: Path):
    loaded = {}
    for name, (file, _, _) in CSV_FILES.items():
        path = plan_dir / file
        if not path.exists():
            raise PlanError(f"{path} not found")
        loaded[name] = read_csv(path)
    return loaded


def export_xlsx(plan_dir: Path, out_path: Path) -> None:
    plan = load_plan(plan_dir)
    ev_header, events, _ = plan["events"]
    pr_header, properties, _ = plan["properties"]
    event_extra = extras(ev_header, EVENT_COLUMNS)
    prop_extra = [c for c in extras(pr_header, PROPERTY_COLUMNS) if c not in event_extra]
    event_headers = [h for h, *_ in EVENT_SHEET_COLUMNS] + event_extra + prop_extra
    event_widths = [w for *_, w in EVENT_SHEET_COLUMNS] + [20] * (len(event_extra) + len(prop_extra))
    user_headers = [h for h, *_ in USER_SHEET_COLUMNS] + extras(pr_header, PROPERTY_COLUMNS)
    user_widths = [w for *_, w in USER_SHEET_COLUMNS] + [20] * len(extras(pr_header, PROPERTY_COLUMNS))
    parts = dict(STATIC_PARTS)
    parts["xl/worksheets/sheet1.xml"] = sheet_xml(event_headers, review_event_rows(events, properties, event_extra + prop_extra), event_widths)
    parts["xl/worksheets/sheet2.xml"] = sheet_xml(user_headers, review_user_rows(properties, extras(pr_header, PROPERTY_COLUMNS)), user_widths)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in parts.items():
            zf.writestr(name, data)


# ---------- XLSX reading ----------

def text_of(element: ET.Element) -> str:
    return "".join(t.text or "" for t in element.iter(f"{{{NS['m']}}}t"))


def shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    return [text_of(si) for si in root.findall("m:si", NS)]


def sheet_paths(zf: zipfile.ZipFile) -> dict[str, str]:
    """Map sheet name -> part path, following the workbook relationships."""
    wb = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    targets = {r.get("Id"): r.get("Target") for r in rels}
    paths = {}
    for sheet in wb.find("m:sheets", NS):
        target = targets[sheet.get(f"{{{REL_NS}}}id")].lstrip("/")
        paths[sheet.get("name").strip()] = target if target.startswith("xl/") else f"xl/{target}"
    return paths


def number_text(raw: str) -> str:
    # Excel stores typed-in numbers as floats: "2.0" -> "2", "1.765779600000E12" -> "1765779600000".
    try:
        value = float(raw)
    except ValueError:
        return raw
    if value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return raw


def cell_value(cell: ET.Element, strings: list[str]) -> str:
    kind = cell.get("t")
    if kind == "inlineStr":
        return text_of(cell)
    v = cell.find("m:v", NS)
    if v is None or v.text is None:
        return ""
    if kind == "s":
        return strings[int(v.text)]
    if kind == "b":
        return "true" if v.text == "1" else "false"
    if kind in ("str", "e"):
        return v.text
    return number_text(v.text)


def column_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref).group(0)
    index = 0
    for ch in letters:
        index = index * 26 + (ord(ch) - 64)
    return index - 1


def read_sheet(zf: zipfile.ZipFile, path: str, strings: list[str]) -> tuple[list[str], list[dict[str, str]]]:
    root = ET.fromstring(zf.read(path))
    grid = []
    for row in root.iter(f"{{{NS['m']}}}row"):
        values = {}
        for cell in row.findall("m:c", NS):
            values[column_index(cell.get("r"))] = cell_value(cell, strings).strip()
        width = max(values) + 1 if values else 0
        grid.append([values.get(i, "") for i in range(width)])
    grid = [r for r in grid if any(r)]
    if not grid:
        return [], []
    header = [h.strip() for h in grid[0]]
    return header, [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in grid[1:]]


def read_xlsx(xlsx_path: Path) -> dict[str, tuple[list[str], list[dict[str, str]]]]:
    required = {EVENT_SHEET: [h for h, *_ in EVENT_SHEET_COLUMNS], USER_SHEET: [h for h, *_ in USER_SHEET_COLUMNS]}
    with zipfile.ZipFile(xlsx_path) as zf:
        strings = shared_strings(zf)
        paths = sheet_paths(zf)
        result = {}
        for name, columns in required.items():
            if name not in paths:
                raise PlanError(f"sheet '{name}' not found in {xlsx_path} (sheets: {', '.join(paths)})")
            header, rows = read_sheet(zf, paths[name], strings)
            missing = [c for c in columns if c not in header]
            if missing:
                raise PlanError(f"sheet '{name}' is missing column(s): {', '.join(missing)}")
            result[name] = (header, rows)
        return result


# ---------- diff and import ----------

def row_key(row: dict[str, str], key_columns: list[str]) -> tuple[str, ...]:
    return tuple(row.get(c, "") for c in key_columns)


def diff_rows(
    old_rows: list[dict[str, str]], new_rows: list[dict[str, str]], key_columns: list[str], columns: list[str]
) -> tuple[list, list, list]:
    old = {row_key(r, key_columns): r for r in old_rows}
    new = {row_key(r, key_columns): r for r in new_rows}
    added = [k for k in new if k not in old]
    removed = [k for k in old if k not in new]
    changed = []
    for k in new:
        if k in old:
            fields = [(c, old[k].get(c, ""), new[k].get(c, "")) for c in columns if old[k].get(c, "") != new[k].get(c, "")]
            if fields:
                changed.append((k, fields))
    return added, removed, changed


def duplicate_keys(rows: list[dict[str, str]], key_columns: list[str]) -> list[tuple[str, ...]]:
    seen, dupes = set(), []
    for r in rows:
        k = row_key(r, key_columns)
        if k in seen:
            dupes.append(k)
        seen.add(k)
    return dupes


def sheet_extras(header: list[str], sheet_columns: list[str]) -> list[str]:
    return [h for h in header if h and h not in sheet_columns]


def import_xlsx(xlsx_path: Path, plan_dir: Path) -> str:
    sheets = read_xlsx(xlsx_path)
    ev_header, ev_grid = sheets[EVENT_SHEET]
    us_header, us_grid = sheets[USER_SHEET]
    events, properties = plan_from_review(ev_grid, us_grid)
    reviewer_columns = sheet_extras(ev_header, [h for h, *_ in EVENT_SHEET_COLUMNS])
    reviewer_columns += [c for c in sheet_extras(us_header, [h for h, *_ in USER_SHEET_COLUMNS]) if c not in reviewer_columns]
    for row in events + properties:
        source = row.pop("_extra")
        row.update({c: source.get(c, "") for c in reviewer_columns if c in source})
    new = {"events": events, "properties": properties}
    report, writes = [], []
    for name, (file, columns, key) in CSV_FILES.items():
        dupes = duplicate_keys(new[name], key)
        if dupes:
            raise PlanError(f"{name} has duplicate rows for: {', '.join('/'.join(k) for k in dupes)}")
        path = plan_dir / file
        if path.exists():
            old_header, old_rows, style = read_csv(path)
        else:
            old_header, old_rows, style = [], [], {"bom": False, "newline": "\n"}
        keep = [c for c in extras(old_header, columns) if any(c in r for r in new[name])]
        added = [c for c in reviewer_columns if c not in keep and any(r.get(c) for r in new[name])]
        out_columns = columns + keep + added
        report.append(format_report(name, *diff_rows(old_rows, new[name], key, out_columns)))
        writes.append((path, out_columns, new[name], style))
    for args in writes:  # write only after every check passed
        write_csv(*args)
    return "\n".join(report)


def format_report(name: str, added: list, removed: list, changed: list) -> str:
    lines = [f"[{name}] added {len(added)}, removed {len(removed)}, changed {len(changed)}"]
    lines += [f"  + {'/'.join(k)}" for k in added]
    lines += [f"  - {'/'.join(k)}" for k in removed]
    for k, fields in changed:
        for column, before, after in fields:
            lines.append(f"  ~ {'/'.join(k)}.{column}: {before!r} -> {after!r}")
    return "\n".join(lines)


def add_bom(plan_dir: Path) -> None:
    for file, _, _ in CSV_FILES.values():
        path = plan_dir / file
        raw = path.read_bytes()
        if not raw.startswith(BOM.encode("utf-8")):
            path.write_bytes(BOM.encode("utf-8") + raw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p_export = sub.add_parser("export", help="CSV -> XLSX for review")
    p_export.add_argument("plan_dir", type=Path)
    p_export.add_argument("-o", "--output", type=Path)
    p_import = sub.add_parser("import", help="reviewed XLSX -> CSV, with a change summary")
    p_import.add_argument("xlsx", type=Path)
    p_import.add_argument("plan_dir", type=Path)
    p_bom = sub.add_parser("bom", help="add a UTF-8 BOM to the CSV files for Excel")
    p_bom.add_argument("plan_dir", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            out = args.output or args.plan_dir / "tracking-plan.xlsx"
            export_xlsx(args.plan_dir, out)
            print(f"wrote {out}")
        elif args.command == "import":
            print(import_xlsx(args.xlsx, args.plan_dir))
        else:
            add_bom(args.plan_dir)
            print(f"added BOM to the CSV files in {args.plan_dir}")
    except (PlanError, FileNotFoundError, zipfile.BadZipFile, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
