"""Configuration constants for the fuel report project."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

# ── 目录与文件路径 ─────────────────────────────────────────────────────────
INPUT_DIR: Path = Path("input")
OUTPUT_DIR: Path = Path("output")
AIRPORT_MAP_FILE: Path = Path("airports.json")
LOG_FILE: Path = Path("generate_3yue.log")

# ── 输入文件名 ─────────────────────────────────────────────────────────────
FILE_NAME_MAP: Dict[str, str] = {
    "flight": "航班动态列表查询.xls",
    "fuel":   "实际油量.xls",
    "qar":    "QAR数据.xlsx",
}

# ── 输出文件名（改月份只需修改这里）────────────────────────────────────────
OUTPUT_FILE_NAME: str = "报告.xlsx"

# ── 匹配阈值 ───────────────────────────────────────────────────────────────
DEFAULT_THRESHOLD: float = 0.15

# ── 各表关键字段名（字段名变化时只改这里，不改业务代码）────────────────────
# 航班动态
FLIGHT_NO_COL: str       = "航班号"
FLIGHT_DATE_COL: str     = "实飞日期"
FLIGHT_DATE_COL_ALT: str = "计划日期"
FLIGHT_DEP_COL: str      = "始发站"
FLIGHT_ARR_COL: str      = "到达站"
FLIGHT_CANCEL_COL: str   = "取消"
FLIGHT_PLANNED_FUEL: str = "耗油量"

# 实际油量
FUEL_NO_COL: str     = "航班号"
FUEL_DATE_COL: str   = "航班日期"
FUEL_DEP_COL: str    = "起飞站"
FUEL_ARR_COL: str    = "落地站"
FUEL_TOTAL_COL: str  = "总油量"
FUEL_REMAIN_COL: str = "剩余油"
FUEL_ADD_COL: str    = "新增油"
FUEL_PREV_COL: str   = "原存油"

# QAR
QAR_NO_COL: str       = "FOC航班号"
QAR_DATE_COL: str     = "航班实飞日期"
QAR_DEP_COL: str      = "FOC起飞机场三码"
QAR_REG_COL: str      = "FOC机号"
QAR_WHEEL_FUEL: str   = "轮挡油量KG"
QAR_AIR_FUEL: str     = "空中耗油(KG)"
QAR_PLANNED_FUEL: str = "预计耗油"
QAR_FOC_FUEL: str     = "FOC耗油量(KG)"
QAR_TAKEOFF_FUEL: str = "起飞总油量"
QAR_LAND_FUEL: str    = "落地总油量"

# ── 旧版兼容 ──────────────────────────────────────────────────────────────
COLUMN_MAPPING: Dict[str, str] = {
    "flight_no":    FLIGHT_NO_COL,
    "date":         FLIGHT_DATE_COL,
    "departure":    FLIGHT_DEP_COL,
    "arrival":      FLIGHT_ARR_COL,
    "actual_fuel":  "实际耗油",
    "planned_fuel": FLIGHT_PLANNED_FUEL,
}

# ── 机场映射表（从 airports.json 加载）────────────────────────────────────
def _load_airport_map() -> list:
    p = AIRPORT_MAP_FILE
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)

_AIRPORT_DATA: list = _load_airport_map()

# 主键索引
BY_CN:   Dict[str, dict] = {a["中文名"]: a for a in _AIRPORT_DATA}
BY_IATA: Dict[str, dict] = {a["IATA"]:   a for a in _AIRPORT_DATA}
BY_ICAO: Dict[str, dict] = {a["ICAO"]:   a for a in _AIRPORT_DATA}

# 别名索引（实际油量表用机场简称/全称，统一收录）
BY_ALIAS: Dict[str, dict] = {}
for _a in _AIRPORT_DATA:
    for _alias in _a.get("别名", []):
        BY_ALIAS[_alias.strip()] = _a


def get_iata(name: str) -> str:
    """中文名/别名 → IATA 三字码，找不到返回原值"""
    name = str(name).strip()
    if name in BY_CN:    return BY_CN[name]["IATA"]
    if name in BY_ALIAS: return BY_ALIAS[name]["IATA"]
    return name


def get_icao(name: str) -> str:
    """中文名/别名 → ICAO 四字码，找不到返回原值"""
    name = str(name).strip()
    if name in BY_CN:    return BY_CN[name]["ICAO"]
    if name in BY_ALIAS: return BY_ALIAS[name]["ICAO"]
    return name


def get_city(iata: str) -> str:
    """IATA 三字码 → 城市名，找不到返回原值"""
    return BY_IATA.get(str(iata).strip(), {}).get("城市", str(iata).strip())


def get_full_name(iata: str) -> str:
    """IATA 三字码 → 机场全名，找不到返回原值"""
    return BY_IATA.get(str(iata).strip(), {}).get("机场全名", str(iata).strip())


def get_airport_info(name: str) -> Optional[dict]:
    """中文名/别名 → 完整机场信息字典，找不到返回 None"""
    name = str(name).strip()
    if name in BY_CN:    return BY_CN[name]
    if name in BY_ALIAS: return BY_ALIAS[name]
    return None