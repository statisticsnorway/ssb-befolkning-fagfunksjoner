from typing import TypeAlias
from typing import Literal
from typing import assert_never

import pandas as pd

from ssb_befolkning_fagfunksjoner.variables.labourmarked_helpers import _classify_prioritert
from ssb_befolkning_fagfunksjoner.variables.labourmarked_helpers import _classify_sfp

StatusScheme: TypeAlias = Literal["sfp", "prioritert"]


def status(
    df: pd.DataFrame,
    *,
    status2_col: str = "status2",
    status4_col: str = "status4",
    status8_col: str = "pers_status8",
) -> pd.DataFrame:
    """Extracts status2 (2 first digits) and status4 (4 first digits) from an 8-digit status column.

    Args:
        df: Input DataFrame.
        status8_col: Name of the 8-digit status column.
        status2_col: Name of the output 2-digit status column.
        status4_col: Name of the output 4-digit status column.

    Returns:
        The DataFrame with the status2 and status4 columns added.
    """
    df = df.copy()
    if status8_col not in df.columns:
        raise ValueError(f"DataFrame is missing required column: {status8_col}")

    # Normalize to string and extract first 2 and 4 characters
    df[status2_col] = df[status8_col].astype(str).str.zfill(8).str[:2]
    df[status4_col] = df[status8_col].astype(str).str.zfill(8).str[:4]

    return df


def sfp_status(
    df: pd.DataFrame,
    scheme: StatusScheme = "sfp",
    level: int | list[int] | None = None,
    merge_intro_and_measures: bool = False,
    *,
    status2_col: str = "status2",
    status4_col: str = "status4",
    status8_col: str = "pers_status8",
) -> pd.DataFrame:
    """Classifies individuals into labour market groups.

    Args:
        df: Input DataFrame.
        scheme: The classification scheme to use. Must be either "sfp" (default)
            or "prioritert" (Prioritert arbeidsstyrkestatus). 
        level: Levels to add, from 1 to 4. Only valid with `scheme`="prioritert".
            Can be a single integer, a list of integers, or None for which all levels are added.
        merge_intro_and_measures: If True, count "Introduksjonsprogram" as
            "Deltakere på arbeidsmarkedstiltak" at level 3. Only valid with `scheme`="prioritert".
        status2_col: Name of the 2-digit status column.
        status4_col: Name of the 4-digit status column.
        status8_col: Name of the 8-digit status column. Used to derive the
            2- and 4-digit columns if they are missing.

    Returns:
        The DataFrame with the new classification columns added.

    Raises:
        ValueError: If `level` or `merge_intro_and_measures` is used with scheme "sfp".
    """
    df = df.copy()
    if scheme == "sfp" and (level is not None or merge_intro_and_measures):
        raise ValueError(
            "`level` and `merge_intro_and_measures only apply to scheme='prioritert'"
        )

    # Derive status2 and status4
    df = status(
        df, status2_col=status2_col, status4_col=status4_col, status8_col=status8_col
    )

    match scheme:
        case "sfp":
            return _classify_sfp(
                df, status2_col=status2_col, status4_col=status4_col
            )

        case "prioritert":
            return _classify_prioritert(
                df,
                level=level,
                status4_col=status4_col,
                merge_intro_and_measures=merge_intro_and_measures,
            )

        case _:
            assert_never(scheme)
