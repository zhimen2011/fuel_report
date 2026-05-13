"""Station name resolver: unifies airport names across all three data sources.

Three sources use different naming conventions:
  - 航班动态: Chinese short name  （深圳 / 莱比锡 / 东京成田）
  - 实际油量: Chinese full name    （深圳宝安 / 哈雷机场 / 东京成田国际机场）
  - QAR数据:  IATA three-letter code（SZX / LEJ / NRT）

This module normalizes all formats (IATA, ICAO, Chinese short/full, aliases)
to IATA code for use as match key component.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

DEFAULT_MAP_FILE = Path("station_map.csv")

_iata_from_any: dict[str, str] = {}
_icao_to_iata:  dict[str, str] = {}   # 单独维护四字码→三字码，方便未来查询
_loaded = False


def load_station_map(map_file: Path = DEFAULT_MAP_FILE) -> None:
    """Load station mapping CSV into memory cache.

    Args:
        map_file (Path): Path to station_map.csv
    """
    global _iata_from_any, _icao_to_iata, _loaded

    if not map_file.exists():
        logger.warning("站点映射文件不存在：%s，将跳过站点标准化", map_file)
        return

    df = pd.read_csv(map_file, dtype=str).fillna("")
    mapping: dict[str, str] = {}
    icao_map: dict[str, str] = {}

    for _, row in df.iterrows():
        iata = row["iata_code"].strip().upper()
        if not iata:
            continue

        # IATA 三字码 → 自身
        mapping[iata] = iata

        # ICAO 四字码 → IATA
        icao = row.get("icao_code", "").strip().upper()
        if icao:
            mapping[icao] = iata
            icao_map[icao] = iata

        # 中文短名 + 全名
        for name in [row["chinese_short"], row["chinese_full"]]:
            name = name.strip()
            if name:
                mapping[name] = iata

        # aliases（竖线分隔，可多个）
        for alias in row["aliases"].split("|"):
            alias = alias.strip()
            if alias:
                mapping[alias] = iata

    _iata_from_any = mapping
    _icao_to_iata  = icao_map
    _loaded = True
    logger.info(
        "站点映射表加载完成：%d 个名称映射（含 %d 个ICAO四字码）",
        len(mapping), len(icao_map)
    )


def normalize_station(name: str) -> str:
    """Normalize any station name/code to its IATA code.

    Accepts IATA (3-letter), ICAO (4-letter), Chinese short name,
    Chinese full name, or any registered alias.

    Args:
        name (str): Station identifier in any supported format.

    Returns:
        str: IATA code if found, otherwise original name (stripped).
             未找到时返回原始名称，保证匹配不因映射缺失而完全失败。
    """
    if not _loaded:
        load_station_map()
    name = str(name).strip()
    return _iata_from_any.get(name, name)


def iata_to_icao(iata: str) -> str:
    """Look up ICAO code from IATA code.

    Args:
        iata (str): IATA three-letter code.

    Returns:
        str: ICAO four-letter code if found, otherwise empty string.
    """
    if not _loaded:
        load_station_map()
    iata = str(iata).strip().upper()
    reverse = {v: k for k, v in _icao_to_iata.items()}
    return reverse.get(iata, "")


def icao_to_iata(icao: str) -> str:
    """Look up IATA code from ICAO code.

    Args:
        icao (str): ICAO four-letter code.

    Returns:
        str: IATA three-letter code if found, otherwise empty string.
    """
    if not _loaded:
        load_station_map()
    return _icao_to_iata.get(str(icao).strip().upper(), "")


def get_unmapped_stations(names: list[str]) -> list[str]:
    """Return station names with no mapping entry (diagnostic use).

    Args:
        names (list[str]): Station names to check.

    Returns:
        list[str]: Names not found in the mapping table.
                   用于运行时诊断，帮助发现映射表遗漏项。
    """
    if not _loaded:
        load_station_map()
    return sorted({n.strip() for n in names if n.strip() not in _iata_from_any})