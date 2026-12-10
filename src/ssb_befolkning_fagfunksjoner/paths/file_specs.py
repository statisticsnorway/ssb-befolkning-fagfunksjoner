import re
from dataclasses import dataclass
from typing import Callable, Self

from fagfunksjoner import latest_version_path
from fagfunksjoner import next_version_path
from upath import UPath


_VERSION_RE = re.compile(r"_v(\d+)\.[^.]+$")


def get_version_number(filepath: str | UPath) -> int:
    """Henter versjonsnummer fra et filnavn som slutter på `_v{n}`."""
    match = _VERSION_RE.search(UPath(filepath).name)
    if match is None:
        raise ValueError(f"Fant ikke versjonssuffiks i {filepath!r}.")
    return int(match.group(1))


@dataclass(frozen=True)
class FileSpec:
    directory: UPath
    stem: str
    suffix: str = "parquet"
    metadata_qualifier: bool = False

    @property
    def metadata(self) -> Self:
        """Returnerer tilsvarende FileSpec for metadatafilen (__DOC.json)."""
        return type(self)(
            directory=self.directory,
            stem=self.stem,
            suffix="json",
            metadata_qualifier=True,
        )

    def version(self, n: int) -> UPath:
        """Filsti for eksplisitt versjonering."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("Versjonsnummer må være int.")
        if n < 0:
            raise ValueError("Versjonsnummer må være større enn eller lik 0.")

        version_suffix = "__DOC" if self.metadata_qualifier else ""
        return self.directory / f"{self.stem}_v{n}{version_suffix}.{self.suffix}"

    def latest(self) -> UPath:
        """Filsti for høyest eksisterende `_v{n}`."""
        return self._resolve(latest_version_path)

    def latest_timestamp(self) -> UPath:
        """Filsti for nyeste eksisterende `_YYYYMMDD_HHMMSS`."""
        pattern = re.compile(
            rf"{re.escape(self.stem)}_(\d{{8}}_\d{{6}})\.{re.escape(self.suffix)}"
        )
        candidates = [
            (m[1], p)
            for p in self.directory.glob(f"{self.stem}_*.{self.suffix}")
            if (m := pattern.fullmatch(p.name))
        ]
        if not candidates:
            raise FileNotFoundError(
                f"Fant ingen tidsstemplede filer som matcher "
                f"'{self.stem}_<YYYYMMDD_HHMMSS>.{self.suffix}' i {self.directory}"
            )
        return max(candidates, key=lambda c: c[0])[1]

    def next(self) -> UPath:
        """Filsti for neste versjonsnummer: `_v{n}`."""
        return self._resolve(next_version_path)  # pyright: ignore[reportArgumentType]

    def next_version_number(self) -> int:
        return get_version_number(self.next())

    def for_write(self, n: int | None = None) -> UPath:
        """Filsti for å skrive neste versjon (hvis ikke `n` er oppgitt).

        Sørger for at mappa eksisterer.
        """
        path = self.next() if n is None else self.version(n)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def _resolve(self, fn: Callable[[str], str]) -> UPath:
        uri = (self.directory / f"{self.stem}.{self.suffix}").as_uri()
        return UPath(fn(uri), protocol=self.directory.protocol)
