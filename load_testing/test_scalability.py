"""Run the 1/2/4-replica Locust benchmark matrix against the local Compose stack."""

import argparse
import csv
from datetime import datetime, timezone
import os
from pathlib import Path
import threading
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "load_testing" / "results"


def wait_until_ready(base_url: str, timeout: int = 120) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urlopen(f"{base_url.rstrip('/')}/ready", timeout=3) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            time.sleep(2)
    raise TimeoutError(f"PolicyPulse did not become ready at {base_url}")


def sample_docker_stats(output_file: Path, stop_event: threading.Event, errors: list[Exception]) -> None:
    try:
        with output_file.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["timestamp_utc", "container", "cpu_percent", "memory_usage"])
            while not stop_event.is_set():
                result = subprocess.run(
                    [
                        "docker",
                        "stats",
                        "--no-stream",
                        "--format",
                        "{{.Name}},{{.CPUPerc}},{{.MemUsage}}",
                    ],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                timestamp = datetime.now(timezone.utc).isoformat()
                for line in result.stdout.splitlines():
                    name, cpu_percent, memory_usage = line.split(",", maxsplit=2)
                    writer.writerow([timestamp, name, cpu_percent, memory_usage])
                file.flush()
                stop_event.wait(1)
    except Exception as exc:
        errors.append(exc)


def run_matrix(replicas: list[int], user_counts: list[int], run_time: str, spawn_rate: int) -> None:
    base_url = os.getenv("LOCUST_HOST", "http://127.0.0.1:8000")
    RESULTS.mkdir(parents=True, exist_ok=True)

    for replica_count in replicas:
        subprocess.run(
            [
                "docker",
                "compose",
                "up",
                "-d",
                "--wait",
                "--no-deps",
                f"--scale=api-gateway={replica_count}",
                "api-gateway",
            ],
            cwd=ROOT,
            check=True,
        )
        wait_until_ready(base_url)

        for users in user_counts:
            prefix = RESULTS / f"replicas_{replica_count:02d}_users_{users:03d}"
            stop_event = threading.Event()
            sampler_errors: list[Exception] = []
            sampler = threading.Thread(
                target=sample_docker_stats,
                args=(prefix.with_name(f"{prefix.name}_resources.csv"), stop_event, sampler_errors),
                daemon=True,
            )
            sampler.start()
            try:
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "locust",
                        "-f",
                        str(ROOT / "load_testing" / "locustfile.py"),
                        "--headless",
                        "--host",
                        base_url,
                        "--users",
                        str(users),
                        "--spawn-rate",
                        str(min(spawn_rate, users)),
                        "--run-time",
                        run_time,
                        "--csv",
                        str(prefix),
                        "--html",
                        str(prefix.with_suffix(".html")),
                        "--only-summary",
                    ],
                    cwd=ROOT,
                    check=True,
                )
            finally:
                stop_event.set()
                sampler.join()
            if sampler_errors:
                raise RuntimeError(f"Docker resource sampling failed: {sampler_errors[0]}")

            stats_file = prefix.with_name(f"{prefix.name}_stats.csv")
            with stats_file.open(newline="", encoding="utf-8") as file:
                rows = csv.DictReader(file)
                total_failures = sum(int(row["Failure Count"]) for row in rows)
            if total_failures:
                # Failures under load are a result to report, not a reason to stop the matrix
                print(
                    f"[!] {total_failures} Locust requests failed for "
                    f"{replica_count} replicas and {users} users; see {stats_file}",
                    flush=True,
                )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicas", nargs="+", type=int, default=[1, 2, 4])
    parser.add_argument("--users", nargs="+", type=int, default=[1, 10, 25, 50, 100])
    parser.add_argument(
        "--run-time",
        default=os.getenv("LOCUST_RUN_TIME", "60s"),
        help="Duration of each scenario (default: LOCUST_RUN_TIME or 60s).",
    )
    parser.add_argument(
        "--spawn-rate",
        type=int,
        default=int(os.getenv("LOCUST_SPAWN_RATE", "10")),
    )
    args = parser.parse_args()
    if any(value < 1 for value in args.replicas + args.users) or args.spawn_rate < 1:
        parser.error("replica counts, user counts, and spawn rate must be positive")
    run_matrix(args.replicas, args.users, args.run_time, args.spawn_rate)


if __name__ == "__main__":
    main()
