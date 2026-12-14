import re
from dataclasses import dataclass
from typing import Self

from upath import UPath


@dataclass(frozen=True)
class FileSpec:
    """Specification for resolving versioned and timestamped file paths.

    Attributes:
        directory: Directory where the file resides.
        stem: Base filename without version, timestamp, or extension.
        suffix: File extension without leading dot. Defaults to `"parquet"`.
        metadata_qualifier: Whether the spec targets a `__DOC.json` metadata file.
    """

    directory: UPath
    stem: str
    suffix: str = "parquet"
    metadata_qualifier: bool = False

    def __post_init__(self) -> None:
        """Normalize suffix by stripping any leading dot."""
        object.__setattr__(self, "suffix", self.suffix.lstrip("."))

    @property
    def _doc_suffix(self) -> str:
        return "__DOC" if self.metadata_qualifier else ""

    @property
    def metadata(self) -> Self:
        """Return a corresponding FileSpec for the metadata file (`__DOC.json`)."""
        return type(self)(
            directory=self.directory,
            stem=self.stem,
            suffix="json",
            metadata_qualifier=True,
        )

    def version(self, n: int) -> UPath:
        """Return the file path for an explicit version number `_v{n}`.

        Args:
            n: Non-negative version number.

        Returns:
            Full path to the specified version.

        Raises:
            TypeError: If `n` is not an integer.
            ValueError: If `n` is negative.
        """
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("Version number must be an int.")
        if n < 0:
            raise ValueError("Version number must be greater than or equal to 0.")

        return self.directory / f"{self.stem}_v{n}{self._doc_suffix}.{self.suffix}"

    def latest(self) -> UPath:
        """Return the file path for the highest existing version `_v{n}`.

        Returns:
            Full path to the latest versioned file.

        Raises:
            FileNotFoundError: If no versioned files match this spec.
        """
        candidates = self._versioned_files()
        if not candidates:
            raise FileNotFoundError(
                f"No versioned files found for {self.stem!r} in {self.directory}"
            )
        return max(candidates, key=lambda c: c[0])[1]

    def latest_timestamp(self) -> UPath:
        """Return the file path for the most recent `_YYYYMMDD_HHMMSS` file.

        Returns:
            Full path to the latest timestamped file.

        Raises:
            FileNotFoundError: If no timestamped files match this spec.
        """
        candidates = self._timestamped_files()
        if not candidates:
            raise FileNotFoundError(
                f"No timestamped files found for {self.stem!r} in {self.directory}"
            )
        return max(candidates, key=lambda c: c[0])[1]

    def next_version_number(self) -> int:
        """Return the next available version number (1 if no versions exist yet)."""
        candidates = self._versioned_files()
        return max((v for v, _ in candidates), default=0) + 1

    def next(self) -> UPath:
        """Return the file path for the next version number `_v{n}`."""
        return self.version(self.next_version_number())

    def for_write(self, n: int | None = None) -> UPath:
        """Return the file path for writing and ensure the parent directory exists.

        Args:
            n: Explicit version number, or `None` to use the next available version.

        Returns:
            Full path ready for writing.
        """
        path = self.next() if n is None else self.version(n)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def _get_version_number(self, filename: str) -> int | None:
        """Extract version number if `filename` matches this FileSpec, else `None`."""
        stem = re.escape(self.stem)
        suffix = re.escape(self.suffix)
        pattern = rf"{stem}_v(\d+){self._doc_suffix}\.{suffix}"

        match = re.fullmatch(pattern, filename)
        return int(match.group(1)) if match else None

    def _get_timestamp(self, filename: str) -> str | None:
        """Extract timestamp (`YYYYMMDD_HHMMSS`) if `filename` matches, else `None`."""
        stem = re.escape(self.stem)
        suffix = re.escape(self.suffix)
        pattern = rf"{stem}_(\d{{8}}_\d{{6}})\.{suffix}"

        match = re.fullmatch(pattern, filename)
        return match.group(1) if match else None

    def _versioned_files(self) -> list[tuple[int, UPath]]:
        if not self.directory.exists():
            return []

        glob_pattern = f"{self.stem}_v*{self._doc_suffix}.{self.suffix}"
        files: list[tuple[int, UPath]] = []
        for path in self.directory.glob(glob_pattern):
            version = self._get_version_number(path.name)
            if version is not None:
                files.append((version, path))

        return files

    def _timestamped_files(self) -> list[tuple[str, UPath]]:
        if not self.directory.exists():
            return []

        glob_pattern = f"{self.stem}_*.{self.suffix}"
        files: list[tuple[str, UPath]] = []
        for path in self.directory.glob(glob_pattern):
            timestamp_str = self._get_timestamp(path.name)
            if timestamp_str is not None:
                files.append((timestamp_str, path))

        return files
