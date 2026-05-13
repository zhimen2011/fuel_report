"""Calculation module for fuel metrics and status fields."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def calculate_actual_consumption(report_df: pd.DataFrame) -> pd.DataFrame:
    """Calculate actual fuel consumption related fields.

    Args:
        report_df (pd.DataFrame): Input dataframe for fuel calculations.
            必须含列：
            - _fuel_实际耗油   : 来自实际油量表（可能为 NaN）
            - 总油量           : 航班动态原始总油量字段
            - 起飞油量         : 航班动态原始起飞油量字段
            - 耗油量           : 航班动态原始耗油字段
            - TRIP_TIME        : 计划飞行分钟数（优先），回退到计划航程时间
            - 实际航程时间      : 实际飞行分钟数
            - 航班号 / 实飞日期 : 用于生成日期索引 key

    Returns:
        pd.DataFrame: Dataframe with actual consumption columns added.
            新增列：
            - 实际耗油   : 优先用油量表，缺失时留 NaN（等待 QAR 补充）
            - 计划耗油   : (总油量 - 起飞油量) * 2 + 耗油量
            - 日期       : "YYYY/MM/DD" + 航班号，用于报表索引
            - 计划时间   : TRIP_TIME（或计划航程时间）转 "H:MM" 字符串
            - 实际时间   : 实际航程时间转 "H:MM" 字符串
    """
    df = report_df.copy()

    df["实际耗油"] = pd.to_numeric(df.get("_fuel_实际耗油"), errors="coerce")

    total_fuel = pd.to_numeric(df.get("总油量"), errors="coerce")
    takeoff_fuel = pd.to_numeric(df.get("起飞油量"), errors="coerce")
    base_fuel = pd.to_numeric(df.get("耗油量"), errors="coerce")
    df["计划耗油"] = (total_fuel - takeoff_fuel) * 2 + base_fuel

    date_col = "实飞日期" if "实飞日期" in df.columns else "计划日期"
    date_fmt = pd.to_datetime(df[date_col], errors="coerce").dt.strftime("%Y/%m/%d")
    df["日期"] = date_fmt.fillna("") + df["航班号"].fillna("")

    if "TRIP_TIME" in df.columns:
        trip_src = df["TRIP_TIME"]
    else:
        trip_src = df.get("计划航程时间")
    df["计划时间"] = trip_src.apply(_minutes_to_hhmm)
    df["实际时间"] = df["实际航程时间"].apply(_minutes_to_hhmm)

    logger.info(
        "calculate_actual_consumption 完成，实际耗油有值 %d 行",
        df["实际耗油"].notna().sum(),
    )
    return df


def calculate_difference_fields(report_df: pd.DataFrame) -> pd.DataFrame:
    """Calculate difference and ratio fields for the report.

    Args:
        report_df (pd.DataFrame): Dataframe after base calculations.
            必须含列：实际耗油, 计划耗油, 计划航程时间, 实际航程时间

    Returns:
        pd.DataFrame: Dataframe with difference metrics.
            新增列：
            - 差值       : 计划耗油 - 实际耗油（正值=省油，负值=超耗）
            - _差值比例  : abs(差值) / 计划耗油，供辅助查看（不再参与异常判断）
            - 时间差值   : 实际航程时间 - 计划航程时间（分钟整数，正=超时）
    """
    df = report_df.copy()

    actual = pd.to_numeric(df["实际耗油"], errors="coerce")
    planned = pd.to_numeric(df["计划耗油"], errors="coerce")

    df["差值"] = planned - actual

    df["_差值比例"] = np.where(
        planned.notna() & (planned != 0),
        (planned - actual).abs() / planned.abs(),
        np.nan,
    )

    actual_time = pd.to_numeric(df.get("实际航程时间"), errors="coerce")
    planned_time = pd.to_numeric(df.get("计划航程时间"), errors="coerce")
    diff_time = actual_time - planned_time
    df["时间差值"] = diff_time.where(
        actual_time.notna() & planned_time.notna(), other=np.nan
    )

    logger.info(
        "calculate_difference_fields 完成，差值有值 %d 行",
        df["差值"].notna().sum(),
    )
    return df


def calculate_normal_flag(report_df: pd.DataFrame) -> pd.DataFrame:
    """Evaluate whether each record is normal by aircraft-type rules.

    Args:
        report_df (pd.DataFrame): Dataframe containing difference metrics.
            必须含列：差值, 实际耗油, 机型

    Returns:
        pd.DataFrame: Dataframe with status classification columns.
            新增/更新列：
            - 是否正常     : "正常" | "异常" | ""（无数据时为空）
            - _需要QAR核验 : bool，True 表示需要去 QAR 查补数据
    """
    df = report_df.copy()

    if "机型" not in df.columns:
        df["机型"] = ""

    actual = pd.to_numeric(df["实际耗油"], errors="coerce")
    diff = pd.to_numeric(df["差值"], errors="coerce")
    aircraft_type = df["机型"].astype(str).str.upper().str.strip()

    has_actual = actual.notna() & diff.notna()

    abnormal_mask = (
        has_actual
        & (
            ((aircraft_type == "B777") & (diff <= -1000))
            | ((aircraft_type == "B737") & (diff <= -500))
        )
    )

    normal_mask = has_actual & ~abnormal_mask
    no_data_mask = ~has_actual

    df["是否正常"] = ""
    df.loc[normal_mask, "是否正常"] = "正常"
    df.loc[abnormal_mask, "是否正常"] = "异常"
    df.loc[no_data_mask, "是否正常"] = ""

    df["_需要QAR核验"] = no_data_mask | abnormal_mask

    logger.info(
        "calculate_normal_flag 完成：正常 %d，异常 %d，无数据 %d",
        int(normal_mask.sum()),
        int(abnormal_mask.sum()),
        int(no_data_mask.sum()),
    )
    return df


def calculate_report_fields(report_df: pd.DataFrame) -> pd.DataFrame:
    """Run all report field calculations in sequence.

    Args:
        report_df (pd.DataFrame): Merged base dataframe.
            来自 data_merger.merge_flight_and_fuel_data() 的输出

    Returns:
        pd.DataFrame: Dataframe with all derived report fields.
            依次执行：
            1. calculate_actual_consumption  -> 实际耗油 / 计划耗油 / 日期 / 时间列
            2. calculate_difference_fields   -> 差值 / 差值比例 / 时间差值
            3. calculate_normal_flag          -> 是否正常 / _需要QAR核验
    """
    logger.info("开始全量字段计算，输入 %d 行", len(report_df))

    df = calculate_actual_consumption(report_df)
    df = calculate_difference_fields(df)
    df = calculate_normal_flag(df)

    logger.info("全量字段计算完成")
    return df


def _minutes_to_hhmm(minutes) -> str:
    """将分钟数（int/float）转换为 'H:MM' 格式字符串。

    例：135 → '2:15'，163 → '2:43'，NaN → ''，负数 → '-2:15'
    """
    try:
        m = int(float(minutes))
        if m < 0:
            return f"-{(-m) // 60}:{(-m) % 60:02d}"
        return f"{m // 60}:{m % 60:02d}"
    except (TypeError, ValueError):
        return ""