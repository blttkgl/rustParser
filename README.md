# OpenFOAM residual plots

Two command-line implementations extract solver residuals from OpenFOAM logs,
export CSV, and plot initial residuals as SVG. Python uses matplotlib; Rust
uses plotters. The plot styles differ, but both use the same solver records.

The parser recognizes `Time = ...` lines (with an optional `s` suffix) and
`Solving for ..., Initial residual = ..., Final residual = ...` lines. It
associates each solve with the latest time and retains **every** iteration,
including multiple solves of the same field at the same time. Solves before
the first time are ignored. It does not interpret other OpenFOAM diagnostics,
detect solver success, or combine restarted runs. Zero initial residuals remain
in the CSV but are omitted from logarithmic plots. Malformed recognized records
and logs without residuals produce an error.

## Installation on Ubuntu 24.04

Install the system prerequisites, including the font libraries used by the
Rust plotter:

```sh
sudo apt update
sudo apt install build-essential curl pkg-config libfontconfig1-dev python3
```

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Rust via rustup](https://www.rust-lang.org/tools/install) for your user:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
```

Open a new terminal, or load the paths in the current shell:

```sh
export PATH="$HOME/.local/bin:$PATH"
source "$HOME/.cargo/env"
```

From the project directory, create the Python environment and build Rust:

```sh
uv sync --python 3.12
cargo build --release
```

## Python

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer:

```sh
uv sync
uv run python openfoam_log.py csv tests/sample.log > residuals.csv
uv run python openfoam_log.py plot tests/sample.log -o residuals.svg
uv run python -m unittest discover -s tests -v
```

Replace `tests/sample.log` with the path to your own log. Plot output must not
already exist. CSV is written to standard output: take care not to redirect
it to your input log, since the shell truncates the destination before starting
the program.

## Rust

With Rust and Cargo installed:

```sh
cargo test
cargo build --release
./target/release/openfoam-log-plot csv tests/sample.log > residuals-rust.csv
./target/release/openfoam-log-plot plot tests/sample.log -o residuals-rust.svg
```

The Rust plot uses system fonts through plotters. On LUMI, see the
[user-installable Rust module](https://lumi-supercomputer.github.io/LUMI-EasyBuild-docs/r/Rust/#user-documentation)
if Rust is not already available.

## Benchmark

Build the release binary first, then run:

```sh
uv run python benchmark.py tests/sample.log ./target/release/openfoam-log-plot --runs 10
```

Use a representative log for meaningful measurements. The script warms up
both commands, verifies their CSV output is byte-for-byte identical, alternates
their execution order, and reports median elapsed wall times and their ratio.
It measures process startup, reading, parsing, CSV serialization and output
collection, **not** plotting or compilation. Results depend on hardware,
filesystem caching, log size, and other system load; they are not a general
language comparison.

## Before publishing

Logs can contain hostnames, usernames, filesystem paths and case details.
The supplied local `log.*` files are ignored by Git; review any files and
outputs you choose to publish. The small `tests/sample.log` is synthetic.
# rustParser
