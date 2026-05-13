"""Input data loading module for Excel sources."""

from __future__ import annotations

import logging
import warnings
from pathlib import Path
from typing import Tuple

import pandas as pd

from config import (
    FLIGHT_CANCEL_COL,
    FLIGHT_DATE_COL,
    FLIGHT_DATE_COL_ALT,
    FLIGHT_DEP_COL,
    FUEL_DATE_COL,
    FUEL_DEP_COL,
    FUEL_REMAIN_COL,
    FUEL_TOTAL_COL,
    QAR_DATE_COL,
    QAR_DEP_COL,
    QAR_NO_COL,
    BY_CN,
    BY_ALIAS,
    BY_IATA,
    get_iata,
)

logger = logging.getLogger(__name__)

# ── 字符串类型强制列 ───────────────────────────────────────────────────────
_FLIGHT_DTYPE_MAP: dict = {
    "航班号": str, "机号": str, "性质": str, "机型": str, "取消": str,
}

def _normalize(name: str) -> str:
    """中文名/别名/IATA三字码 → 统一返回IATA三字码"""
    return get_iata(name.strip())

def _get_unmapped_cn(values: list) -> list:
    """返回未在 airports.json 中文名或别名里找到的站点名"""
    seen, result = set(), []
    for v in values:
        v = str(v).strip()
        if v and v not in seen:
            seen.add(v)
            if v not in BY_CN and v not in BY_ALIAS:
                result.append(v)
    return result

def _get_unmapped_iata(values: list) -> list:
    """返回未在 airports.json IATA 码里找到的三字码"""
    seen, result = set(), []
    for v in values:
        v = str(v).strip()
        if v and v not in seen:
            seen.add(v)
            if v not in BY_IATA:
                result.append(v)
    return result


def load_flight_data(flight_file: Path) -> pd.DataFrame:
    """Load flight status data from an Excel file."""
    warnings.filterwarnings("ignore")
    logger.info("读取航班动态文件: %s", flight_file)

    df = pd.read_excel(flight_file, sheet_name=0, header=0, dtype=_FLIGHT_DTYPE_MAP)

    # ── 过滤已取消航班 ─────────────────────────────────────────────────────
    if FLIGHT_CANCEL_COL in df.columns:
        before = len(df)
        df = df[df[FLIGHT_CANCEL_COL].fillna("").str.strip() != "取消"].copy()
        logger.info("过滤取消航班 %d 行，剩余 %d 行", before - len(df), len(df))

    # ── 航班日期：优先实飞日期，否则计划日期 ─────────────────────────────
    date_col = FLIGHT_DATE_COL if FLIGHT_DATE_COL in df.columns else FLIGHT_DATE_COL_ALT
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df["_flight_date_str"] = df[date_col].dt.strftime("%Y-%m-%d")

    # ── 航班号后4位 ────────────────────────────────────────────────────────
    df["航班号"] = df["航班号"].fillna("").str.strip()
    df["_fn4"] = df["航班号"].str[-4:]

    # ── 始发站标准化为IATA三字码 ───────────────────────────────────────────
    dep_col = FLIGHT_DEP_COL if FLIGHT_DEP_COL in df.columns else "始发站"
    df["_dep_iata"] = df[dep_col].fillna("").str.strip().apply(_normalize)

    unmapped = _get_unmapped_cn(df[dep_col].dropna().astype(str).tolist())
    if unmapped:
        logger.warning("【航班动态】未映射站点，请补充 airports.json: %s", unmapped)

    # ── 三要素匹配Key ──────────────────────────────────────────────────────
    df["_match_key"] = (
        df["_flight_date_str"] + "_" + df["_fn4"] + "_" + df["_dep_iata"]
    )

    # ── 数值列转换 ─────────────────────────────────────────────────────────
    for col in ["总油量", "起飞油量", "耗油量", "计划航程时间", "实际航程时间"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    logger.info("航班动态加载完成，共 %d 行", len(df))
    return df.reset_index(drop=True)


def load_fuel_data(fuel_file: Path) -> pd.DataFrame:
    """Load actual fuel data from an Excel file."""
    warnings.filterwarnings("ignore")
    logger.info("读取实际油量文件: %s", fuel_file)

    df = pd.read_excel(fuel_file, sheet_name=0, header=0, dtype={"航班号": str})

    # ── 日期处理 ───────────────────────────────────────────────────────────
    df[FUEL_DATE_COL] = pd.to_datetime(df[FUEL_DATE_COL], errors="coerce")
    df["_fuel_date_str"] = df[FUEL_DATE_COL].dt.strftime("%Y-%m-%d")

    # ── 航班号统一为4位 ────────────────────────────────────────────────────
    df["航班号"] = df["航班号"].fillna("").str.strip().str.zfill(4)

    # ── 起飞站标准化为IATA三字码 ───────────────────────────────────────────
    dep_col = FUEL_DEP_COL if FUEL_DEP_COL in df.columns else "起飞站"
    df["_dep_iata"] = df[dep_col].fillna("").str.strip().apply(_normalize)

    unmapped = _get_unmapped_cn(df[dep_col].dropna().astype(str).tolist())
    if unmapped:
        logger.warning("【实际油量】未映射站点，请补充 airports.json: %s", unmapped)

    # ── 三要素匹配Key ──────────────────────────────────────────────────────
    df["_match_key"] = (
        df["_fuel_date_str"] + "_" + df["航班号"] + "_" + df["_dep_iata"]
    )

    # ── 数值列转换 ─────────────────────────────────────────────────────────
    for col in [FUEL_TOTAL_COL, FUEL_REMAIN_COL, "新增油", "原存油"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # ── 核心公式：实际耗油 = 总油量 - 剩余油 ──────────────────────────────
    df["实际耗油"] = df[FUEL_TOTAL_COL] - df[FUEL_REMAIN_COL]

    logger.info("实际油量加载完成，共 %d 行", len(df))
    return df.reset_index(drop=True)


def load_qar_data(qar_file: Path) -> pd.DataFrame:
    """Load QAR reference data from an Excel file."""
    logger.info("读取QAR数据文件: %s", qar_file)

    df = pd.read_excel(
        qar_file, sheet_name=0, header=0,
        dtype={QAR_NO_COL: str, "FOC机号": str, "QAR机号": str},
    )

    # ── 日期处理 ───────────────────────────────────────────────────────────
    df[QAR_DATE_COL] = pd.to_datetime(df[QAR_DATE_COL], errors="coerce")
    df["_qar_date_str"] = df[QAR_DATE_COL].dt.strftime("%Y-%m-%d")

    # ── FOC航班号末4位 ─────────────────────────────────────────────────────
    df[QAR_NO_COL] = df[QAR_NO_COL].fillna("").str.strip()
    df["_fn4"] = df[QAR_NO_COL].str[-4:]

    # ── 起飞站（QAR已是三字码，直接通过BY_IATA验证）─────────────────────
    dep_col = QAR_DEP_COL if QAR_DEP_COL in df.columns else "FOC起飞机场三码"
    df["_dep_iata"] = df[dep_col].fillna("").str.strip()

    unmapped = _get_unmapped_iata(df[dep_col].dropna().astype(str).tolist())
    if unmapped:
        logger.warning("【QAR数据】未映射IATA码，请补充 airports.json: %s", unmapped)

    # ── 三要素匹配Key ──────────────────────────────────────────────────────
    df["_match_key"] = (
        df["_qar_date_str"] + "_" + df["_fn4"] + "_" + df["_dep_iata"]
    )

    # ── 数值列转换 ─────────────────────────────────────────────────────────
    qar_num_cols = [
        "起飞总油量", "落地总油量",
        "轮挡油量KG", "轮挡油量LBS",
        "空中耗油(KG)", "空中耗油(LBS)",
        "预计耗油", "FOC耗油量(KG)",
        "起飞油量(左)", "起飞油量(中)", "起飞油量(右)",
        "落地油量(左)", "落地油量(中)", "落地油量(右)",
    ]
    for col in qar_num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    logger.info("QAR数据加载完成，共 %d 行", len(df))
    return df.reset_index(drop=True)


def load_all_inputs(
    flight_file: Path,
    fuel_file: Path,
    qar_file: Path,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load all required input datasets in one call."""
    df_flight = load_flight_data(flight_file)
    df_fuel   = load_fuel_data(fuel_file)
    df_qar    = load_qar_data(qar_file)
    return df_flight, df_fuel, df_qar