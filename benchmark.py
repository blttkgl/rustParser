#!/usr/bin/env python3
"""Compare CSV parsing, including process startup and output collection."""

import argparse
import statistics
import subprocess
import sys
import time
from pathlib import Path


def run(command):
    start = time.perf_counter()
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE)
    return time.perf_counter() - start, result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("rust_binary", type=Path)
    parser.add_argument("--runs", type=int, default=10)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    python = [sys.executable, str(Path(__file__).with_name("openfoam_log.py")), "csv", str(args.log)]
    rust = [str(args.rust_binary.resolve()), "csv", str(args.log)]
    _, expected = run(python)
    _, actual = run(rust)
    if expected != actual:
        parser.exit(1, "error: Python and Rust CSV outputs differ; benchmark aborted\n")
    timings = {"Python": [], "Rust": []}
    for i in range(args.runs):
        commands = [("Python", python), ("Rust", rust)]
        if i % 2:
            commands.reverse()
        for name, command in commands:
            elapsed, output = run(command)
            if output != expected:
                parser.exit(1, f"error: {name} CSV output changed; benchmark aborted\n")
            timings[name].append(elapsed)
    py = statistics.median(timings["Python"])
    rs = statistics.median(timings["Rust"])
    print(f"Median over {args.runs} runs (startup + parse + CSV output):")
    print(f"Python: {py:.6f} s")
    print(f"Rust:   {rs:.6f} s")
    print(f"Python / Rust: {py / rs:.2f}x")


if __name__ == "__main__":
    main()
