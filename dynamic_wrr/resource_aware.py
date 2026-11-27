
# Resource-Aware worker selection using Dynamic WRR.
#
# Unlike Fixed WRR, each worker's weight is calculated based on
# its available CPU capacity.
# Workers approaching their memory limits are excluded.
# If resource measurements are unavailable, use Fixed WRR.

from threading import Lock
from resource_monitor import ResourceMonitor

# CPU limits in cores
capacity = {"worker1": 0.5, "worker2": 1.0, "worker3": 1.5}

# Minimum weight to prevent starvation
MIN_SPARE = 0.05

# Maximum allowed memory utilization (%)
MEMORY_THRESHOLD = 90.0

# Accumulated weights
scores = {"worker1": 0, "worker2": 0, "worker3": 0}

# Protect shared scores from concurrent requests
lock = Lock()

# Background resource monitor
monitor = None


def start_monitor(interval=5.0, csv_path=None):
    global monitor

    with lock:
        if monitor is None:
            monitor = ResourceMonitor(interval=interval, csv_path=csv_path)
            monitor.start()


def select_worker_resource_aware(healthy_workers):

    with lock:
        readings = monitor.latest_valid() if monitor is not None else {}

        # Check whether all healthy workers have valid readings
        valid_readings = all(
            worker in readings for worker in healthy_workers
        )

        eligible = []
        total_weight = 0

        for worker in capacity:

            # Exclude unhealthy workers
            if worker not in healthy_workers:
                scores[worker] = 0
                continue

            # Exclude workers with known high memory utilization
            if worker in readings:
                if readings[worker]["memory_utilization"] >= MEMORY_THRESHOLD:
                    scores[worker] = 0
                    continue

            if valid_readings:
                # Dynamic weight based on available CPU capacity
                weight = max(
                    capacity[worker] - readings[worker]["cpu_cores"],
                    MIN_SPARE
                )
            else:
                # Fall back to Fixed WRR
                weight = capacity[worker]

            eligible.append(worker)
            scores[worker] += weight
            total_weight += weight

        # No eligible workers
        if not eligible:
            return None

        # Select the worker with the highest accumulated score
        selected = max(eligible, key=scores.get)

        # Subtract the total weight from the selected worker
        scores[selected] -= total_weight

        return selected
