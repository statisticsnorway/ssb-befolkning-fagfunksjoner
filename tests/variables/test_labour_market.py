import pandas as pd
import pytest

from ssb_befolkning_fagfunksjoner.variables.labour_market import sfp_status
from ssb_befolkning_fagfunksjoner.variables.labour_market import status


def test_sfp_status_sfp_scheme() -> None:
    # Set up test data for the default 'sfp' scheme
    df = pd.DataFrame(
        {
            "status2": ["08", "16", "24", "48", "72", "99"],
            "status4": ["0808", "1608", "2408", "4816", "7208", "9999"],
            "akt_ordutd": ["0", "1", "0", "0", "0", "0"],
            "akt_loheltid": ["0", "0", "0", "0", "0", "0"],
            "akt_lodeltid": ["0", "0", "0", "0", "0", "0"],
            "akt_lolto": ["0", "0", "0", "0", "0", "0"],
            "akt_selvst": ["0", "0", "0", "0", "0", "0"],
            "akt_intro": ["0", "0", "0", "0", "0", "0"],
        }
    )

    result = sfp_status(df, scheme="sfp")

    # Assert that required columns are created
    assert "aktiv" in result.columns
    assert "aktiv_navn" in result.columns
    assert "aktiv_navn_kort" in result.columns

    # Verify specific classifications
    # Row 0: status2="08" and akt_ordutd="0" -> Sysselsatt (aktiv=1)
    assert result.loc[0, "aktiv"] == 1
    assert result.loc[0, "aktiv_navn"] == "Sysselsatt"
    assert result.loc[0, "aktiv_navn_kort"] == "Sysselsatt"

    # Row 1: status2="16" and akt_ordutd="1" -> Sysselsatt og under utdanning (aktiv=2)
    assert result.loc[1, "aktiv"] == 2
    assert result.loc[1, "aktiv_navn"] == "Sysselsatt og under utdanning"

    # Row 4: status2="72" -> Ukjent status (aktiv=11)
    assert result.loc[4, "aktiv"] == 11
    assert result.loc[4, "aktiv_navn"] == "Ukjent status"


def test_sfp_status_sfp_missing_columns() -> None:
    df = pd.DataFrame({"status2": ["08"], "status4": ["0808"]})
    # Missing required active columns should raise ValueError
    with pytest.raises(ValueError, match="DataFrame is missing required column"):
        sfp_status(df, scheme="sfp")


def test_sfp_status_prioritert_scheme_all_levels() -> None:
    df = pd.DataFrame(
        {
            "status4": [
                "0808",  # Sysselsatt heltid
                "2408",  # Helt arbeidsledig
                "3208",  # Tiltak (ordinære)
                "3240",  # Introduksjonsprogram
                "4008",  # Utdanning
                "4848",  # AAP
                "4864",  # Uføretrygd
                "5616",  # AFP
                "5632",  # Alderspensjon
                "6424",  # Sosialhjelp
                "7208",  # Ukjent
            ],
            "akt_ordutd": ["0"] * 11,
            "akt_aap": ["0"] * 11,
            "akt_ufore": ["0"] * 11,
            "akt_pensjon": ["0"] * 11,
        }
    )

    result = sfp_status(df, scheme="prioritert")

    # Verify columns are added
    for lvl in [1, 2, 3, 4]:
        assert f"prioritert_niva{lvl}" in result.columns

    # Level 1 Verifications
    # Sysselsatte (0808) and unemployed (2408) are in the labor force
    assert result.loc[0, "prioritert_niva1"] == "I arbeidsstyrken"
    assert result.loc[1, "prioritert_niva1"] == "I arbeidsstyrken"
    # Others are outside or unknown
    assert result.loc[2, "prioritert_niva1"] == "Utenfor arbeidsstyrken"
    assert result.loc[10, "prioritert_niva1"] == "Ukjent status"

    # Level 2 Verifications
    assert result.loc[0, "prioritert_niva2"] == "Sysselsatte"
    assert result.loc[1, "prioritert_niva2"] == "Registrerte arbeidsledige"
    assert result.loc[2, "prioritert_niva2"] == "Deltakere på arbeidsmarkedstiltak"
    assert result.loc[3, "prioritert_niva2"] == "Introduksjonsprogram"
    assert result.loc[4, "prioritert_niva2"] == "Under ordinær utdanning"
    assert (
        result.loc[5, "prioritert_niva2"]
        == "Mottakere av arbeidsavklaringspenger/uføretrygd"
    )
    assert (
        result.loc[6, "prioritert_niva2"]
        == "Mottakere av arbeidsavklaringspenger/uføretrygd"
    )
    assert result.loc[7, "prioritert_niva2"] == "Mottakere av AFP/alderspensjon"
    assert result.loc[8, "prioritert_niva2"] == "Mottakere av AFP/alderspensjon"
    assert result.loc[9, "prioritert_niva2"] == "Andre"
    assert result.loc[10, "prioritert_niva2"] == "Ukjent status"

    # Level 3 Verifications (with no active indicators)
    assert result.loc[0, "prioritert_niva3"] == "Sysselsatte ellers"
    assert result.loc[5, "prioritert_niva3"] == "Mottaker av arbeidsavklaringspenger"
    assert result.loc[6, "prioritert_niva3"] == "Mottaker av uføretrygd"
    assert result.loc[7, "prioritert_niva3"] == "Mottaker av AFP"
    assert result.loc[8, "prioritert_niva3"] == "Mottaker av alderspensjon"
    assert result.loc[9, "prioritert_niva3"] == "Andre ordninger"

    # Level 4 Verifications
    assert (
        result.loc[0, "prioritert_niva4"]
        == "I arbeid, under utdanning eller på arbeidsmarkedstiltak"
    )
    assert (
        result.loc[1, "prioritert_niva4"]
        == "Utenfor arbeid, utdanning og arbeidsmarkedstiltak (inkl. NEET for personer 15-29 år)"
    )
    assert result.loc[10, "prioritert_niva4"] == "Ukjent status"


def test_sfp_status_prioritert_level_selection() -> None:
    df = pd.DataFrame(
        {
            "status4": ["0808", "2408"],
            "akt_ordutd": ["0", "0"],
            "akt_aap": ["0", "0"],
            "akt_ufore": ["0", "0"],
            "akt_pensjon": ["0", "0"],
        }
    )

    # Test single level selection (int)
    res_single = sfp_status(df, scheme="prioritert", level=2)
    assert "prioritert_niva2" in res_single.columns
    assert "prioritert_niva1" not in res_single.columns

    # Test multiple level selection (list)
    res_multi = sfp_status(df, scheme="prioritert", level=[1, 3])
    assert "prioritert_niva1" in res_multi.columns
    assert "prioritert_niva3" in res_multi.columns
    assert "prioritert_niva2" not in res_multi.columns


def test_sfp_status_prioritert_level_3_sysselsatte_subgroups() -> None:
    # Verify subcategories of sysselsatte at level 3 when active flags are set
    df = pd.DataFrame(
        {
            "status4": ["0808", "0808", "0808", "0808", "0808"],
            "akt_ordutd": ["1", "0", "0", "0", "0"],
            "akt_aap": ["0", "1", "0", "0", "0"],
            "akt_ufore": ["0", "0", "1", "0", "0"],
            "akt_pensjon": ["0", "0", "0", "1", "0"],
        }
    )

    result = sfp_status(df, scheme="prioritert", level=3)

    assert result.loc[0, "prioritert_niva3"] == "Sysselsatte og under ordinær utdanning"
    assert (
        result.loc[1, "prioritert_niva3"]
        == "Sysselsatte og mottar arbeidsavklaringspenger"
    )
    assert result.loc[2, "prioritert_niva3"] == "Sysselsatte og mottar uføretrygd"
    assert (
        result.loc[3, "prioritert_niva3"] == "Sysselsatte og mottar AFP/alderspensjon"
    )
    assert result.loc[4, "prioritert_niva3"] == "Sysselsatte ellers"


def test_sfp_status_prioritert_merge_intro_and_measures() -> None:
    df = pd.DataFrame(
        {
            "status4": ["3240", "3208"],
            "akt_ordutd": ["0", "0"],
            "akt_aap": ["0", "0"],
            "akt_ufore": ["0", "0"],
            "akt_pensjon": ["0", "0"],
        }
    )

    # Without merge
    res_no_merge = sfp_status(
        df, scheme="prioritert", level=3, merge_intro_and_measures=False
    )
    assert res_no_merge.loc[0, "prioritert_niva3"] == "Introduksjonsprogram"
    assert (
        res_no_merge.loc[1, "prioritert_niva3"] == "Deltakere på arbeidsmarkedstiltak"
    )

    # With merge
    res_merge = sfp_status(
        df, scheme="prioritert", level=3, merge_intro_and_measures=True
    )
    assert res_merge.loc[0, "prioritert_niva3"] == "Deltakere på arbeidsmarkedstiltak"
    assert res_merge.loc[1, "prioritert_niva3"] == "Deltakere på arbeidsmarkedstiltak"


def test_invalid_scheme() -> None:
    df = pd.DataFrame({"status4": ["0808"]})
    # Type alias checks can raise TypeCheckError under typeguard, or ValueError otherwise
    with pytest.raises((ValueError, TypeError)):
        sfp_status(df, scheme="invalid")  # type: ignore[arg-type]


def test_status_extraction() -> None:
    df = pd.DataFrame({"pers_status8": [8081234, "16089999"]})
    result = status(df)

    assert "status2" in result.columns
    assert "status4" in result.columns

    # Integer gets zero-padded to 8 chars: "08081234" -> "08", "0808"
    assert result.loc[0, "status2"] == "08"
    assert result.loc[0, "status4"] == "0808"

    assert result.loc[1, "status2"] == "16"
    assert result.loc[1, "status4"] == "1608"


def test_sfp_status_automatic_derivation_from_status8() -> None:
    # Set up data with pers_status8 and no pre-existing status2/status4
    df = pd.DataFrame(
        {
            "pers_status8": ["08081234", "16085678"],
            "akt_ordutd": ["0", "0"],
            "akt_loheltid": ["0", "0"],
            "akt_lodeltid": ["0", "0"],
            "akt_lolto": ["0", "0"],
            "akt_selvst": ["0", "0"],
            "akt_intro": ["0", "0"],
        }
    )

    # Calling sfp_status should automatically trigger status() and create status2/status4
    result = sfp_status(df, scheme="sfp")

    assert "status2" in result.columns
    assert "status4" in result.columns
    assert "aktiv" in result.columns
    assert (
        result.loc[0, "aktiv"] == 1
    )  # Sysselsatt (since status2="08" and akt_ordutd="0")


def test_sfp_status_non_string_columns_raises_type_error() -> None:
    df = pd.DataFrame(
        {
            "status4": [808],  # int instead of str
            "akt_ordutd": ["0"],
            "akt_aap": ["0"],
            "akt_ufore": ["0"],
            "akt_pensjon": ["0"],
        }
    )
    with pytest.raises(TypeError, match="Column\\(s\\) must be of string dtype"):
        sfp_status(df, scheme="prioritert")


def test_sfp_status_invalid_arguments_and_levels() -> None:
    df = pd.DataFrame({"status4": ["0808"]})

    with pytest.raises(
        ValueError,
        match="`level` and `merge_intro_and_measures` only apply to scheme='prioritert'",
    ):
        sfp_status(df, scheme="sfp", level=1)

    with pytest.raises(ValueError, match="Invalid level\\(s\\)"):
        sfp_status(df, scheme="prioritert", level=5)


def test_status_missing_status8_col() -> None:
    df = pd.DataFrame({"other_col": ["12345678"]})
    with pytest.raises(
        ValueError, match="DataFrame is missing required column: pers_status8"
    ):
        status(df)
