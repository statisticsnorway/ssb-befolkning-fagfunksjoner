from functools import cache
import tomllib
from importlib.resources import files
from typing import Any

import numpy as np
import pandas as pd


@cache
def _load_labourmarked_config() -> dict[str, Any]:
    path = files("ssb_befolkning_fagfunksjoner.variables").joinpath("labourmarked_mappings.toml")
    with path.open("rb") as f:
        return tomllib.load(f)


def _match(conditions: dict[str, pd.Series]) -> pd.Series:
    """Return the key of the first condition each row matches, or <NA>."""
    matched = pd.Series(
        np.select(
            [c.fillna(False).astype(bool) for c in conditions.values()],
            list(conditions),
            default="",
        ),
        index=next(iter(conditions.values())).index,
    )
    return matched.mask(matched == "").astype("string")


def _code_flags(
    df: pd.DataFrame, col: str, codes: dict[str, list[str]]
) -> dict[str, pd.Series]:
    """One boolean Series per basic code group."""
    return {name: df[col].isin(c) for name, c in codes.items()}


def _get_sfp_conditions(
    df: pd.DataFrame,
    codes: dict[str, dict[str, list[str]]],
    *,
    status2_col: str,
    status4_col: str,
) -> dict[str, pd.Series]:
    """Generates the boolean conditions for SFP classification."""
    is2 = _code_flags(df, status2_col, codes["status2"])
    is4 = _code_flags(df, status4_col, codes["status4"])

    has_education = df["akt_ordutd"] == "1"
    has_intro_prog = df["akt_intro"] == "1"
    has_no_work_or_intro = (
        df[["akt_loheltid", "akt_lodeltid", "akt_lolto", "akt_selvst", "akt_intro"]]
        == "0"
    ).all(axis=1)

    return {
        "employed": is2["employed"] & ~has_education,
        "employed_with_education": is2["employed"] & has_education,
        "education": has_no_work_or_intro & has_education,
        "intro": has_intro_prog & ~is2["employed"],
        "unemployed": is2["unemployed"] & ~has_education & ~has_intro_prog,
        "job_seeker": is4["employment_benefits"] & ~has_education,
        "health": is2["health"],
        "social": is4["financial_assistance"],
        "cash": is4["cash_benefits"],
        "other": is2["other"] | is4["other"],
        "unknown": is2["unknown"],
    }


def classify_sfp(
    df: pd.DataFrame,
    *,
    status2_col: str,
    status4_col: str
) -> pd.DataFrame:
    """Helper function to perform SFP classification."""
    sfp_config: dict[str, Any] = _load_labourmarked_config()["sfp"]
    labels: dict[str, dict[str, Any]] = sfp_config["labels"]
    needed_cols = [status2_col, status4_col, *sfp_config["needed_cols"]]

    missing = [col for col in needed_cols if col not in df.columns]
    if missing:
        raise ValueError(f"DataFrame is missing required column(s): {missing}")

    conditions = _get_sfp_conditions(
        df, sfp_config["codes"], status2_col=status2_col, status4_col=status4_col
    )

    matched = _match(conditions)

    df = df.copy()
    df["aktiv"] = matched.map(labels["value"]).astype("Int64")
    df["aktiv_navn"] = matched.map(labels["name"]).astype("string")
    df["aktiv_navn_kort"] = matched.map(labels["shortname"]).astype("string")

    return df


def _get_prioritert_conditions1(
    df: pd.DataFrame,
    codes: dict[str, dict[str, list[str]]],
    *,
    status4_col: str,
) -> dict[str, pd.Series]:
    """Maps status4 to Level 1 labels."""
    is4 = _code_flags(df, status4_col, codes["status4"])

    return {
        "I arbeidsstyrken": is4["employed"] | is4["unemployed"],
        "Utenfor arbeidsstyrken": (
            is4["labour_measures"]
            | is4["intro"]
            | is4["education"]
            | is4["aap"]
            | is4["disability_benefits"]
            | is4["afp"]
            | is4["retirement_pension"]
            | is4["other"]
        ),
        "Ukjent status": is4["unknown"],
    }


def _get_prioritert_conditions2(
    df: pd.DataFrame,
    codes: dict[str, dict[str, list[str]]],
    *,
    status4_col: str,
) -> dict[str, pd.Series]:
    """Maps status4 to Level 2 labels."""
    is4 = _code_flags(df, status4_col, codes["status4"])

    return {
        "Sysselsatte": is4["employed"],
        "Registrerte arbeidsledige": is4["unemployed"],
        "Deltakere på arbeidsmarkedstiltak": is4["labour_measures"],
        "Introduksjonsprogram": is4["intro"],
        "Under ordinær utdanning": is4["education"],
        "Mottakere av arbeidsavklaringspenger/uføretrygd": is4["aap"] | is4["disability_benefits"],
        "Mottakere av AFP/alderspensjon": is4["afp"] | is4["retirement_pension"],
        "Andre": is4["other"],
        "Ukjent status": is4["unknown"],
    }


def _get_prioritert_conditions3(
    df: pd.DataFrame,
    codes: dict[str, dict[str, list[str]]],
    merge_intro_and_measures: bool,
    *,
    status4_col: str,
) -> dict[str, pd.Series]:
    """Maps status4 and active flags to Level 3 labels."""
    is4 = _code_flags(df, status4_col, codes["status4"])
    employed = is4["employed"]

    has_education = df["akt_ordutd"] == "1"
    has_aap = df["akt_aap"] == "1"
    has_disability_benefits = df["akt_ufore"] == "1"
    has_pension = df["akt_pensjon"] == "1"

    conditions = {
        "Sysselsatte og under ordinær utdanning": employed & has_education,
        "Sysselsatte og mottar arbeidsavklaringspenger": employed & has_aap,
        "Sysselsatte og mottar uføretrygd": employed & has_disability_benefits,
        "Sysselsatte og mottar AFP/alderspensjon": employed & has_pension,
        "Sysselsatte ellers": employed & ~(has_education | has_aap | has_disability_benefits | has_pension),
        "Registrerte arbeidsledige": is4["unemployed"],
        "Deltakere på arbeidsmarkedstiltak": is4["labour_measures"],
        "Introduksjonsprogram": is4["intro"],
        "Under ordinær utdanning": is4["education"],
        "Mottaker av arbeidsavklaringspenger": is4["aap"],
        "Mottaker av uføretrygd": is4["disability_benefits"],
        "Mottaker av AFP": is4["afp"],
        "Mottaker av alderspensjon": is4["retirement_pension"],
        "Andre ordninger": is4["other"],
        "Ukjent status": is4["unknown"],
    }

    if merge_intro_and_measures:
        conditions["Deltakere på arbeidsmarkedstiltak"] |= conditions.pop(
            "Introduksjonsprogram"
        )
    
    return conditions



def _get_prioritert_conditions4(
    df: pd.DataFrame,
    codes: dict[str, dict[str, list[str]]],
    *,
    status4_col: str,
) -> dict[str, pd.Series]:
    """Maps status4 to Level 4 labels."""
    is4 = _code_flags(df, status4_col, codes["status4"])

    return {
        "I arbeid, under utdanning eller på arbeidsmarkedstiltak": (
            is4["employed"]
            | is4["labour_measures"]
            | is4["intro"]
            | is4["education"]
        ),
        "Utenfor arbeid, utdanning og arbeidsmarkedstiltak (inkl. NEET for personer 15–29 år)": (
            is4["unemployed"]
            | is4["aap"]
            | is4["disability_benefits"]
            | is4["afp"]
            | is4["retirement_pension"]
            | is4["other"]
         ),
        "Ukjent status": is4["unknown"]
    }


def classify_prioritert(
    df: pd.DataFrame,
    level: int | list[int] | None,
    merge_intro_and_measures: bool,
    *,
    status4_col: str = "status4",
) -> pd.DataFrame:
    """Helper function to perform Prioritert Arbeidsstyrkestatus classification across levels."""
    df = df.copy()
    prio_config = _load_labourmarked_config()["prioritert"]

    # Check that level input is valid and normalise to set[int]
    valid = {1, 2, 3, 4}
    if level is None:
        levels_to_compute = valid
    elif isinstance(level, int):
        levels_to_compute = {level}
    else:
        levels_to_compute = set(level)

    # Raise error is invalid level is provided
    if invalid := levels_to_compute - valid:
        raise ValueError(f"Invalid level(s): {sorted(invalid)}")

    # Check and raise error if the required columns do not exist in the DataFrame
    needed_cols = [status4_col]
    if 3 in levels_to_compute:
        needed_cols += prio_config["needed_cols_level3"]
    
    missing = [col for col in needed_cols if col not in df.columns]
    if missing:
        raise ValueError(f"DataFrame is missing required column(s): {missing}")

    # Classify
    codes = prio_config["codes"]

    if 1 in levels_to_compute:
        df["prioritert_niva1"] = _match(
            _get_prioritert_conditions1(df, codes, status4_col=status4_col)
        )
    
    if 2 in levels_to_compute:
        df["prioritert_niva2"] = _match(
            _get_prioritert_conditions2(df, codes, status4_col=status4_col)
        )
    
    if 3 in levels_to_compute:
        df["prioritert_niva3"] = _match(
            _get_prioritert_conditions3(df, codes, merge_intro_and_measures, status4_col=status4_col)
        )
    
    if 4 in levels_to_compute:
        df["prioritert_niva4"] = _match(
            _get_prioritert_conditions4(df, codes, status4_col=status4_col)
        )

    return df
