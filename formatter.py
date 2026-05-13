"""Workbook formatting module using openpyxl styles."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Optional

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.utils import get_column_letter

logger = logging.getLogger(__name__)

# ── 样式常量 ────────────────────────────────────────────────────────────────
HDR_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_ALIGN = Alignment(horizontal="center", vertical="center", wrap_text=True)

BODY_FONT = Font(name="Calibri", size=10)
BODY_ALIGN_L = Alignment(horizontal="left", vertical="center")
BODY_ALIGN_R = Alignment(horizontal="right", vertical="center")
BODY_ALIGN_C = Alignment(horizontal="center", vertical="center")

YELLOW_FILL = PatternFill("solid", fgColor="FFFF00")
ORANGE_FILL = PatternFill("solid", fgColor="FFA500")
RED_FONT = Font(name="Calibri", size=10, color="FF0000")
GREEN_FONT = Font(name="Calibri", size=10, color="008000")

THIN_SIDE = Side(style="thin", color="D4D4D4")
THIN_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE,
                      top=THIN_SIDE, bottom=THIN_SIDE)

_NUM_COLS = {
    "预计载重", "业载总重量", "货物净重量",
    "总油量", "起飞油量", "耗油量",
    "计划航程时间", "实际航程时间", "延误",
    "起飞延误(轮档)", "落地延误(轮档)", "起飞延误(离地)", "落地延误(接地)",
    "实际耗油", "计划耗油", "差值", "时间差值",
    "QAR轮挡油量", "QAR空中耗油", "QAR起飞总油量",
    "QAR落地总油量", "QAR计划耗油",
    "实际油耗", "计划油耗", "计划耗油-实际耗油",
}

_INT_FMT = "#,##0"
_DATE_FMT = "YYYY/MM/DD HH:MM"

# ── 附表一源列位置常量 ───────────────────────────────────────────────────────
_COL = {
    "实飞日期": "A",
    "航班号": "B",
    "机号": "D",
    "始发站": "E",
    "到达站": "F",
    "总油量": "AF",
    "起飞油量": "AG",
    "耗油量": "AH",
    "实际航程时间": "CC",
    "计划航程时间": "AM",
    "TRIP_TIME": "BQ",
}

_CALC_COL = {
    "日期": "CD",
    "计划时间": "CE",
    "实际时间": "CF",
    "时间差值": "CG",
    "实际耗油": "CH",
    "计划耗油": "CI",
    "差值": "CJ",
    "是否正常": "CK",
}

# 机型阈值配置 JSON，默认放在项目根目录
_AIRCRAFT_TYPES_JSON = Path("aircraft_types.json")

# 附表一默认可见列（其余全部折叠隐藏）
_VISIBLE_COLS = {
    "实飞日期", "航班号", "性质", "机号", "始发站", "到达站", "发报备注",
    "日期", "计划时间", "实际时间", "时间差值",
    "实际耗油", "计划耗油", "差值", "是否正常", "QAR轮挡油量",
}


def write_sheets_to_workbook(
    sheet_data: Dict[str, pd.DataFrame],
    output_file: Path,
) -> None:
    """Write prepared sheet data to an output workbook."""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(str(output_file), engine="openpyxl") as writer:
        for sheet_name, df in sheet_data.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            logger.info("写入 Sheet [%s]：%d 行 %d 列", sheet_name, len(df), len(df.columns))
    logger.info("工作簿已写入：%s", output_file)


def apply_workbook_style(output_file: Path) -> None:
    """Apply styling, freeze panes, autofilter, formulas, and column groups."""
    wb = load_workbook(str(output_file))

    sheet_name_main = "附表一（B738 B777）"
    sheet_name_s2 = "附表二"

    if sheet_name_main in wb.sheetnames:
        _inject_formulas_main_sheet(wb[sheet_name_main])

    if sheet_name_s2 in wb.sheetnames and sheet_name_main in wb.sheetnames:
        _inject_formulas_summary_sheet(
            wb[sheet_name_s2],
            main_sheet_name=sheet_name_main,
            main_max_row=wb[sheet_name_main].max_row,
        )

    for ws in wb.worksheets:
        _style_sheet(ws)

    wb.save(str(output_file))
    logger.info("样式应用完成：%s", output_file)


def format_workbook(
    sheet_data: Dict[str, pd.DataFrame],
    output_file: Path,
) -> None:
    """Generate and format final output workbook."""
    write_sheets_to_workbook(sheet_data, output_file)
    apply_workbook_style(output_file)
    logger.info("最终报表生成完毕：%s", output_file)


# ── 机型配置读取 ─────────────────────────────────────────────────────────────

def _load_aircraft_type_map() -> Dict[str, str]:
    """读取机号 -> 机型 的映射配置。"""
    if not _AIRCRAFT_TYPES_JSON.exists():
        logger.warning("未找到机型配置文件：%s", _AIRCRAFT_TYPES_JSON)
        return {}

    try:
        with _AIRCRAFT_TYPES_JSON.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and "aircraft_type_by_tail" in data and isinstance(data["aircraft_type_by_tail"], dict):
            return {str(k).strip(): str(v).strip().upper() for k, v in data["aircraft_type_by_tail"].items()}
        if isinstance(data, dict):
            return {str(k).strip(): str(v).strip().upper() for k, v in data.items()}
    except Exception as exc:
        logger.warning("读取机型配置文件失败：%s", exc)
    return {}


def _normalize_tail(value) -> str:
    """规范化机号字符串，用于匹配 JSON 配置。"""
    if pd.isna(value):
        return ""
    return str(value).strip().upper()


def _infer_aircraft_type(tail_number: str, mapping: Dict[str, str]) -> str:
    """根据机号推断机型。未识别返回空字符串。"""
    tail = _normalize_tail(tail_number)
    return mapping.get(tail, "")


# ── 需求1：附表一计算列写入公式 ─────────────────────────────────────────────

def _inject_formulas_main_sheet(ws) -> None:
    """将附表一的计算列全部替换为 Excel 公式。"""
    max_row = ws.max_row
    if max_row < 2:
        return

    headers = {ws.cell(row=1, column=c).value: c for c in range(1, ws.max_column + 1)}

    def col_letter(name: str) -> str:
        idx = headers.get(name)
        if idx:
            return get_column_letter(idx)
        return _CALC_COL.get(name, _COL.get(name, "A"))

    A = col_letter("实飞日期")
    B = col_letter("航班号")
    D = col_letter("机号")
    AF = col_letter("总油量")
    AG = col_letter("起飞油量")
    AH = col_letter("耗油量")
    CC = col_letter("实际航程时间")

    CD = col_letter("日期")
    CE = col_letter("计划时间")
    CF = col_letter("实际时间")
    CG = col_letter("时间差值")
    CH = col_letter("实际耗油")
    CI = col_letter("计划耗油")
    CJ = col_letter("差值")
    CK = col_letter("是否正常")

    plan_time_src = col_letter("TRIP_TIME") if "TRIP_TIME" in headers else col_letter("计划航程时间")

    aircraft_map = _load_aircraft_type_map()

    for r in range(2, max_row + 1):
        ws[f"{CD}{r}"] = f'=IF({A}{r}<>"",TEXT({A}{r},"YYYY/MM/DD")&{B}{r},"")'

        ws[f"{CE}{r}"] = (
            f'=IF({plan_time_src}{r}<>"",'
            f'INT({plan_time_src}{r}/60)&":"&TEXT(MOD({plan_time_src}{r},60),"00"),"")'
        )

        ws[f"{CF}{r}"] = (
            f'=IF({CC}{r}<>"",'
            f'INT({CC}{r}/60)&":"&TEXT(MOD({CC}{r},60),"00"),"")'
        )

        ws[f"{CG}{r}"] = (
            f'=IF(AND({CC}{r}<>"",{plan_time_src}{r}<>""),'
            f'{CC}{r}-{plan_time_src}{r},"")'
        )

        ws[f"{CI}{r}"] = (
            f'=IF(AND({AF}{r}<>"",{AG}{r}<>"",{AH}{r}<>""),'
            f'({AF}{r}-{AG}{r})*2+{AH}{r},"")'
        )

        ws[f"{CJ}{r}"] = (
            f'=IF(AND({CI}{r}<>"",{CH}{r}<>""),'
            f'{CI}{r}-{CH}{r},"")'
        )

        tail_value = _normalize_tail(ws[f"{D}{r}"].value)
        aircraft_type = _infer_aircraft_type(tail_value, aircraft_map)

        if aircraft_type == "B737":
            ws[f"{CK}{r}"] = f'=IF({CJ}{r}="","",IF({CJ}{r}<=-500,"异常","正常"))'
        elif aircraft_type == "B777":
            ws[f"{CK}{r}"] = f'=IF({CJ}{r}="","",IF({CJ}{r}<=-1000,"异常","正常"))'
        else:
            ws[f"{CK}{r}"] = '=IF(CJ{0}="","未识别","未识别")'.format(r)

    logger.info("附表一公式注入完成，共 %d 行", max_row - 1)


# ── 需求3：附表二写入联动公式 ────────────────────────────────────────────────

def _inject_formulas_summary_sheet(
    ws_s2,
    main_sheet_name: str,
    main_max_row: int,
) -> None:
    """附表二数值列写入 AVERAGEIFS 公式，联动附表一。"""
    max_row = ws_s2.max_row
    if max_row < 2:
        return

    headers = {ws_s2.cell(row=1, column=c).value: c for c in range(1, ws_s2.max_column + 1)}

    seg_col = get_column_letter(headers.get("航段", 1))
    act_col = get_column_letter(headers.get("实际油耗", 2))
    plan_col = get_column_letter(headers.get("计划油耗", 3))
    diff_col = get_column_letter(headers.get("计划耗油-实际耗油", 4))
    ok_col = get_column_letter(headers.get("计划航程油是否足够", 5))

    main = f"'{main_sheet_name}'"
    E_range = f"{main}!$E$2:$E${main_max_row}"
    F_range = f"{main}!$F$2:$F${main_max_row}"
    CH_range = f"{main}!$CH$2:$CH${main_max_row}"
    CI_range = f"{main}!$CI$2:$CI${main_max_row}"

    for r in range(2, max_row + 1):
        seg = f"{seg_col}{r}"
        dep = f'LEFT({seg},FIND("-",{seg})-1)'
        arr = f'MID({seg},FIND("-",{seg})+1,100)'

        ws_s2[f"{act_col}{r}"] = (
            f'=IFERROR(ROUND(AVERAGEIFS({CH_range},{E_range},{dep},{F_range},{arr}),0),"")'
        )
        ws_s2[f"{plan_col}{r}"] = (
            f'=IFERROR(ROUND(AVERAGEIFS({CI_range},{E_range},{dep},{F_range},{arr}),0),"")'
        )
        ws_s2[f"{diff_col}{r}"] = (
            f'=IF(AND({plan_col}{r}<>"",{act_col}{r}<>""),{plan_col}{r}-{act_col}{r},"")'
        )
        ws_s2[f"{ok_col}{r}"] = (
            f'=IF({diff_col}{r}="","",IF({diff_col}{r}>0,"√","✗"))'
        )

    logger.info("附表二联动公式注入完成，共 %d 条航段", max_row - 1)


# ── 内部：单个 Sheet 样式处理 ────────────────────────────────────────────────

def _style_sheet(ws) -> None:
    """对单个 worksheet 应用完整样式。"""
    max_col = ws.max_column
    max_row = ws.max_row

    if max_row < 1:
        return

    headers = {ws.cell(row=1, column=c).value: c for c in range(1, max_col + 1)}

    for c in range(1, max_col + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = HDR_FONT
        cell.fill = HDR_FILL
        cell.alignment = HDR_ALIGN
        cell.border = THIN_BORDER
    ws.row_dimensions[1].height = 28

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(max_col)}1"

    for r in range(2, max_row + 1):
        for c in range(1, max_col + 1):
            cell = ws.cell(row=r, column=c)
            col_name = ws.cell(row=1, column=c).value
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if col_name in _NUM_COLS:
                cell.alignment = BODY_ALIGN_R
                cell.number_format = _INT_FMT
            else:
                cell.alignment = BODY_ALIGN_C

    for c in range(1, max_col + 1):
        col_letter = get_column_letter(c)
        max_len = 0
        for r in range(1, min(max_row + 1, 22)):
            val = ws.cell(row=r, column=c).value
            if val is not None:
                char_len = sum(2 if ord(ch) > 127 else 1 for ch in str(val))
                max_len = max(max_len, char_len)
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, 8), 40)

    # 异常行整行标黄（附表一）
    if "是否正常" in headers:
        normal_col_letter = get_column_letter(headers["是否正常"])
        last_col_letter = get_column_letter(max_col)
        ws.conditional_formatting.add(
            f"A2:{last_col_letter}{max_row}",
            FormulaRule(
                formula=[f'${normal_col_letter}2="异常"'],
                fill=YELLOW_FILL,
            )
        )

    # 差值列红/绿字
    if "差值" in headers:
        diff_col_letter = get_column_letter(headers["差值"])
        diff_range = f"{diff_col_letter}2:{diff_col_letter}{max_row}"
        ws.conditional_formatting.add(
            diff_range,
            CellIsRule(operator="lessThan", formula=["0"], font=RED_FONT)
        )
        ws.conditional_formatting.add(
            diff_range,
            CellIsRule(operator="greaterThan", formula=["0"], font=GREEN_FONT)
        )

    # QAR 补充列橙色背景
    qar_cols = ["QAR轮挡油量", "QAR空中耗油", "QAR起飞总油量",
                "QAR落地总油量", "QAR计划耗油", "QAR备注"]
    for qar_col in qar_cols:
        if qar_col not in headers:
            continue
        col_letter = get_column_letter(headers[qar_col])
        ws.conditional_formatting.add(
            f"{col_letter}2:{col_letter}{max_row}",
            FormulaRule(
                formula=[f'{col_letter}2<>""'],
                fill=ORANGE_FILL,
            )
        )

    # 附表二居中
    if "计划航程油是否足够" in headers:
        c_idx = headers["计划航程油是否足够"]
        for r in range(2, max_row + 1):
            ws.cell(row=r, column=c_idx).alignment = BODY_ALIGN_C

    # 附表一折叠隐藏非关键列
    if "是否正常" in headers and "QAR轮挡油量" in headers:
        _group_hidden_cols(ws, headers)


# ── 列折叠分组 ───────────────────────────────────────────────────────────────

def _group_hidden_cols(ws, headers: dict) -> None:
    """将附表一中非关键列折叠隐藏。"""
    max_col = ws.max_column

    hidden_cols = [
        c for c in range(1, max_col + 1)
        if ws.cell(row=1, column=c).value not in _VISIBLE_COLS
    ]

    if not hidden_cols:
        logger.info("附表一无需折叠列")
        return

    for c in hidden_cols:
        letter = get_column_letter(c)
        ws.column_dimensions[letter].hidden = True

    groups = []
    start = hidden_cols[0]
    prev = hidden_cols[0]
    for c in hidden_cols[1:]:
        if c == prev + 1:
            prev = c
        else:
            groups.append((start, prev))
            start = c
            prev = c
    groups.append((start, prev))

    for g_start, g_end in groups:
        ws.column_dimensions.group(
            get_column_letter(g_start),
            get_column_letter(g_end),
            outline_level=1,
            hidden=True,
        )

    logger.info(
        "附表一列折叠完成：隐藏 %d 列，分 %d 个分组",
        len(hidden_cols), len(groups),
    )