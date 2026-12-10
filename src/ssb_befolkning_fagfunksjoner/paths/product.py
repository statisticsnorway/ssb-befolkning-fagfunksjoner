import re
from typing import Protocol, Self
from typing import Literal
from typing import TypeAlias

from ssb_befolkning_fagfunksjoner.date_tools import validate_reference_date
from ssb_befolkning_fagfunksjoner.paths.file_specs import FileSpec
from upath import UPath
from datetime import date

DataType: TypeAlias = Literal["inndata", "klargjorte-data", "utdata", "temp", "logg"]

_YEAR_RE = re.compile(r"^(\d{4})")


class PathSettings(Protocol):
    """Protocol for config objects providing bucket paths."""
    
    @property
    def product_bucket(self) -> str: ...

    @property
    def shared_bucket_template(self) -> str | None: ...


def _as_date(value: str | date) -> date:
    return validate_reference_date(value) if isinstance(value, str) else value


def _default_suffix(datatype: DataType) -> str:
    return "log" if datatype == "logg" else "parquet"


def _year_from_label(period_label: str) -> int:
    match = _YEAR_RE.match(period_label)
    if match is None:
        raise ValueError(
            f"Ugyldig periodeetikett {period_label!r}: må starte med et firesifret år."
        )
    return int(match.group(1))


def _build_stem(
    shortname: str,
    period: str,
    *,
    prefix: str | None = None,
    qualifier: str | None = None,
) -> str:
    """[{prefix}_]{kortnavn}[-{qualifier}]_p{periode}"""
    head = f"{prefix}_{shortname}" if prefix else shortname
    if qualifier:
        head += f"-{qualifier}"
    return f"{head}_p{period}"


class _ProductPaths:
    """Felles klasse for produktstier."""
    shared_bucket_name: str

    def __init__(
        self,
        shortname: str,
        product_bucket: str,
        shared_bucket_template: str | None = None,
    ) -> None:
        self.shortname = shortname
        self.product_bucket = product_bucket
        self.shared_bucket_template = shared_bucket_template

    @classmethod
    def from_config(cls, shortname: str, settings: PathSettings) -> Self:
        return cls(
            shortname,
            settings.product_bucket,
            settings.shared_bucket_template,
        )
    
    def product_dir(self, datatype: DataType, *, year: int | None = None, subfolder: str | None = None) -> UPath:
        directory = UPath(self.product_bucket) / self.shortname / datatype
        if subfolder is not None:
            directory /= subfolder
        if year is not None:
            directory /= str(year)
        return directory

    def shared_dir(self, year: int) -> UPath:
        if self.shared_bucket_template is not None:
            bucket = self.shared_bucket_template.format(
                bucket_name=self.shared_bucket_name
            )
            return UPath(bucket) / self.shortname / str(year)
        raise ValueError("`shared_bucket` must be provided to resolve shared paths.")


class HendelsePaths(_ProductPaths):
    """Klasse for håndtering av filstier for hendelsesdata."""

    shared_bucket_name = "hendelser"

    def file(
        self,
        datatype: DataType,
        period_label: str,
        *,
        prefix: str | None = None,
        qualifier: str | None = None,
        suffix: str | None = None,
    ) -> FileSpec:
        year = _year_from_label(period_label)
        return FileSpec(
            self.product_dir(datatype, year=year),
            _build_stem(
                self.shortname, period_label, prefix=prefix, qualifier=qualifier
            ),
            suffix or _default_suffix(datatype),
        )

    def cumulative(self, *, from_year: int, to_year: int) -> FileSpec:
        return FileSpec(
            self.product_dir("temp", year=to_year),
            f"{self.shortname}_p{from_year}_p{to_year}",
        )

    def shared(self, period_label: str) -> FileSpec:
        return FileSpec(
            self.shared_dir(_year_from_label(period_label)),
            _build_stem(self.shortname, period_label),
        )


class BestandPaths(_ProductPaths):
    """Filstier for bestanddata."""

    shared_bucket_name = "folketall"

    def file(
        self,
        datatype: DataType,
        reference_date: str | date,
        *,
        qualifier: str | None = None,
        suffix: str | None = None,
        date_format: str = "%Y-%m-%d",
    ) -> FileSpec:
        ref_dt = _as_date(reference_date)
        return FileSpec(
            self.product_dir(datatype, year=ref_dt.year),
            _build_stem(
                self.shortname, ref_dt.strftime(date_format), qualifier=qualifier
            ),
            suffix or _default_suffix(datatype),
        )

    def shared(
        self, reference_date: str | date, *, date_format: str = "%Y-%m-%d"
    ) -> FileSpec:
        ref_dt = _as_date(reference_date)
        return FileSpec(
            self.shared_dir(ref_dt.year),
            _build_stem(self.shortname, ref_dt.strftime(date_format)),
        )
