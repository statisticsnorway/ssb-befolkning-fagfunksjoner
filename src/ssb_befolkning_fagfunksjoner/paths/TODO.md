# Status og videre plan for `paths`-modulen

## Hva som er ferdigstilt
1. **Fjernet hardkodet avhengighet (`from config.config import settings`):**
   - Innført `PathSettings` (`Protocol`) med `@property` for `product_bucket` og `shared_bucket_template`.
   - `_ProductPaths` tar nå `shortname`, `product_bucket` og valgfri `shared_bucket_template` i `__init__`, samt tilbyr `@classmethod def from_config(cls, shortname: str, settings: PathSettings) -> Self`.
2. **Modul-oppdeling og opprydding:**
   - Delt opp i `paths/product.py`, `paths/file_specs.py` og `paths/__init__.py`.
   - Flyttet ut prosjektspesifikk partisjonskode (`PartitionSpec`, `check_partition_range`, `partition_dir`).
   - Lagt til `.metadata` property på `FileSpec` for `__DOC.json`-filer (slik at både `HendelsePaths` og `BestandPaths` støtter metadatafiler via `.file(...).metadata`).
   - Gjort `product_dir` og `shared_dir` til offentlige metoder på `_ProductPaths` slik at eksterne prosjekter kan bygge videre (f.eks. med `PartitionSpec`).

---

## Neste steg (der vi slapp)

### 1. Liten typefiks i `product.py` (linje 79)
Endre `year: int` til `year: int | None = None` i `product_dir`:
```python
def product_dir(
    self,
    datatype: DataType,
    year: int | None = None,
    *,
    subfolder: str | None = None,
) -> UPath:
```

### 2. Erstatte `fagfunksjoner` i `file_specs.py` med ren `UPath.glob`
Fikser 3 bugs: lokale stier (`file:///...`), støtte for `__DOC.json` i `latest()`/`next()`/`get_version_number()`, og at `latest()` kaster `FileNotFoundError` når ingen versjoner finnes.

- Oppdater `_VERSION_RE`:
  ```python
  _VERSION_RE = re.compile(r"_v(\d+)(?:__DOC)?\.[^.]+$")
  ```
- Erstatt `latest()`, `next()`, `next_version_number()` og `_resolve()` i `FileSpec` (og fjern `latest_version_path`/`next_version_path`-importene):
  ```python
  def _versioned_files(self) -> list[tuple[int, UPath]]:
      if not self.directory.exists():
          return []
      version_suffix = "__DOC" if self.metadata_qualifier else ""
      pattern = re.compile(
          rf"{re.escape(self.stem)}_v(\d+){re.escape(version_suffix)}\.{re.escape(self.suffix)}"
      )
      return [
          (int(m[1]), p)
          for p in self.directory.glob(f"{self.stem}_v*{version_suffix}.{self.suffix}")
          if (m := pattern.fullmatch(p.name))
      ]

  def latest(self) -> UPath:
      """Filsti for høyest eksisterende `_v{n}`."""
      candidates = self._versioned_files()
      if not candidates:
          raise FileNotFoundError(
              f"Fant ingen versjonerte filer for {self.stem!r} i {self.directory}"
          )
      return max(candidates, key=lambda c: c[0])[1]

  def next_version_number(self) -> int:
      candidates = self._versioned_files()
      return max((v for v, _ in candidates), default=0) + 1

  def next(self) -> UPath:
      """Filsti for neste versjonsnummer: `_v{n}`."""
      return self.version(self.next_version_number())
  ```

### 3. Kvalitetssikring, docstrings og tester
- Oversette docstrings/feilmeldinger til engelsk (Google-format, i tråd med resten av repoet).
- Eksportere `paths` i toppnivå `src/ssb_befolkning_fagfunksjoner/__init__.py`.
- Kjøre `ruff` og `mypy`.
- Skrive enhetstester i `tests/paths/` for `FileSpec`, `HendelsePaths` og `BestandPaths`.
