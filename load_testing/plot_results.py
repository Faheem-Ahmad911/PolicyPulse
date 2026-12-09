"""Summarise the Locust matrix in load_testing/results/ and draw comparison graphs.

Reads the files written by test_scalability.py:
  replicas_RR_users_UUU_stats.csv      (Locust; the "Aggregated" row is used)
  replicas_RR_users_UUU_resources.csv  (docker stats samples, 1 per second)

Writes to the same folder:
  summary.csv, summary.md
  throughput.png, latency_avg.png, latency_p95.png, error_rate.png,
  cpu.png, memory.png

Usage:  python load_testing/plot_results.py [--results DIR] [--title-suffix TEXT]
"""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
NAME = re.compile(r"replicas_(\d+)_users_(\d+)_stats\.csv$")
GATEWAY = re.compile(r"api-gateway", re.IGNORECASE)
UNITS = {"b": 1 / 2**20, "kib": 1 / 1024, "kb": 1 / 1024, "mib": 1, "mb": 1, "gib": 1024, "gb": 1024}


def mebibytes(value: str) -> float:
    """'190.5MiB / 7.6GiB' -> 190.5 (the usage part, in MiB)."""
    match = re.match(r"\s*([\d.]+)\s*([a-zA-Z]+)", value.split("/")[0])
    if not match:
        return 0.0
    return float(match.group(1)) * UNITS.get(match.group(2).lower(), 1)


def read_stats(path: Path) -> dict:
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    row = next((r for r in rows if r.get("Name") == "Aggregated"), rows[-1])
    requests = int(row["Request Count"])
    failures = int(row["Failure Count"])
    return {
        "requests": requests,
        "failures": failures,
        "error_rate_pct": 100 * failures / requests if requests else 0.0,
        "rps": float(row["Requests/s"]),
        "avg_ms": float(row["Average Response Time"]),
        "p50_ms": float(row["50%"]),
        "p95_ms": float(row["95%"]),
        "p99_ms": float(row["99%"]),
    }


def read_resources(path: Path) -> dict:
    """Peak and mean of the summed CPU %/memory of all api-gateway containers per sample."""
    if not path.exists():
        return {"cpu_peak_pct": None, "cpu_mean_pct": None, "mem_peak_mib": None, "mem_mean_mib": None}
    cpu: dict[str, float] = defaultdict(float)
    mem: dict[str, float] = defaultdict(float)
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if not GATEWAY.search(row["container"]):
                continue
            stamp = row["timestamp_utc"]
            cpu[stamp] += float(row["cpu_percent"].rstrip("%") or 0)
            mem[stamp] += mebibytes(row["memory_usage"])
    if not cpu:
        return {"cpu_peak_pct": None, "cpu_mean_pct": None, "mem_peak_mib": None, "mem_mean_mib": None}
    return {
        "cpu_peak_pct": max(cpu.values()),
        "cpu_mean_pct": sum(cpu.values()) / len(cpu),
        "mem_peak_mib": max(mem.values()),
        "mem_mean_mib": sum(mem.values()) / len(mem),
    }


def collect(results: Path) -> list[dict]:
    rows = []
    for stats in sorted(results.glob("replicas_*_users_*_stats.csv")):
        match = NAME.search(stats.name)
        if not match:
            continue
        replicas, users = int(match.group(1)), int(match.group(2))
        resources = stats.with_name(stats.name.replace("_stats.csv", "_resources.csv"))
        rows.append({"replicas": replicas, "users": users, **read_stats(stats), **read_resources(resources)})
    return sorted(rows, key=lambda r: (r["replicas"], r["users"]))


def fmt(value, digits=1) -> str:
    return "—" if value is None else f"{value:,.{digits}f}"


def write_tables(rows: list[dict], results: Path) -> None:
    fields = list(rows[0].keys())
    with (results / "summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "| Replicas | Users | Requests | Req/s | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) | Errors | "
        "Gateway CPU peak (%) | Gateway memory peak (MiB) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['replicas']} | {r['users']} | {r['requests']:,} | {fmt(r['rps'])} | {fmt(r['avg_ms'], 0)} | "
            f"{fmt(r['p50_ms'], 0)} | {fmt(r['p95_ms'], 0)} | {fmt(r['p99_ms'], 0)} | "
            f"{r['failures']} ({fmt(r['error_rate_pct'], 2)}%) | {fmt(r['cpu_peak_pct'])} | {fmt(r['mem_peak_mib'], 0)} |"
        )
    (results / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot(rows: list[dict], results: Path, key: str, ylabel: str, title: str, filename: str) -> None:
    by_replicas: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        if r[key] is not None:
            by_replicas[r["replicas"]].append(r)
    if not by_replicas:
        return
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    for replicas, series in sorted(by_replicas.items()):
        series.sort(key=lambda r: r["users"])
        label = f"{replicas} replica" + ("s" if replicas != 1 else "")
        ax.plot([r["users"] for r in series], [r[key] for r in series], marker="o", linewidth=2, label=label)
    ax.set_xlabel("Concurrent users")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.set_xticks(sorted({r["users"] for r in rows}))
    ax.grid(True, alpha=0.3)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(results / filename)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--title-suffix", default="(mock LLM)", help="Appended to every graph title.")
    args = parser.parse_args()

    rows = collect(args.results)
    if not rows:
        raise SystemExit(f"No replicas_*_users_*_stats.csv files in {args.results}; run test_scalability.py first.")
    write_tables(rows, args.results)
    suffix = f" {args.title_suffix}".rstrip()
    charts = [
        ("rps", "Requests per second", "Throughput", "throughput.png"),
        ("avg_ms", "Milliseconds", "Average latency", "latency_avg.png"),
        ("p95_ms", "Milliseconds", "P95 latency", "latency_p95.png"),
        ("error_rate_pct", "% of requests", "Error rate", "error_rate.png"),
        ("cpu_peak_pct", "Sum of gateway CPU % (peak)", "API gateway CPU", "cpu.png"),
        ("mem_peak_mib", "Sum of gateway memory, MiB (peak)", "API gateway memory", "memory.png"),
    ]
    for key, ylabel, title, filename in charts:
        plot(rows, args.results, key, ylabel, f"{title} vs. concurrent users{suffix}", filename)
    print(f"Summarised {len(rows)} runs -> {args.results / 'summary.md'} and 6 graphs")


if __name__ == "__main__":
    main()
