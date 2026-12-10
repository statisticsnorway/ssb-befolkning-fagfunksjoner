import tomllib
from functools import cache
from importlib.resources import files
from typing import Any

import numpy as np
import pandas as pd

# Konstanter for å unngå dupliserte tekststrenger i SonarCloud
SYSSELSATT = "Sysselsatt"
SYSSELSATT_OG_UNDER_UTDANNING = "Sysselsatt og under utdanning"
UNDER_UTDANNING = "Under utdanning"
UKJENT_STATUS = "Ukjent status"
ANNET = "Annet"


# Label correspondence table: name -> (code, shortname)
SFP_LABELS = {
    SYSSELSATT: (1, SYSSELSATT),
    SYSSELSATT_OG_UNDER_UTDANNING: (2, SYSSELSATT_OG_UNDER_UTDANNING),
    UNDER_UTDANNING: (3, UNDER_UTDANNING),
    "Introduksjonsordning": (4, UNDER_UTDANNING),
    "Registrert helt ledige": (5, "Registrert ledig eller på tiltak"),
    "Andre arbeidssøkende": (6, "Registrert ledig eller på tiltak"),
    "Helserelaterte ytelser": (7, ANNET),
    "Sosialhjelp": (8, ANNET),
    "Kontantstøtte eller enslig forsørger": (9, ANNET),
    "Andre grupper": (10, ANNET),
    UKJENT_STATUS: (11, UKJENT_STATUS),
}


@cache
def _load_lab_market_config() -> dict[str, Any]:
    path = files("ssb_befolkning_fagfunksjoner.variables").joinpath(
        "labour_market_mappings.toml"
    )
    with path.open("rb") as f:
        return tomllib.load(f)


def _validate_columns(df: pd.DataFrame, needed_cols: list[str]) -> None:
    """Checks that required columns exist."""
    missing = [col for col in needed_cols if col not in df.columns]
    if missing:
        raise ValueError(f"DataFrame is missing required column(s): {missing}")


def _is_active(series: pd.Series) -> pd.Series:
    """Checks if a series has an active value (1, 1.0, '1', '01') regardless of dtype."""
    return series.isin([1, 1.0, "1", "01"])


def _match(conditions: dict[str, pd.Series]) -> pd.Series:
    """Return the key of the first condition each row matches, or <NA>."""
    labels = list(conditions.keys())
    condition_list = [
        series.fillna(False).astype(bool) for series in conditions.values()
    ]

    matched = pd.Series(
        np.select(condition_list, labels, default=""),
        index=condition_list[0].index,
        dtype="string",
    )
    return matched.replace("", pd.NA)


def _code_flags(
    df: pd.DataFrame, col: str, codes: dict[str, list[str]]
) -> dict[str, pd.Series]:
    """One boolean Series per basic code group."""
    return {name: df[col].isin(code_list) for name, code_list in codes.items()}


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

    har_utdanning = _is_active(df["akt_ordutd"])
    har_intro = _is_active(df["akt_intro"])
    ingen_jobb_eller_intro = (
        ~_is_active(df["akt_loheltid"])
        & ~_is_active(df["akt_lodeltid"])
        & ~_is_active(df["akt_lolto"])
        & ~_is_active(df["akt_selvst"])
        & ~_is_active(df["akt_intro"])
    )

    return {
        SYSSELSATT: is2["sysselsatt"] & ~har_utdanning,
        SYSSELSATT_OG_UNDER_UTDANNING: is2["sysselsatt"] & har_utdanning,
        UNDER_UTDANNING: ingen_jobb_eller_intro & har_utdanning,
        "Introduksjonsordning": har_intro & ~is2["sysselsatt"],
        "Registrert helt ledige": is2["arbeidsledig"] & ~har_utdanning & ~har_intro,
        "Andre arbeidssøkende": is4["arbeidssoekende"] & ~har_utdanning,
        "Helserelaterte ytelser": is2["helse"],
        "Sosialhjelp": is4["sosialhjelp"],
        "Kontantstøtte eller enslig forsørger": is4["kontantstoette"],
        "Andre grupper": is2["andre"] | is4["andre"],
        UKJENT_STATUS: is2["ukjent"],
    }


def classify_sfp(
    df: pd.DataFrame,
    *,
    status2_col: str,
    status4_col: str,
) -> pd.DataFrame:
    """Helper function to perform SFP classification."""
    sfp_config: dict[str, Any] = _load_lab_market_config()["sfp"]
    needed_cols = [status2_col, status4_col] + sfp_config["needed_cols"]

    _validate_columns(df, needed_cols)

    conditions = _get_sfp_conditions(
        df, sfp_config["codes"], status2_col=status2_col, status4_col=status4_col
    )

    matched = _match(conditions)

    code_mapping = {name: code for name, (code, _) in SFP_LABELS.items()}
    shortname_mapping = {name: shortname for name, (_, shortname) in SFP_LABELS.items()}

    df = df.copy()
    df["aktiv_navn"] = matched
    df["aktiv"] = matched.map(code_mapping).astype("Int64")
    df["aktiv_navn_kort"] = matched.map(shortname_mapping).astype("string")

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
        "I arbeidsstyrken": is4["sysselsatt"] | is4["arbeidsledig"],
        "Utenfor arbeidsstyrken": (
            is4["arbeidsmarkedstiltak"]
            | is4["intro"]
            | is4["utdanning"]
            | is4["aap"]
            | is4["ufoeretrygd"]
            | is4["afp"]
            | is4["alderspensjon"]
            | is4["andre"]
        ),
        UKJENT_STATUS: is4["ukjent"],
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
        "Sysselsatte": is4["sysselsatt"],
        "Registrerte arbeidsledige": is4["arbeidsledig"],
        "Deltakere på arbeidsmarkedstiltak": is4["arbeidsmarkedstiltak"],
        "Introduksjonsprogram": is4["intro"],
        "Under ordinær utdanning": is4["utdanning"],
        "Mottakere av arbeidsavklaringspenger/uføretrygd": is4["aap"]
        | is4["ufoeretrygd"],
        "Mottakere av AFP/alderspensjon": is4["afp"] | is4["alderspensjon"],
        "Andre": is4["andre"],
        UKJENT_STATUS: is4["ukjent"],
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
    sysselsatt = is4["sysselsatt"]

    har_utdanning = _is_active(df["akt_ordutd"])
    har_aap = _is_active(df["akt_arbap"])
    har_ufoeretrygd = _is_active(df["akt_variguf"])

    har_aldersp = (
        _is_active(df["akt_aldersp"])
        if "akt_aldersp" in df.columns
        else pd.Series(False, index=df.index)
    )
    har_afp = (
        _is_active(df["akt_afp"])
        if "akt_afp" in df.columns
        else pd.Series(False, index=df.index)
    )
    har_pensjon = har_aldersp | har_afp

    conditions = {
        "Sysselsatte og under ordinær utdanning": sysselsatt & har_utdanning,
        "Sysselsatte og mottar arbeidsavklaringspenger": sysselsatt & har_aap,
        "Sysselsatte og mottar uføretrygd": sysselsatt & har_ufoeretrygd,
        "Sysselsatte og mottar AFP/alderspensjon": sysselsatt & har_pensjon,
        "Sysselsatte ellers": sysselsatt
        & ~(har_utdanning | har_aap | har_ufoeretrygd | har_pensjon),
        "Registrerte arbeidsledige": is4["arbeidsledig"],
        "Deltakere på arbeidsmarkedstiltak": is4["arbeidsmarkedstiltak"],
        "Introduksjonsprogram": is4["intro"],
        "Under ordinær utdanning": is4["utdanning"],
        "Mottaker av arbeidsavklaringspenger": is4["aap"],
        "Mottaker av uføretrygd": is4["ufoeretrygd"],
        "Mottaker av AFP": is4["afp"],
        "Mottaker av alderspensjon": is4["alderspensjon"],
        "Andre ordninger": is4["andre"],
        UKJENT_STATUS: is4["ukjent"],
    }

    if merge_intro_and_measures:
        conditions["Deltakere på arbeidsmarkedstiltak"] = (
            conditions["Deltakere på arbeidsmarkedstiltak"]
            | conditions["Introduksjonsprogram"]
        )
        del conditions["Introduksjonsprogram"]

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
            is4["sysselsatt"]
            | is4["arbeidsmarkedstiltak"]
            | is4["intro"]
            | is4["utdanning"]
        ),
        "Utenfor arbeid, utdanning og arbeidsmarkedstiltak (inkl. NEET for personer 15-29 år)": (
            is4["arbeidsledig"]
            | is4["aap"]
            | is4["ufoeretrygd"]
            | is4["afp"]
            | is4["alderspensjon"]
            | is4["andre"]
        ),
        UKJENT_STATUS: is4["ukjent"],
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
    prio_config = _load_lab_market_config()["prioritert"]

    # Check that level input is valid and normalise to set[int]
    valid_levels = [1, 2, 3, 4]
    if level is None:
        levels_to_compute = valid_levels
    elif isinstance(level, int):
        levels_to_compute = [level]
    else:
        levels_to_compute = list(level)

    # Raise error is invalid level is provided
    invalid_levels = [lvl for lvl in levels_to_compute if lvl not in valid_levels]
    if invalid_levels:
        raise ValueError(
            f"Invalid level(s): {invalid_levels}. Must be in {valid_levels}."
        )

    # Check and raise error if the required columns do not exist in the DataFrame
    needed_cols = [status4_col]
    if 3 in levels_to_compute:
        needed_cols += prio_config["needed_cols_level3"]

    _validate_columns(df, needed_cols)

    codes = prio_config["codes"]

    if 1 in levels_to_compute:
        df["prioritert_niva1"] = _match(
            conditions=_get_prioritert_conditions1(df, codes, status4_col=status4_col)
        )

    if 2 in levels_to_compute:
        df["prioritert_niva2"] = _match(
            conditions=_get_prioritert_conditions2(df, codes, status4_col=status4_col)
        )

    if 3 in levels_to_compute:
        df["prioritert_niva3"] = _match(
            conditions=_get_prioritert_conditions3(
                df, codes, merge_intro_and_measures, status4_col=status4_col
            )
        )

    if 4 in levels_to_compute:
        df["prioritert_niva4"] = _match(
            _get_prioritert_conditions4(df, codes, status4_col=status4_col)
        )

    return df
