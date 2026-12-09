from typing import TypeAlias
from typing import Literal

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
        return df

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
    """Classifies individuals into labor market groups based on SFP status or Prioritert Arbeidsstyrkestatus.

    Args:
        df: Input DataFrame.
        scheme: The classification scheme to use. Must be either 'sfp' (default) or 'prioritert'.
        level: If scheme is 'prioritert', specifies which levels (1, 2, 3, or 4) to add.
               Can be a single integer, a list of integers, or None (adds all levels by default).
        status4_col: Name of the column containing status4 (4-digit code).
        status2_col: Name of the column containing status2 (2-digit code).
        status8_col: Name of the 8-digit status column, if present. If present and status2/status4
                     are missing, they will be automatically generated.
        merge_intro_and_measures: If True and scheme is 'prioritert' at level 3, merges
                                  "Introduksjonsprogram" and "Deltakere på arbeidsmarkedstiltak"
                                  into "Deltakere på arbeidsmarkedstiltak".

    Returns:
        The DataFrame with the new classification columns added.
    """
    df = df.copy()

    # Automatically derive status2 and status4 if status8_col is in the DataFrame
    if status8_col in df.columns:
        df = status(
            df,
            status8_col=status8_col,
            status2_col=status2_col,
            status4_col=status4_col,
        )

    if scheme == "sfp":
        return _classify_sfp(
            df, status2_col=status2_col, status4_col=status4_col
        )

    elif scheme == "prioritert":
        return _classify_prioritert(
            df,
            level=level,
            status4_col=status4_col,
            merge_intro_and_measures=merge_intro_and_measures,
        )

    else:
        raise ValueError("Scheme must be either 'sfp' or 'prioritert'")
