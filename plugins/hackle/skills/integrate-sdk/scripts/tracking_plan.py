#!/usr/bin/env python3
"""Convert a Hackle tracking plan between CSV (the repository's copy) and XLSX (for review).

Standard library only, Python 3.8+.

  tracking_plan.py export <plan_dir> [-o plan.xlsx]
      Read <plan_dir>/events.csv and properties.csv, write an .xlsx with an `events` and a
      `properties` sheet: header row frozen, column widths, dropdowns for the fixed-value columns.

  tracking_plan.py import <plan.xlsx> <plan_dir>
      Read the reviewed .xlsx, print what changed against the CSV files, and rewrite them.
      Exits 2 without writing when a sheet or a required column is missing.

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

SHEETS = {
    "events": {
        "file": "events.csv",
        "columns": ["event_key", "description", "trigger", "value", "properties", "location", "source", "status"],
        "key": ["event_key"],
        "widths": [24, 28, 48, 18, 40, 44, 22, 14],
    },
    "properties": {
        "file": "properties.csv",
        "columns": ["scope", "property_key", "type", "example", "description", "personal_data", "status"],
        "key": ["scope", "property_key"],
        "widths": [24, 24, 12, 24, 40, 14, 14],
    },
}
DROPDOWNS = {
    "status": ["proposed", "approved", "implemented"],
    "type": ["string", "number", "boolean", "array"],
    "personal_data": ["no", "yes"],
}
MAX_ROWS = 1000  # rows covered by the dropdowns
BOM = "﻿"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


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


# ---------- XLSX writing ----------

def col_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def cell_xml(ref: str, value: str, style: bool) -> str:
    # Every value is written as text so Excel keeps IDs and long numbers exactly.
    attr = ' s="1"' if style else ""
    return f'<c r="{ref}" t="inlineStr"{attr}><is><t xml:space="preserve">{escape(value)}</t></is></c>'


def sheet_xml(columns: list[str], rows: list[dict[str, str]], widths: list[int]) -> str:
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths))
    lines = [f'<row r="1">' + "".join(cell_xml(f"{col_letter(i)}1", c, True) for i, c in enumerate(columns)) + "</row>"]
    for n, row in enumerate(rows, start=2):
        cells = "".join(cell_xml(f"{col_letter(i)}{n}", row.get(c, ""), False) for i, c in enumerate(columns))
        lines.append(f'<row r="{n}">{cells}</row>')
    validations = []
    for i, c in enumerate(columns):
        if c in DROPDOWNS:
            letter = col_letter(i)
            options = ",".join(DROPDOWNS[c])
            validations.append(
                f'<dataValidation type="list" allowBlank="1" showErrorMessage="1" sqref="{letter}2:{letter}{MAX_ROWS}">'
                f'<formula1>"{options}"</formula1></dataValidation>'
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
        '<sheets><sheet name="events" sheetId="1" r:id="rId1"/><sheet name="properties" sheetId="2" r:id="rId2"/></sheets>'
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
        '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFE8EEF7"/></patternFill></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    ),
}


def export_xlsx(plan_dir: Path, out_path: Path) -> None:
    parts = dict(STATIC_PARTS)
    for n, (name, spec) in enumerate(SHEETS.items(), start=1):
        path = plan_dir / spec["file"]
        if not path.exists():
            raise PlanError(f"{path} not found")
        header, rows, _ = read_csv(path)
        columns = spec["columns"] + [h for h in header if h not in spec["columns"]]
        widths = spec["widths"] + [20] * (len(columns) - len(spec["widths"]))
        parts[f"xl/worksheets/sheet{n}.xml"] = sheet_xml(columns, rows, widths)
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
        paths[sheet.get("name").strip().lower()] = target if target.startswith("xl/") else f"xl/{target}"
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
    with zipfile.ZipFile(xlsx_path) as zf:
        strings = shared_strings(zf)
        paths = sheet_paths(zf)
        result = {}
        for name, spec in SHEETS.items():
            if name not in paths:
                raise PlanError(f"sheet '{name}' not found in {xlsx_path} (sheets: {', '.join(paths)})")
            header, rows = read_sheet(zf, paths[name], strings)
            missing = [c for c in spec["columns"] if c not in header]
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


def import_xlsx(xlsx_path: Path, plan_dir: Path) -> str:
    sheets = read_xlsx(xlsx_path)
    report = []
    for name, spec in SHEETS.items():
        header, rows = sheets[name]
        dupes = duplicate_keys(rows, spec["key"])
        if dupes:
            raise PlanError(f"sheet '{name}' has duplicate rows for: {', '.join('/'.join(k) for k in dupes)}")
        path = plan_dir / spec["file"]
        if path.exists():
            _, old_rows, style = read_csv(path)
        else:
            old_rows, style = [], {"bom": False, "newline": "\n"}
        columns = spec["columns"] + [h for h in header if h and h not in spec["columns"]]
        added, removed, changed = diff_rows(old_rows, rows, spec["key"], columns)
        report.append(format_report(name, added, removed, changed))
        write_csv(path, columns, rows, style)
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
    for spec in SHEETS.values():
        path = plan_dir / spec["file"]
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
