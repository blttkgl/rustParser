#!/usr/bin/env python3
"""Export and plot OpenFOAM solver residuals."""

import argparse
import csv
import math
import re
import sys
from pathlib import Path


def number(text, description, line_number):
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", text):
        raise ValueError(f"line {line_number}: invalid {description}: {text!r}")
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(f"line {line_number}: invalid {description}: {text!r}") from exc
    if not math.isfinite(value):
        raise ValueError(f"line {line_number}: non-finite {description}: {text!r}")
    return value


def parse_log(path):
    records = []
    time = None
    with path.open(encoding="utf-8") as log:
        for line_number, line in enumerate(log, 1):
            line = line.strip()
            if line.startswith("Time ="):
                time = line.removeprefix("Time =").strip().removesuffix("s").strip()
                number(time, "time", line_number)
            elif "Solving for " in line and time is not None:
                try:
                    field, rest = line.split("Solving for ", 1)[1].split(",", 1)
                    initial, rest = rest.split("Initial residual =", 1)[1].split(",", 1)
                    final = rest.split("Final residual =", 1)[1].split(",", 1)[0]
                except (ValueError, IndexError) as exc:
                    raise ValueError(f"line {line_number}: malformed solver residual") from exc
                field, initial, final = field.strip(), initial.strip(), final.strip()
                if not field:
                    raise ValueError(f"line {line_number}: empty field name")
                if number(initial, "initial residual", line_number) < 0 or number(
                    final, "final residual", line_number
                ) < 0:
                    raise ValueError(f"line {line_number}: negative residual")
                records.append((time, field, initial, final))
    if not records:
        raise ValueError("no solver residuals found after a Time = line")
    return records


def export_csv(records, output):
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("time", "field", "initial_residual", "final_residual"))
    writer.writerows(records)


def plot(records, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fields = sorted({record[1] for record in records})
    fig, ax = plt.subplots()
    for field in fields:
        points = [(float(t), float(initial)) for t, name, initial, _ in records
                  if name == field and float(initial) > 0]
        if points:
            ax.plot(*zip(*points), label=field, marker=".", markersize=3)
    if not ax.lines:
        plt.close(fig)
        raise ValueError("no positive initial residuals to plot on a logarithmic scale")
    ax.set_yscale("log")
    ax.set_xlabel("Simulation time")
    ax.set_ylabel("Initial residual")
    ax.set_title("OpenFOAM solver residuals")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output, format="svg")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("csv", "plot"))
    parser.add_argument("log", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="SVG output (required for plot)")
    args = parser.parse_args()
    if (args.command == "plot") != (args.output is not None):
        parser.error("--output is required for plot and not supported for csv")
    try:
        records = parse_log(args.log)
        if args.command == "csv":
            export_csv(records, sys.stdout)
        else:
            if args.output.exists():
                raise ValueError(f"output already exists: {args.output}")
            plot(records, args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
