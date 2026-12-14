from dataclasses import dataclass
from datetime import date

import pytest
from upath import UPath

from ssb_befolkning_fagfunksjoner.paths import BestandPaths
from ssb_befolkning_fagfunksjoner.paths import HendelsePaths


@dataclass
class DummySettings:
    product_bucket: str = "/buckets/produkt"
    shared_bucket_template: str | None = "/buckets/delt-{bucket_name}"


def test_hendelse_paths_file_and_dirs() -> None:
    paths = HendelsePaths("doede", "/buckets/produkt")

    assert paths.product_dir("inndata") == UPath("/buckets/produkt/doede/inndata")
    assert paths.product_dir("inndata", year=2024, subfolder="raw") == UPath(
        "/buckets/produkt/doede/inndata/raw/2024"
    )

    spec = paths.file(
        "klargjorte-data", "2024-Q2", prefix="freg", qualifier="forelopig"
    )
    assert spec.directory == UPath("/buckets/produkt/doede/klargjorte-data/2024")
    assert spec.stem == "freg-doede-forelopig_p2024-Q2"
    assert spec.suffix == "parquet"
    assert spec.version(1) == UPath(
        "/buckets/produkt/doede/klargjorte-data/2024/freg-doede-forelopig_p2024-Q2_v1.parquet"
    )


def test_hendelse_paths_log_and_custom_suffix() -> None:
    paths = HendelsePaths("doede", "/buckets/produkt")

    log_spec = paths.file("logg", "2024")
    assert log_spec.suffix == "log"
    assert log_spec.version(1).name == "doede_p2024_v1.log"

    csv_spec = paths.file("utdata", "2024", suffix=".csv")
    assert csv_spec.suffix == "csv"
    assert csv_spec.version(1).name == "doede_p2024_v1.csv"


def test_hendelse_paths_cumulative_and_shared() -> None:
    paths = HendelsePaths.from_config("doede", DummySettings())

    cum_spec = paths.cumulative(from_year=2020, to_year=2024)
    assert cum_spec.version(1) == UPath(
        "/buckets/produkt/doede/temp/2024/doede_p2020_p2024_v1.parquet"
    )

    shared_spec = paths.shared("2024-05")
    assert shared_spec.version(2) == UPath(
        "/buckets/delt-hendelser/doede/2024/doede_p2024-05_v2.parquet"
    )


def test_hendelse_paths_errors() -> None:
    paths = HendelsePaths("doede", "/buckets/produkt")

    with pytest.raises(ValueError, match="Invalid period label"):
        paths.file("inndata", "Q1-2024")

    with pytest.raises(ValueError, match="shared_bucket_template"):
        paths.shared("2024")


def test_bestand_paths_file_and_shared() -> None:
    paths = BestandPaths.from_config("befolkning", DummySettings())

    spec_str = paths.file(
        "utdata",
        "2024-01-01",
        prefix="freg",
        qualifier="endelig",
    )
    assert spec_str.version(1) == UPath(
        "/buckets/produkt/befolkning/utdata/2024/freg-befolkning-endelig_p2024-01-01_v1.parquet"
    )

    spec_date = paths.file(
        "inndata",
        date(2024, 1, 1),
        date_format="%Y%m%d",
    )
    assert spec_date.version(1) == UPath(
        "/buckets/produkt/befolkning/inndata/2024/befolkning_p20240101_v1.parquet"
    )

    shared_spec = paths.shared(date(2024, 1, 1))
    assert shared_spec.version(1) == UPath(
        "/buckets/delt-folketall/befolkning/2024/befolkning_p2024-01-01_v1.parquet"
    )
    assert shared_spec.metadata.version(1) == UPath(
        "/buckets/delt-folketall/befolkning/2024/befolkning_p2024-01-01_v1__DOC.json"
    )
