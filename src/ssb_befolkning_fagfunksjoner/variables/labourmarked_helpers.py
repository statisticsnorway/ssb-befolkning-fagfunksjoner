import tomllib
from importlib.resources import files
from typing import Any

import numpy as np
import pandas as pd

# Load mapping configuration from TOML file
_mapping_file = files("ssb_befolkning_fagfunksjoner.variables").joinpath(
    "labourmarked_mappings.toml"
)
with _mapping_file.open("rb") as _f:
    _MAPPINGS = tomllib.load(_f)


def _classify_sfp(df: pd.DataFrame, status2_col: str, status4_col: str) -> pd.DataFrame:
    """Helper function to perform SFP classification."""
    sfp_map = _MAPPINGS["sfp"]
    needed = [
        status2_col,
        status4_col,
        *sfp_map["needed_cols"][2:],  # Dynamic inclusion of other needed cols
    ]

    if not all(col in df.columns for col in needed):
        return df

    cond_syss = (df[status2_col].isin(["08", "16"])) & (df["akt_ordutd"] == "0")
    cond_syss_utd = (df[status2_col].isin(["08", "16"])) & (df["akt_ordutd"] == "1")
    cond_utd = (
        (df["akt_loheltid"] == "0")
        & (df["akt_lodeltid"] == "0")
        & (df["akt_lolto"] == "0")
        & (df["akt_selvst"] == "0")
        & (df["akt_intro"] == "0")
        & (df["akt_ordutd"] == "1")
    )
    cond_intro = (df["akt_intro"] == "1") & (~df[status2_col].isin(["08", "16"]))
    cond_ledige = (
        (df[status2_col] == "24") & (df["akt_ordutd"] != "1") & (df["akt_intro"] != "1")
    )
    cond_arbeids = (df[status4_col].isin(["3208", "3216", "3224", "3232"])) & (
        df["akt_ordutd"] != "1"
    )
    cond_helse = df[status2_col] == "48"
    cond_sosial = df[status4_col] == "6424"
    cond_kontant = df[status4_col].isin(["6408", "6416"])
    cond_andre = (df[status4_col].isin(["6432"])) | (df[status2_col] == "56")
    cond_ukjent = df[status2_col] == "72"

    conditions = [
        cond_syss,
        cond_syss_utd,
        cond_utd,
        cond_intro,
        cond_ledige,
        cond_arbeids,
        cond_helse,
        cond_sosial,
        cond_kontant,
        cond_andre,
        cond_ukjent,
    ]

    df["aktiv"] = np.select(conditions, sfp_map["aktiv_values"], default=None)  # type: ignore[call-overload]
    df["aktiv_navn"] = np.select(conditions, sfp_map["aktiv_navn"], default=None)  # type: ignore[call-overload]
    df["aktiv_navn_kort"] = np.select(  # type: ignore[call-overload]
        conditions, sfp_map["aktiv_navn_kort"], default=None
    )

    return df


def _classify_niva1(s4: pd.Series, p_map: dict[str, Any]) -> pd.Series:
    """Maps status4 to Level 1 labels."""
    cond_i_arbeid = s4.isin(p_map["i_arbeid_codes"])
    cond_utenfor = s4.isin(p_map["utenfor_codes"])
    cond_ukjent = s4.isin(p_map["ukjent_codes"])

    return pd.Series(
        np.select(  # type: ignore[call-overload]
            [cond_i_arbeid, cond_utenfor, cond_ukjent],
            p_map["niva1"]["labels"],
            default=None,
        ),
        index=s4.index,
    )


def _classify_niva2(s4: pd.Series, p_map: dict[str, Any]) -> pd.Series:
    """Maps status4 to Level 2 labels."""
    cond_syss = s4.isin(p_map["syss_codes"])
    cond_ledig = s4.isin(p_map["ledig_codes"])
    cond_tiltak = s4.isin(p_map["tiltak_codes"])
    cond_intro = s4.isin(p_map["intro_codes"])
    cond_utd = s4.isin(p_map["utd_codes"])
    cond_aap_ufore = s4.isin(p_map["aap_ufore_codes"])
    cond_pensjon = s4.isin(p_map["pensjon_codes"])
    cond_andre = s4.isin(p_map["andre_codes"])
    cond_ukjent = s4.isin(p_map["ukjent_level2_codes"])

    return pd.Series(
        np.select(  # type: ignore[call-overload]
            [
                cond_syss,
                cond_ledig,
                cond_tiltak,
                cond_intro,
                cond_utd,
                cond_aap_ufore,
                cond_pensjon,
                cond_andre,
                cond_ukjent,
            ],
            p_map["niva2"]["labels"],
            default=None,
        ),
        index=s4.index,
    )


def _classify_niva3(
    df: pd.DataFrame,
    s4: pd.Series,
    p_map: dict[str, Any],
    merge_intro_and_measures: bool,
) -> pd.Series:
    """Maps status4 and active flags to Level 3 labels."""
    is_syss = s4.isin(p_map["syss_level3_codes"])

    has_utd = (
        df["akt_ordutd"] == "1"
        if "akt_ordutd" in df.columns
        else pd.Series(False, index=df.index)
    )
    has_aap = (
        df["akt_aap"] == "1"
        if "akt_aap" in df.columns
        else pd.Series(False, index=df.index)
    )
    has_ufore = (
        df["akt_ufore"] == "1"
        if "akt_ufore" in df.columns
        else pd.Series(False, index=df.index)
    )
    has_pensjon = (
        df["akt_pensjon"] == "1"
        if "akt_pensjon" in df.columns
        else pd.Series(False, index=df.index)
    )

    cond_syss_utd = is_syss & has_utd
    cond_syss_aap = is_syss & has_aap
    cond_syss_ufore = is_syss & has_ufore
    cond_syss_pensjon = is_syss & has_pensjon
    cond_syss_ellers = is_syss & ~(
        cond_syss_utd | cond_syss_aap | cond_syss_ufore | cond_syss_pensjon
    )

    cond_ledig = s4.isin(p_map["ledig_level3_codes"])
    cond_tiltak = s4.isin(p_map["tiltak_level3_codes"])
    cond_intro = s4.isin(p_map["intro_level3_codes"])
    cond_utd = s4.isin(p_map["utd_level3_codes"])
    cond_aap = s4.isin(p_map["aap_level3_codes"])
    cond_ufore = s4.isin(p_map["ufore_level3_codes"])
    cond_afp = s4.isin(p_map["afp_level3_codes"])
    cond_alder = s4.isin(p_map["alder_level3_codes"])
    cond_andre = s4.isin(p_map["andre_level3_codes"])
    cond_ukjent = s4.isin(p_map["ukjent_level3_codes"])

    labels = list(p_map["niva3"]["labels"])
    if merge_intro_and_measures:
        labels[7] = labels[6]

    return pd.Series(
        np.select(  # type: ignore[call-overload]
            [
                cond_syss_utd,
                cond_syss_aap,
                cond_syss_ufore,
                cond_syss_pensjon,
                cond_syss_ellers,
                cond_ledig,
                cond_tiltak,
                cond_intro,
                cond_utd,
                cond_aap,
                cond_ufore,
                cond_afp,
                cond_alder,
                cond_andre,
                cond_ukjent,
            ],
            labels,
            default=None,
        ),
        index=s4.index,
    )


def _classify_niva4(s4: pd.Series, p_map: dict[str, Any]) -> pd.Series:
    """Maps status4 to Level 4 labels."""
    cond_i_arbeid_tiltak_utd = s4.isin(p_map["i_arbeid_tiltak_utd_codes"])
    cond_utenfor = s4.isin(p_map["utenfor_level4_codes"])
    cond_ukjent = s4.isin(p_map["ukjent_level4_codes"])

    return pd.Series(
        np.select(  # type: ignore[call-overload]
            [cond_i_arbeid_tiltak_utd, cond_utenfor, cond_ukjent],
            p_map["niva4"]["labels"],
            default=None,
        ),
        index=s4.index,
    )


def _classify_prioritert(
    df: pd.DataFrame,
    level: int | list[int] | None,
    status4_col: str,
    merge_intro_and_measures: bool,
) -> pd.DataFrame:
    """Helper function to perform Prioritert Arbeidsstyrkestatus classification across levels."""
    p_map = _MAPPINGS["prioritert"]
    s4 = df[status4_col].astype(str).str.zfill(4)

    if level is None:
        levels_to_compute = [1, 2, 3, 4]
    elif isinstance(level, int):
        levels_to_compute = [level]
    else:
        levels_to_compute = list(level)

    if 1 in levels_to_compute:
        df["prioritert_niva1"] = _classify_niva1(s4, p_map)
    if 2 in levels_to_compute:
        df["prioritert_niva2"] = _classify_niva2(s4, p_map)
    if 3 in levels_to_compute:
        df["prioritert_niva3"] = _classify_niva3(
            df, s4, p_map, merge_intro_and_measures
        )
    if 4 in levels_to_compute:
        df["prioritert_niva4"] = _classify_niva4(s4, p_map)

    return df
