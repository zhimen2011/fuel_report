"""Report builder module for constructing workbook sheet data."""

from __future__ import annotations

import logging
from typing import Dict

import pandas as pd

logger = logging.getLogger(__name__)

_MAIN_SHEET_COLS = [
    # 基础航班信息
    "实飞日期", "航班号", "性质", "机号", "始发站", "到达站", "起飞机位",
    "预计载重", "业载总重量",
    # 时刻
    "局飞", "计划撤轮档", "计划离地", "计划挡轮档", "计划接地",
    "预计撤轮档", "预计撤轮档参考", "撤轮档", "推出", "实飞", "实达",
    "发报备注", "航班日期", "局达", "预计挡轮档参考", "预计挡轮档",
    "到位", "挡轮档", "到达机位",
    # 人员
    "机长", "机组",
    # 载重油量
    "货物净重量", "总油量", "起飞油量", "耗油量",
    # 备降
    "备降场", "备降场2",
    # 时间
    "计划航程时间", "实际航程时间", "延误",
    "起飞延误(轮档)", "落地延误(轮档)", "起飞延误(离地)", "备降分段", "落地延误(接地)",
    # 其他
    "取消", "ACARS报", "EOBT", "TOBT", "COBT", "CTOT",
    "机型", "国际", "关舱门", "开舱门", "关货舱", "开货舱",
    "滑出时间", "滑入时间", "签派员", "起飞/着陆限重", "要客", "备降",
    "EFB_STATUS", "CD_SIGNSTATE", "CD_DOWNSTATE", "TELE_FLG",
    "DEPPASS", "SPECIAL_YN", "SPECIAL_YN1", "ARRPASS", "PASSTIME",
    "CREW_ARRI_B", "MCC_OK_TIME", "CATER_TIME", "START_PLAN_TIME",
    "SOLD_OUT_TIME", "CARGO_DOOR_CLOSE_TIME", "SECURITYALERT",
    "CATERING_NUM", "SPECIAL", "TRIP_TIME",
    # 计算列（需求1：由 formatter 写入公式，Python 侧留空）
    "日期", "计划时间", "实际时间", "时间差值",
    "实际耗油", "计划耗油", "差值", "是否正常",
    # QAR 列（需求5：全量填写）
    "QAR轮挡油量", "QAR空中耗油", "QAR起飞总油量", "QAR落地总油量",
    "QAR计划耗油", "QAR备注",
    # 备注
    "_备注",
]

# 需求4：列名改为"航段"，数值列由 formatter 写入联动公式
_SUMMARY_COLS = ["航段", "实际油耗", "计划油耗", "计划耗油-实际耗油", "计划航程油是否足够"]


def build_summary_sheet(report_df: pd.DataFrame) -> pd.DataFrame:
    """附表二只输出航段列，数值列由 formatter 写入 Excel 公式联动附表一。

    Args:
        report_df (pd.DataFrame): Fully prepared report dataframe.
            必须含列：始发站, 到达站

    Returns:
        pd.DataFrame: 航段列 + 4个空值列，数值由 formatter 注入 AVERAGEIFS 公式。
    """
    df = report_df.copy()

    # 需求4：只用 始发站-到达站，去重保持顺序
    df["_航段"] = df["始发站"].fillna("") + "-" + df["到达站"].fillna("")
    segments = (
        df["_航段"]
        .dropna()
        .unique()
        .tolist()
    )
    # 过滤掉两端都为空的无效航段
    segments = [s for s in segments if s.strip("-")]

    result = pd.DataFrame({
        "航段":              segments,
        "实际油耗":          "",   # 由 formatter 写入 AVERAGEIFS 公式
        "计划油耗":          "",   # 由 formatter 写入 AVERAGEIFS 公式
        "计划耗油-实际耗油": "",   # 由 formatter 写入引用公式
        "计划航程油是否足够": "",  # 由 formatter 写入 IF 公式
    })

    logger.info("附表二构建完成，共 %d 条航段", len(result))
    return result.reset_index(drop=True)


def build_normal_sheet(report_df: pd.DataFrame) -> pd.DataFrame:
    """Build dataframe content for 附表一 (all aircraft types).

    Args:
        report_df (pd.DataFrame): Fully prepared report dataframe.

    Returns:
        pd.DataFrame: 全机型航班明细，对应附表一格式。
            计算列（日期/时间/耗油/差值/是否正常）由 formatter 写入公式，
            此处保留 Python 计算值作为公式写入前的初始占位。
    """
    df = _select_output_cols(report_df)
    logger.info("附表一（B738 B777）构建完成，共 %d 行", len(df))
    return df


def build_report_sheets(report_df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Generate output sheets.

    需求2：删除附表三（B738）和附表三（B777）。

    Args:
        report_df (pd.DataFrame): Fully prepared report dataframe.
            来自 qar_lookup.attach_qar_records_for_outliers() 的最终输出

    Returns:
        Dict[str, pd.DataFrame]: 仅含附表一和附表二：
            {
                "附表一（B738 B777）": <全机型明细>,
                "附表二":             <航段汇总（数值列留空，由 formatter 注入公式）>,
            }
    """
    logger.info("开始构建报表 Sheet，输入 %d 行", len(report_df))

    # 需求2：只保留附表一和附表二，删除附表三
    sheets = {
        "附表一（B738 B777）": build_normal_sheet(report_df),
        "附表二":              build_summary_sheet(report_df),
    }

    for name, df in sheets.items():
        logger.info("  %-20s -> %d 行 %d 列", name, len(df), len(df.columns))

    return sheets


# ── 内部工具 ────────────────────────────────────────────────────────────────

def _select_output_cols(df: pd.DataFrame) -> pd.DataFrame:
    """从报表 DataFrame 中选取并排列输出列，缺失列自动补空。"""
    result = pd.DataFrame()
    for col in _MAIN_SHEET_COLS:
        if col in df.columns:
            result[col] = df[col].values
        else:
            result[col] = pd.NA
    # 重命名「_备注」为「备注」用于报表展示
    if "_备注" in result.columns:
        result = result.rename(columns={"_备注": "备注"})
    return result.reset_index(drop=True)