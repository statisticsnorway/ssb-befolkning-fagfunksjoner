import re
from datetime import date
from typing import Literal
from typing import Protocol
from typing import Self

from upath import UPath

from ssb_befolkning_fagfunksjoner.date_tools import validate_reference_date
from ssb_befolkning_fagfunksjoner.paths.file_specs import FileSpec

type DataType = Literal["inndata", "klargjorte-data", "utdata", "temp", "logg"]


class PathSettings(Protocol):
    """Protocol for configuration objects providing bucket paths."""

    @property
    def product_bucket(self) -> str:
        """Base URI or path for the product bucket."""
        ...

    @property
    def shared_bucket_template(self) -> str | None:
        """Template string with `{bucket_name}` for shared buckets, or `None`."""
        ...


def _as_date(value: str | date) -> date:
    return validate_reference_date(value) if isinstance(value, str) else value


def _default_suffix(datatype: DataType) -> str:
    return "log" if datatype == "logg" else "parquet"


def _year_from_label(period_label: str) -> int:
    match = re.match(r"^(\d{4})", period_label)
    if match is None:
        raise ValueError(
            f"Invalid period label {period_label!r}: must start with a four-digit year."
        )
    return int(match.group(1))


def _build_stem(
    shortname: str,
    period: str,
    *,
    prefix: str | None = None,
    qualifier: str | None = None,
) -> str:
    """Build filename stem `[{prefix}-]{shortname}[-{qualifier}]_p{period}`."""
    head = f"{prefix}-{shortname}" if prefix else shortname
    if qualifier:
        head += f"-{qualifier}"
    return f"{head}_p{period}"


class _ProductPaths:
    """Base class for product and shared directory paths."""

    shared_bucket_name: str

    def __init__(
        self,
        shortname: str,
        product_bucket: str,
        shared_bucket_template: str | None = None,
    ) -> None:
        """Initialize product paths.

        Args:
            shortname: Product shortname (e.g. `"doede"` or `"befolkning"`).
            product_bucket: Base path or URI to the product bucket.
            shared_bucket_template: Optional bucket template containing
                `{bucket_name}` for resolving shared paths.
        """
        self.shortname = shortname
        self.product_bucket = product_bucket
        self.shared_bucket_template = shared_bucket_template

    @classmethod
    def from_config(cls, shortname: str, settings: PathSettings) -> Self:
        """Construct an instance from a configuration object implementing `PathSettings`.

        Args:
            shortname: Product shortname.
            settings: Configuration object with `product_bucket` and
                `shared_bucket_template`.

        Returns:
            A configured paths instance.
        """
        return cls(
            shortname,
            settings.product_bucket,
            settings.shared_bucket_template,
        )

    def product_dir(
        self,
        datatype: DataType,
        *,
        year: int | None = None,
        subfolder: str | None = None,
    ) -> UPath:
        """Return the directory path for a given datatype in the product bucket.

        Args:
            datatype: Data stage folder (`"inndata"`, `"klargjorte-data"`,
                `"utdata"`, `"temp"`, or `"logg"`).
            year: Optional four-digit year subfolder.
            subfolder: Optional intermediate subfolder before `year`.

        Returns:
            Resolved product directory path.
        """
        directory = UPath(self.product_bucket) / self.shortname / datatype
        if subfolder is not None:
            directory /= subfolder
        if year is not None:
            directory /= str(year)
        return directory

    def shared_dir(self, year: int) -> UPath:
        """Return the directory path in the shared bucket for a given year.

        Args:
            year: Four-digit year.

        Returns:
            Resolved shared directory path.

        Raises:
            ValueError: If `shared_bucket_template` is not configured.
        """
        if self.shared_bucket_template is not None:
            bucket = self.shared_bucket_template.format(
                bucket_name=self.shared_bucket_name
            )
            return UPath(bucket) / self.shortname / str(year)
        raise ValueError(
            "`shared_bucket_template` must be provided to resolve shared paths."
        )


class HendelsePaths(_ProductPaths):
    """File path builder for demographic event datasets (`hendelser`)."""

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
        """Return a `FileSpec` for an event dataset in the product bucket.

        Args:
            datatype: Data stage folder.
            period_label: Period label starting with a four-digit year (e.g. `"2024-Q2"`).
            prefix: Optional prefix prepended to `shortname` with a hyphen.
            qualifier: Optional qualifier appended to `shortname` with a hyphen.
            suffix: Optional file extension override. Defaults to `"log"` for
                `"logg"` and `"parquet"` otherwise.

        Returns:
            Configured `FileSpec` instance.
        """
        year = _year_from_label(period_label)
        return FileSpec(
            self.product_dir(datatype, year=year),
            _build_stem(
                self.shortname,
                period=period_label,
                prefix=prefix,
                qualifier=qualifier,
            ),
            suffix or _default_suffix(datatype),
        )

    def cumulative(self, *, from_year: int, to_year: int) -> FileSpec:
        """Return a `FileSpec` for a cumulative multi-year file in `temp/{to_year}`.

        Args:
            from_year: Start year of the cumulative range.
            to_year: End year of the cumulative range.

        Returns:
            Configured `FileSpec` instance.
        """
        return FileSpec(
            self.product_dir("temp", year=to_year),
            f"{self.shortname}_p{from_year}_p{to_year}",
        )

    def shared(self, period_label: str) -> FileSpec:
        """Return a `FileSpec` for an event dataset in the shared `hendelser` bucket.

        Args:
            period_label: Period label starting with a four-digit year.

        Returns:
            Configured `FileSpec` instance.
        """
        return FileSpec(
            self.shared_dir(_year_from_label(period_label)),
            _build_stem(self.shortname, period_label),
        )


class BestandPaths(_ProductPaths):
    """File path builder for population stock datasets (`folketall`)."""

    shared_bucket_name = "folketall"

    def file(
        self,
        datatype: DataType,
        reference_date: str | date,
        *,
        prefix: str | None = None,
        qualifier: str | None = None,
        suffix: str | None = None,
        date_format: str = "%Y-%m-%d",
    ) -> FileSpec:
        """Return a `FileSpec` for a stock dataset in the product bucket.

        Args:
            datatype: Data stage folder.
            reference_date: Reference date as `date` or string (`YYYY-MM-DD` / `YYYYMMDD`).
            prefix: Optional prefix prepended to `shortname` with a hyphen.
            qualifier: Optional qualifier appended to `shortname` with a hyphen.
            suffix: Optional file extension override. Defaults to `"log"` for
                `"logg"` and `"parquet"` otherwise.
            date_format: `strftime` format used for the period part of the filename.

        Returns:
            Configured `FileSpec` instance.
        """
        ref_dt = _as_date(reference_date)
        return FileSpec(
            self.product_dir(datatype, year=ref_dt.year),
            _build_stem(
                self.shortname,
                period=ref_dt.strftime(date_format),
                prefix=prefix,
                qualifier=qualifier,
            ),
            suffix or _default_suffix(datatype),
        )

    def shared(
        self, reference_date: str | date, *, date_format: str = "%Y-%m-%d"
    ) -> FileSpec:
        """Return a `FileSpec` for a stock dataset in the shared `folketall` bucket.

        Args:
            reference_date: Reference date as `date` or string (`YYYY-MM-DD` / `YYYYMMDD`).
            date_format: `strftime` format used for the period part of the filename.

        Returns:
            Configured `FileSpec` instance.
        """
        ref_dt = _as_date(reference_date)
        return FileSpec(
            self.shared_dir(ref_dt.year),
            _build_stem(self.shortname, ref_dt.strftime(date_format)),
        )
