import tomllib
from importlib.resources import files
from typing import Literal, Sequence, TypeAlias, Any, assert_never

import numpy as np
import pandas as pd


StatusScheme: TypeAlias = Literal["sfp", "prioritert"]


def _load_labourmarked_mapping() -> dict[str, Any]:
    with files("ssb_befolkning_fagfunksjoner.variables").joinpath("labourmarked_mappings.toml").open("rb") as f:
        return tomllib.load(f)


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
    levels: int | list[int] | None = None,
    merge_intro_and_measures: bool = False,
    *,
    status2_col: str = "status2",
    status4_col: str = "status4",
    status8_col: str = "pers_status8",
) -> pd.DataFrame:
    """Classifies individuals into labour market groups.

    Args:
        df: Input DataFrame.
        scheme: Classification scheme to use. Must be either "sfp" (default)
            or "prioritert". (Prioritert arbeidsstyrkestatus). Defaults to "sfp".
        levels: Levels to add, from 1 to 4. Only valid with `scheme`="prioritert".
            If None, all levels are added.
        status2_col: Name of the 2-digit status column.
        status4_col: Name of the 4-digit status column.
        status8_col: Name of the 8-digit status column. Used to derive the
            2- and 4-digit columns if they are missing.
        merge_intro_and_measures: If True, count "Introduksjonsprogram" as
            "Deltakere på arbeidsmarkedstiltak" at level 3. Only valid with
            `scheme`="prioritert".

    Returns:
        The DataFrame with the new classification columns added.

    Raises:
        ValueError: If `level` or `merge_intro_and_measures` is used with
            scheme "sfp".
    """
    df = df.copy()
    if scheme == "sfp" and (levels is not None or merge_intro_and_measures):
        raise ValueError(
            "`level` and `merge_intro_and_measures only apply to scheme='prioritert'"
        )

    # Derive status2 and status4
    df = status(
        df, status2_col=status2_col, status4_col=status4_col, status8_col=status8_col
    )

    match scheme:
        case "sfp":
            return _classify_sfp(df, status2_col=status2_col, status4_col=status4_col)
        case "prioritert":
            return _classify_prioritert(
                df, levels=levels, merge_intro_and_measures=merge_intro_and_measures, status4_col=status4_col,
            )
        case _:
            assert_never(scheme)


def _classify_sfp(
    df: pd.DataFrame,
    *,
    status2_col: str = "status2",
    status4_col: str = "status4",
) -> pd.DataFrame:
    """Helper function to perform SFP classification."""
    sfp_map: dict[str, Any] = _load_labourmarked_mapping()["sfp"]
    needed = [status2_col, status4_col, *sfp_map["needed_cols"]]

    missing = [col for col in needed if col not in df.columns]
    if missing:
        raise ValueError(f"DataFrame is missing required column(s): {missing}")

    # Define codes
    employed = df[status2_col].isin(["08", "16"])
    unemployed = df[status2_col].isin(["24"])
    health_benefits = df[status2_col].isin(["48"])
    other = (df[status2_col].isin(["56"]))
    unknown = df[status2_col].isin(["72"])
    social_benefits = df[status4_col].isin(["3208", "3216", "3224", "3232"])
    financial_assistance = df[status4_col] == "6424"
    cash_benefits = df[status4_col].isin(["6408", "6416"])
    reduced_ability_without_benefits = df[status4_col] == "6432"
    active_education = df["akt_ordutd"] == "1"
    active_intro = df["akt_intro"] == "1"
    no_active_work_or_intro = (
        df[["akt_loheltid", "akt_lodeltid", "akt_lolto", "akt_selvst", "akt_intro"]] == "0"
    ).all(axis=1)

    conditions = {
        "syss": employed & ~active_education,
        "syss_utd": employed & active_education,
        "utd": no_active_work_or_intro & active_education,
        "intro": active_intro & ~employed,
        "ledige": unemployed & ~active_education & ~active_intro,
        "arbeids": social_benefits & ~active_education,
        "helse": health_benefits,
        "sosial": financial_assistance,
        "kontant": cash_benefits,
        "andre": other | reduced_ability_without_benefits,
        "ukjent": unknown,
    }

    # Pick first (or empty) category which is True per row
    matched = pd.Series(
        np.select(list(conditions.values()), list(conditions), default=""),
        index=df.index,
    )

    # Map to value, name and shortname
    labels: dict[str, dict[str, int | str]] = sfp_map["labels"]
    df["aktiv"] = matched.map(labels["value"]).astype("Int64")
    df["aktiv_navn"] = matched.map(labels["name"]).astype("string")
    df["aktiv_navn_kort"] = matched.map(labels["shortname"]).astype("string")

    return df


def _classify_prioritert(
    df: pd.DataFrame,
    levels: int | Sequence[int] | None,
    merge_intro_and_measures: bool,
    *,
    status4_col: str = "status4",
) -> pd.DataFrame:
    """Helper function to perform Prioritert Arbeidsstyrkestatus classification across levels."""
    p_map: dict[str, Any] = _load_labourmarked_mapping()["prioritert"]
    
    valid_levels = {1, 2, 3, 4}

    if levels is None:
        levels_to_compute = valid_levels
    elif isinstance(levels, int):
        levels_to_compute = {levels}
    else:
        levels_to_compute = set(levels)

    if invalid := levels_to_compute - valid_levels:
        raise ValueError(f"Invalid level(s): {sorted(invalid)}")

    employed = df[status4_col].isin(["0808", "0816", "0824", "0832", "1608"])
    unemployed = df[status4_col] == "2408"
    social_benefits = df[status4_col].isin(["3208", "3216", "4816"])
    intro = df[status4_col] == "3240"
    education = df[status4_col] == "4008"
    aap = df[status4_col] == "4848"
    disability_benefits = df[status4_col].isin(["4856", "4864"])
    afp = df[status4_col] == "5616"
    pension = df[status4_col] == "5632"
    other = df[status4_col].isin(["3224", "4808", "5608", "5624", "5640", "6408", "6416", "6424", "6432"])
    unknown = df[status4_col] == "7208"

    df = df.copy()
    if 1 in levels_to_compute:
        conditions = {
            "i_arbeid": employed | unemployed,
            "utenfor": social_benefits | intro | education | aap | disability_benefits | afp | pension | other,
            "ukjent": unknown,
        }
    if 2 in levels_to_compute:
        conditions = {
            "syss": employed,
            "ledig": unemployed,
            "tiltak": social_benefits,
            "intro": intro,
            "utd": education,
            "aap_ufore": aap | disability_benefits,
            "pensjon": afp | pension,
            "andre": other,
            "ukjent": unknown,
        }
    if 3 in levels_to_compute:
        conditions = {
            "syss_utd": employed & (df["akt_ordutd"] == "1"),
            "syss_aap": employed & (df["akt_aap"] == "1"),
            "syss_ufore": employed & (df["akt_ufore"] == "1"),
            "syss_pensjon": employed & (df["akt_pensjon"] == "1"),
            "syss_ellers": employed & ~((df["akt_ordutd"] == "1") | (df["akt_aap"] == "1") | (df["akt_ufore"] == "1") | (df["akt_pensjon"] == "1")),
            "ledig": unemployed,
            "tiltak": social_benefits,
            "intro": intro,
            "utd": education,
            "aap": aap,
            "ufore": disability_benefits,
            "afp": afp,
            "alder": pension,
            "andre": other,
            "ukjent": unknown
        }
    if 4 in levels_to_compute:
        conditions = {
            "aktiv": employed | social_benefits | intro | education,
            "utenfor": unemployed | aap | disability_benefits | afp | pension | other,
            "ukjent": unknown,
        }

    return df
