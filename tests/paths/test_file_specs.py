from pathlib import Path

import pytest
from upath import UPath

from ssb_befolkning_fagfunksjoner.paths import FileSpec


def test_suffix_normalization(tmp_path: Path) -> None:
    spec_with_dot = FileSpec(UPath(tmp_path), "doede_p2024", suffix=".csv")
    spec_without_dot = FileSpec(UPath(tmp_path), "doede_p2024", suffix="csv")

    assert spec_with_dot.suffix == "csv"
    assert spec_with_dot.version(1) == spec_without_dot.version(1)
    assert spec_with_dot.version(1).name == "doede_p2024_v1.csv"


def test_version_and_metadata(tmp_path: Path) -> None:
    spec = FileSpec(UPath(tmp_path), "doede_p2024")

    assert spec.version(0) == UPath(tmp_path) / "doede_p2024_v0.parquet"
    assert spec.version(3) == UPath(tmp_path) / "doede_p2024_v3.parquet"
    assert spec.metadata.version(3) == UPath(tmp_path) / "doede_p2024_v3__DOC.json"


@pytest.mark.parametrize("invalid_n", [True, False, "1", 1.5, None])
def test_version_invalid_type(tmp_path: Path, invalid_n: object) -> None:
    spec = FileSpec(UPath(tmp_path), "doede_p2024")
    with pytest.raises(TypeError, match="Version number must be an int"):
        spec.version(invalid_n)  # type: ignore[arg-type]


def test_version_negative_raises(tmp_path: Path) -> None:
    spec = FileSpec(UPath(tmp_path), "doede_p2024")
    with pytest.raises(ValueError, match="greater than or equal to 0"):
        spec.version(-1)


@pytest.mark.parametrize(
    "filename, expected",
    [
        ("folk_vest_p2024_v1.parquet", 1),
        ("folk_vest_p2024_v12.parquet", 12),
        ("folk_vest_p2024_v0.parquet", 0),
        ("folk_vest_p2024_v1__DOC.parquet", None),
        ("folk_vest_p2024_v1_extra.parquet", None),
        ("folk_vest_p2024_v1.csv", None),
        ("other_p2024_v1.parquet", None),
    ],
)
def test_get_version_number_regular(
    tmp_path: Path, filename: str, expected: int | None
) -> None:
    spec = FileSpec(UPath(tmp_path), "folk_vest_p2024")
    assert spec._get_version_number(filename) == expected


@pytest.mark.parametrize(
    "filename, expected",
    [
        ("folk_vest_p2024_v1__DOC.json", 1),
        ("folk_vest_p2024_v10__DOC.json", 10),
        ("folk_vest_p2024_v1.json", None),
        ("folk_vest_p2024_v1__DOC.parquet", None),
    ],
)
def test_get_version_number_metadata(
    tmp_path: Path, filename: str, expected: int | None
) -> None:
    spec = FileSpec(UPath(tmp_path), "folk_vest_p2024").metadata
    assert spec._get_version_number(filename) == expected


def test_versioning_empty_and_non_existent_dir(tmp_path: Path) -> None:
    missing_dir = UPath(tmp_path) / "sub" / "2024"
    spec = FileSpec(missing_dir, "doede_p2024")

    assert spec.next_version_number() == 1
    assert spec.next() == missing_dir / "doede_p2024_v1.parquet"
    with pytest.raises(FileNotFoundError, match="No versioned files found"):
        spec.latest()


def test_latest_and_next_versions(tmp_path: Path) -> None:
    base = UPath(tmp_path)
    spec = FileSpec(base, "doede_p2024")

    (base / "doede_p2024_v1.parquet").touch()
    (base / "doede_p2024_v2.parquet").touch()
    (base / "doede_p2024_v10.parquet").touch()
    # Unrelated files that should be ignored
    (base / "doede_p2024_v99_extra.parquet").touch()
    (base / "doede_p2024_v10__DOC.json").touch()

    assert spec.latest() == base / "doede_p2024_v10.parquet"
    assert spec.next_version_number() == 11
    assert spec.next() == base / "doede_p2024_v11.parquet"

    assert spec.metadata.latest() == base / "doede_p2024_v10__DOC.json"
    assert spec.metadata.next_version_number() == 11
    assert spec.metadata.next() == base / "doede_p2024_v11__DOC.json"


def test_for_write_creates_directory(tmp_path: Path) -> None:
    target_dir = UPath(tmp_path) / "nested" / "2024"
    spec = FileSpec(target_dir, "doede_p2024")

    path_v1 = spec.for_write()
    assert path_v1 == target_dir / "doede_p2024_v1.parquet"
    assert target_dir.exists()

    path_v5 = spec.for_write(5)
    assert path_v5 == target_dir / "doede_p2024_v5.parquet"


def test_latest_timestamp(tmp_path: Path) -> None:
    base = UPath(tmp_path)
    spec = FileSpec(base, "freg-doede_p2024")

    with pytest.raises(FileNotFoundError, match="No timestamped files found"):
        spec.latest_timestamp()

    (base / "freg-doede_p2024_20240101_120000.parquet").touch()
    (base / "freg-doede_p2024_20240615_083000.parquet").touch()
    (base / "freg-doede_p2024_v1.parquet").touch()

    assert spec.latest_timestamp() == base / "freg-doede_p2024_20240615_083000.parquet"

    missing_spec = FileSpec(base / "missing", "freg-doede_p2024")
    with pytest.raises(FileNotFoundError, match="No timestamped files found"):
        missing_spec.latest_timestamp()
