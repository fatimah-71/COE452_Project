"""
Resource monitor for the worker containers.

CPU usage is measured from the container's cumulative CPU counter: each reading
is (CPU time used since the previous reading) / (real time since the previous
reading), so nothing that happens between two readings is missed.

Two ways to use it:

1. Command line (logs to a CSV so results can be lined up with Locust runs):
       sudo python3 resource_monitor.py --interval 5 --csv resource_log.csv
       sudo python3 resource_monitor.py --once --interval 3

2. Import it from the load balancer:
       from resource_monitor import ResourceMonitor
       monitor = ResourceMonitor(interval=2)
       monitor.start()
       usage = monitor.latest_valid()   # {"worker1": {...}, ...}
"""

import argparse
import csv
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import docker
import requests

# List of application servers
workers = ["worker1", "worker2", "worker3"]

# A reading is valid only if the real time between two samples is within this
# fraction of the requested interval. A frozen VM makes the gap much longer.
TOLERANCE = 0.25

CSV_FIELDS = [
    "timestamp", "worker", "available", "valid", "window_s",
    "cpu_capacity", "cpu_cores", "cpu_utilization", "relative_utilization",
    "throttled_periods", "memory_usage_mib", "memory_utilization",
]

_client = None


def get_client():
    # Connect to Docker Engine the first time it is needed
    global _client
    if _client is None:
        _client = docker.from_env()
    return _client


def get_workers():
    containers = {}

    for worker in workers:
        try:
            containers[worker] = get_client().containers.get(worker)

        except docker.errors.NotFound:
            print(f"{worker} not found")

    return containers


def get_resource_limits(container):
    config = container.attrs["HostConfig"]

    # Retrieve CPU capacity
    cpu_capacity = config["NanoCpus"] / 1_000_000_000

    # Retrieve memory capacity in bytes
    memory_capacity = config["Memory"]

    return {
        "cpu_capacity": cpu_capacity,
        "memory_capacity": memory_capacity
    }


def get_resource_stats(container):
    stats = container.stats(stream=False)

    return {
        "read": stats["read"],
        "cpu_stats": stats["cpu_stats"],
        "memory_stats": stats["memory_stats"]
    }


def parse_docker_time(text):
    # Docker timestamps have nanoseconds, Python only keeps microseconds
    match = re.match(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(\.\d+)?Z$", text)

    if match is None:
        raise ValueError(f"Unexpected timestamp: {text}")

    base, fraction = match.groups()
    fraction = (fraction or ".0")[:7]

    return datetime.strptime(
        base + fraction, "%Y-%m-%dT%H:%M:%S.%f"
    ).replace(tzinfo=timezone.utc)


def make_baseline(container_id, stats):
    # The counters needed to compute usage at the next sample
    cpu = stats["cpu_stats"]

    return {
        "id": container_id,
        "time": parse_docker_time(stats["read"]),
        "usage_ns": cpu["cpu_usage"]["total_usage"],
        "throttled": cpu.get("throttling_data", {}).get("throttled_periods", 0)
    }


def calculate_cpu_usage(previous, current, cpu_capacity):
    # Real time between the two samples, in nanoseconds
    elapsed_ns = (current["time"] - previous["time"]).total_seconds() * 1e9

    # CPU time used by the container between the two samples
    cpu_delta = current["usage_ns"] - previous["usage_ns"]

    # Check measurement validity
    if elapsed_ns <= 0 or cpu_delta < 0 or cpu_capacity <= 0:
        return None

    # Calculate CPU consumption
    cpu_cores = cpu_delta / elapsed_ns

    # Calculate CPU utilization
    cpu_utilization = cpu_cores * 100

    # Calculate utilization relative to assigned capacity
    relative_utilization = (cpu_cores / cpu_capacity) * 100

    return {
        "cpu_cores": cpu_cores,
        "cpu_utilization": cpu_utilization,
        "relative_utilization": relative_utilization,
        "throttled_periods": current["throttled"] - previous["throttled"]
    }


def calculate_memory_usage(stats, memory_capacity):
    memory = stats["memory_stats"]

    # Check measurement validity
    if memory_capacity <= 0:
        return None

    # Current memory usage in bytes, minus reclaimable page cache
    # (the same way "docker stats" does it; cgroup v2 / v1 key names)
    details = memory.get("stats", {})
    cache = details.get("inactive_file", details.get("total_inactive_file", 0))
    memory_usage = max(memory["usage"] - cache, 0)

    # Calculate memory utilization
    memory_utilization = (memory_usage / memory_capacity) * 100

    return {
        "memory_usage": memory_usage,
        "memory_utilization": memory_utilization
    }


def sample_worker(name, previous, interval):
    """
    One reading for one worker, compared with its previous baseline.
    Returns (row, new_baseline). Never raises.
    """
    row = {field: None for field in CSV_FIELDS}
    row["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    row["worker"] = name
    row["available"] = False
    row["valid"] = False

    try:
        # Fetch the container again so a stopped or restarted worker is seen
        container = get_client().containers.get(name)

        if container.status != "running":
            return row, None

        limits = get_resource_limits(container)
        stats = get_resource_stats(container)
        current = make_baseline(container.id, stats)

    except (
        docker.errors.DockerException,
        requests.exceptions.RequestException,
        KeyError,
        ValueError,
    ):
        return row, None

    row["available"] = True
    row["cpu_capacity"] = limits["cpu_capacity"]

    memory = calculate_memory_usage(stats, limits["memory_capacity"])
    cpu = None
    window = None

    # The first sample (or the first after a restart) only sets the baseline
    if previous is not None and previous["id"] == current["id"]:
        window = (current["time"] - previous["time"]).total_seconds()
        cpu = calculate_cpu_usage(previous, current, limits["cpu_capacity"])

    if window is not None:
        row["window_s"] = round(window, 3)

    if cpu is not None:
        row["cpu_cores"] = round(cpu["cpu_cores"], 4)
        row["cpu_utilization"] = round(cpu["cpu_utilization"], 2)
        row["relative_utilization"] = round(cpu["relative_utilization"], 2)
        row["throttled_periods"] = cpu["throttled_periods"]

    if memory is not None:
        row["memory_usage_mib"] = round(memory["memory_usage"] / 1024**2, 2)
        row["memory_utilization"] = round(memory["memory_utilization"], 2)

    # A sample is valid only if both values exist and the gap is normal
    row["valid"] = (
        cpu is not None
        and memory is not None
        and interval * (1 - TOLERANCE) <= window
        <= interval * (1 + TOLERANCE)
        and cpu["cpu_cores"] <= limits["cpu_capacity"] * 1.10
        and not (
            cpu["relative_utilization"] < 1
            and cpu["throttled_periods"] > 0
        )
    )

    return row, current


def sample_all(baselines, interval):
    """Sample every worker in parallel and update `baselines` in place."""
    with ThreadPoolExecutor(max_workers=len(workers)) as pool:
        results = list(pool.map(
            lambda name: sample_worker(name, baselines.get(name), interval),
            workers
        ))

    rows = []

    for name, (row, baseline) in zip(workers, results):
        rows.append(row)

        if baseline is None:
            baselines.pop(name, None)
        else:
            baselines[name] = baseline

    return rows


class ResourceMonitor:
    """Samples all workers every `interval` seconds in a background thread."""

    def __init__(self, interval=5.0, csv_path=None, verbose=False):
        self.interval = interval
        self.csv_path = csv_path
        self.verbose = verbose
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._baselines = {}
        self._valid = {}  # worker -> (row, time.monotonic())

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

        if self._thread is not None:
            self._thread.join()

    def latest_valid(self, max_age=None):
        """
        Newest valid reading per available worker. Readings older than max_age
        seconds are dropped (default: three sampling intervals).
        """
        if max_age is None:
            max_age = self.interval * 3

        now = time.monotonic()

        with self._lock:
            return {
                name: row
                for name, (row, taken) in self._valid.items()
                if now - taken <= max_age
            }

    def _run(self):
        while not self._stop.is_set():
            started = time.monotonic()
            rows = sample_all(self._baselines, self.interval)

            with self._lock:
                for row in rows:
                    if not row["available"]:
                        # Stopped or missing worker: forget its old reading
                        self._valid.pop(row["worker"], None)
                    elif row["valid"]:
                        self._valid[row["worker"]] = (row, time.monotonic())

            if self.csv_path:
                self._write_csv(rows)

            if self.verbose:
                print_rows(rows)

            # Keep a steady period even though sampling takes a while
            remaining = self.interval - (time.monotonic() - started)
            self._stop.wait(max(remaining, 0))

    def _write_csv(self, rows):
        new_file = (
            not os.path.exists(self.csv_path)
            or os.path.getsize(self.csv_path) == 0
        )

        with open(self.csv_path, "a", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)

            if new_file:
                writer.writeheader()

            writer.writerows(rows)


def print_rows(rows):
    for row in rows:
        stamp = row["timestamp"][11:19]

        if not row["available"]:
            print(f"{stamp} {row['worker']}: DOWN")
            continue

        if row["window_s"] is None:
            print(f"{stamp} {row['worker']}: first sample (baseline only)")
            continue

        status = "OK" if row["valid"] else "INVALID"

        if row["cpu_cores"] is None or row["memory_usage_mib"] is None:
            print(f"{stamp} {row['worker']}: no data  {status}")
            continue

        print(
            f"{stamp} {row['worker']}: "
            f"CPU {row['cpu_cores']:.3f}/{row['cpu_capacity']:.2f} cores "
            f"({row['relative_utilization']:.1f}% of limit), "
            f"throttled {row['throttled_periods']}, "
            f"mem {row['memory_usage_mib']:.1f} MiB "
            f"({row['memory_utilization']:.1f}%)  {status}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Worker resource monitor")
    parser.add_argument("--interval", type=float, default=5.0,
                        help="seconds between samples (default 5)")
    parser.add_argument("--csv", default="resource_log.csv",
                        help="CSV file to append to (default resource_log.csv)")
    parser.add_argument("--duration", type=float, default=0,
                        help="stop after this many seconds (default: until Ctrl+C)")
    parser.add_argument("--once", action="store_true",
                        help="measure over one interval, print, and exit (no CSV)")
    args = parser.parse_args()

    if args.once:
        baselines = {}
        sample_all(baselines, args.interval)   # sets the baselines
        time.sleep(max(args.interval - 1, 0))  # the stats call itself takes ~1 s
        print_rows(sample_all(baselines, args.interval))

    else:
        monitor = ResourceMonitor(args.interval, args.csv, verbose=True)
        monitor.start()
        deadline = time.monotonic() + args.duration if args.duration else None

        try:
            while deadline is None or time.monotonic() < deadline:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            monitor.stop()
            print(f"Log saved to {args.csv}")
