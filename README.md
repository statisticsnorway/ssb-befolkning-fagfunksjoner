# Befolkning Fagfunksjoner

[![PyPI](https://img.shields.io/pypi/v/ssb-befolkning-fagfunksjoner.svg)][pypi status]
[![Status](https://img.shields.io/pypi/status/ssb-befolkning-fagfunksjoner.svg)][pypi status]
[![Python Version](https://img.shields.io/pypi/pyversions/ssb-befolkning-fagfunksjoner)][pypi status]
[![License](https://img.shields.io/pypi/l/ssb-befolkning-fagfunksjoner)][license]

[![Documentation](https://github.com/statisticsnorway/ssb-befolkning-fagfunksjoner/actions/workflows/docs.yml/badge.svg)][documentation]
[![Tests](https://github.com/statisticsnorway/ssb-befolkning-fagfunksjoner/actions/workflows/tests.yml/badge.svg)][tests]
[![Coverage](https://sonarcloud.io/api/project_badges/measure?project=statisticsnorway_ssb-befolkning-fagfunksjoner&metric=coverage)][sonarcov]
[![Quality Gate Status](https://sonarcloud.io/api/project_badges/measure?project=statisticsnorway_ssb-befolkning-fagfunksjoner&metric=alert_status)][sonarquality]

[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white)][pre-commit]
[![Black](https://img.shields.io/badge/code%20style-black-000000.svg)][black]
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Poetry](https://img.shields.io/endpoint?url=https://python-poetry.org/badge/v0.json)][poetry]

[pypi status]: https://pypi.org/project/ssb-befolkning-fagfunksjoner/
[documentation]: https://statisticsnorway.github.io/ssb-befolkning-fagfunksjoner
[tests]: https://github.com/statisticsnorway/ssb-befolkning-fagfunksjoner/actions?workflow=Tests
[sonarcov]: https://sonarcloud.io/summary/overall?id=statisticsnorway_ssb-befolkning-fagfunksjoner
[sonarquality]: https://sonarcloud.io/summary/overall?id=statisticsnorway_ssb-befolkning-fagfunksjoner
[pre-commit]: https://github.com/pre-commit/pre-commit
[black]: https://github.com/psf/black
[poetry]: https://python-poetry.org/

Collection of Python utilities for statistics production in the Division for Population Statistics at [Statistics Norway].

## Installation

Install the library with Poetry:

```bash
poetry add ssb-befolkning-fagfunksjoner
```

For SAS session support (requires Java and a SAS installation), include the `sas` extra:

```bash
poetry add ssb-befolkning-fagfunksjoner -E sas
```

## Module Overview

| Submodule | Key Exports | Description |
| :--- | :--- | :--- |
| **`paths`** | `HendelsePaths`, `BestandPaths`, `FileSpec`, `PathSettings` | Standardized Dapla bucket paths and file versioning (`_v{n}`, timestamps, `__DOC.json`). |
| **`date_tools`** | `EventParams`, `validate_reference_date`, `get_last_day_of_month` | Period validation, Dapla period labels, calendar windows, and SQL query parameters. |
| **`klass_tools`** | `update_komm_nr`, `validate_komm_nr`, `map_to_country_codes`, `aggregate_codes` | KLASS integrations for municipality changes, country codes, and regional aggregations. |
| **`variables`** | `alderu`, `alderh`, `status`, `sfp_status` | Standard population age and labour-market status variables. |
| **`demographics`** | `foedselsrate`, `samlet_fruktbarhet`, `order_country_codes` | Fertility rates, duplicate checks (`dublettsjekk`), and row comparisons (`sml_rader`). |
| **`io`** | `read_csv_case_indep_pl`, `read_csv_case_indep_pd` | Case-insensitive CSV readers for Polars and Pandas. |
| **`logs`** | `config_logging`, `FregLogger` | Console and file logging with run-context headers. |
| **`sas`** | `ManagedSASsession`, `set_sas_password` | Context-managed SAS sessions (requires `[sas]` extra). |

---

## Usage Examples

### 1. Event Periods and File Paths (`date_tools` & `paths`)

Combine `EventParams` and `HendelsePaths` (or `BestandPaths` for stock data) to resolve versioned and timestamped files in Dapla buckets:

```python
from ssb_befolkning_fagfunksjoner.date_tools import EventParams
from ssb_befolkning_fagfunksjoner.paths import BestandPaths, HendelsePaths

# 1. Define period (omit arguments to prompt interactively in the terminal)
params = EventParams(year=2024, period_type="quarter", period_number=2)
params.period_label        # '2024-Q2'
params.window              # (datetime.date(2024, 4, 1), datetime.date(2024, 6, 30))
params.to_query_params()   # {'start_date': ..., 'end_date': ..., 'etterslep_start': ..., 'etterslep_end': ...}

# 2. Resolve event paths (or use HendelsePaths.from_config("doede", settings))
paths = HendelsePaths(
    shortname="doede",
    product_bucket="gs://ssb-befolkning-data-produkt-prod",
    shared_bucket_template="gs://ssb-{bucket_name}-data-delt-prod",
)

# Read latest timestamped raw extract: .../doede/inndata/2024/freg-doede_p2024-Q2_<YYYYMMDD_HHMMSS>.parquet
in_path = paths.file("inndata", params.period_label, prefix="freg").latest_timestamp()

# Write output, metadata (__DOC.json), and log with matching version number
out_spec = paths.file("klargjorte-data", params.period_label)
n = out_spec.next_version_number()
write_path = out_spec.for_write(n)                                  # .../doede_p2024-Q2_v1.parquet
doc_path = out_spec.metadata.for_write(n)                           # .../doede_p2024-Q2_v1__DOC.json
log_path = paths.file("logg", params.period_label).for_write(n)     # .../doede_p2024-Q2_v1.log

# Population stock paths use a reference date instead of a period label
stock_paths = BestandPaths("befolkning", "gs://ssb-befolkning-data-produkt-prod")
latest_stock = stock_paths.file("utdata", "2024-01-01").latest()
```

### 2. KLASS Municipality and Country Mapping (`klass_tools`)

Update and validate historical municipality codes (`komm_nr`) or convert ISO alpha-3 country codes to SSB 3-digit codes:

```python
from ssb_befolkning_fagfunksjoner.klass_tools import (
    map_to_country_codes,
    update_komm_nr,
    validate_komm_nr,
)

# Update municipality codes to the 2024 classification (validates by default)
df["komm_nr"] = update_komm_nr(df["komm_nr"], year=2024)
validate_komm_nr(df["komm_nr"], year=2024)

# Convert ISO alpha-3 codes (e.g. "NOR", "SWE") to SSB 3-digit country codes
df["landkode"] = map_to_country_codes(df["statsborgerskap"])
```

### 3. Demographic Variables, IO, and Logging (`variables`, `io` & `logs`)

```python
from ssb_befolkning_fagfunksjoner.io import read_csv_case_indep_pd
from ssb_befolkning_fagfunksjoner.logs import config_logging
from ssb_befolkning_fagfunksjoner.variables import alderh, alderu

# Configure console and file logging with metadata header
config_logging(logfile=log_path, context={"period": params.period_label})

# Load CSV with case-insensitive column matching
df = read_csv_case_indep_pd(
    "raw_extract.csv",
    cols=["fnr", "foedselsdato", "hendelsesdato"],
    sep=";",
)

# Compute completed age at event date (alderh) and age at end of year (alderu)
df["alderh"] = alderh(df["foedselsdato"], df["hendelsesdato"])
df["alderu"] = alderu(df["foedselsdato"], year=2024)
```

## Contributing

Contributions are very welcome.
To learn more, see the [Contributor Guide].

## License

Distributed under the terms of the [MIT license][license],
_Befolkning Fagfunksjoner_ is free and open source software.

## Issues

If you encounter any problems,
please [file an issue] along with a detailed description.

## Credits

This project was generated from [Statistics Norway]'s [SSB PyPI Template].

[statistics norway]: https://www.ssb.no/en
[pypi]: https://pypi.org/
[ssb pypi template]: https://github.com/statisticsnorway/ssb-pypitemplate
[file an issue]: https://github.com/statisticsnorway/ssb-befolkning-fagfunksjoner/issues
[pip]: https://pip.pypa.io/

<!-- github-only -->

[license]: https://github.com/statisticsnorway/ssb-befolkning-fagfunksjoner/blob/main/LICENSE
[contributor guide]: https://github.com/statisticsnorway/ssb-befolkning-fagfunksjoner/blob/main/CONTRIBUTING.md
[reference guide]: https://statisticsnorway.github.io/ssb-befolkning-fagfunksjoner/reference.html
