"""Data merging module for flight and fuel matching."""

from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

# 从实际油量表需要带入的列
_FUEL_COLS_TO_JOIN = [
    "_match_key",
    "实际耗油",
    "总油量",    # 油量表的总油量（原存油+新增油）
    "剩余油",
    "新增油",
    "原存油",
    "起飞站",    # 供校验用（中文原始名）
    "落地站",
    "_dep_iata", # ← 新增：油量表标准化后的起飞站IATA码，供日志校验
]


def merge_flight_and_fuel_data(
    flight_df: pd.DataFrame,
    fuel_df: pd.DataFrame,
) -> pd.DataFrame:
    """Merge flight status and actual fuel datasets.

    Args:
        flight_df (pd.DataFrame): Flight status records.
            必须含列：_match_key, 航班号, 耗油量, 计划航程时间, 实际航程时间
        fuel_df (pd.DataFrame): Actual fuel records.
            必须含列：_match_key, 实际耗油, 总油量, 剩余油

    Returns:
        pd.DataFrame: Merged dataset for subsequent calculations.
            - 以航班动态为主表（left join），保留所有航班行
            - 实际油量数据列带 _fuel_ 前缀，避免与航班动态同名列冲突
            - 新增列「_fuel_matched」: bool，是否成功匹配到实际油量
    """
    logger.info(
        "开始合并航班动态与实际油量，航班动态 %d 行，实际油量 %d 行",
        len(flight_df), len(fuel_df),
    )

    # 只取油量表需要的列（过滤掉实际不存在的列，避免KeyError）
    fuel_cols_available = [c for c in _FUEL_COLS_TO_JOIN if c in fuel_df.columns]
    fuel_slim = fuel_df[fuel_cols_available].copy()

    # 重命名油量表业务列（非key列）加 _fuel_ 前缀，避免与航班动态同名列冲突
    rename_map = {
        col: f"_fuel_{col}"
        for col in fuel_cols_available
        if col != "_match_key"
    }
    fuel_slim = fuel_slim.rename(columns=rename_map)

    # ── ★ 新增：检测油量表是否有重复Key（三要素Key下理论上不应出现）──────
    dup_fuel_keys = fuel_slim[fuel_slim.duplicated(subset="_match_key", keep=False)]
    if not dup_fuel_keys.empty:
        logger.warning(
            "实际油量表存在重复匹配Key（%d 条），将保留第一条。"
            "重复Key列表: %s",
            len(dup_fuel_keys),
            dup_fuel_keys["_match_key"].unique().tolist(),
        )
        fuel_slim = fuel_slim.drop_duplicates(subset="_match_key", keep="first")

    # ── left join：以航班动态为主 ─────────────────────────────────────────
    merged = flight_df.merge(
        fuel_slim,
        on="_match_key",
        how="left",
        suffixes=("", "_fuel_dup"),
    )

    # 删除意外重复列
    dup_cols = [c for c in merged.columns if c.endswith("_fuel_dup")]
    if dup_cols:
        logger.warning("发现意外重复列，已丢弃: %s", dup_cols)
        merged = merged.drop(columns=dup_cols)

    # 标记是否匹配到实际油量
    merged["_fuel_matched"] = merged["_fuel_实际耗油"].notna()

    matched_count   = merged["_fuel_matched"].sum()
    unmatched_count = len(merged) - matched_count
    logger.info(
        "合并完成：总 %d 行，成功匹配实际油量 %d 行，未匹配 %d 行",
        len(merged), matched_count, unmatched_count,
    )

    return merged.reset_index(drop=True)


def mark_unmatched_records(merged_df: pd.DataFrame) -> pd.DataFrame:
    """Mark records that fail to match during merge.

    Args:
        merged_df (pd.DataFrame): Merged dataframe before unmatched handling.
            必须含列：_fuel_matched

    Returns:
        pd.DataFrame: Dataframe with unmatched status annotations.
            - 新增列「_备注」: str，未匹配时写入原因，已有值时追加
            - 未匹配行的「_备注」= "无实际油量数据"
            - 匹配行的「_备注」= ""（空字符串，后续模块可继续追加）
    """
    df = merged_df.copy()

    if "_备注" not in df.columns:
        df["_备注"] = ""

    # 未匹配到实际油量 → 写备注
    no_fuel_mask = ~df["_fuel_matched"]
    df.loc[no_fuel_mask, "_备注"] = df.loc[no_fuel_mask, "_备注"].apply(
        lambda x: _append_note(x, "无实际油量数据")
    )

    # 匹配到了但实际耗油为 NaN（总油量或剩余油缺失导致计算失败）
    if "_fuel_实际耗油" in df.columns:
        matched_but_nan = df["_fuel_matched"] & df["_fuel_实际耗油"].isna()
        df.loc[matched_but_nan, "_备注"] = df.loc[matched_but_nan, "_备注"].apply(
            lambda x: _append_note(x, "油量数据不完整")
        )

    logger.info(
        "标记未匹配记录完成，共 %d 条标注「无实际油量数据」",
        no_fuel_mask.sum(),
    )
    return df


# ── 内部工具 ────────────────────────────────────────────────────────────────

def _append_note(existing: str, new_note: str) -> str:
    """将新备注追加到已有备注，用分号隔开，避免重复写入。"""
    existing = str(existing).strip() if pd.notna(existing) else ""
    if new_note in existing:
        return existing
    return f"{existing}；{new_note}".lstrip("；")