import resource_aware as ra

# Number of simulated requests per test
NUM_REQUESTS = 60


# Simulate the readings returned by the resource monitor
class MockMonitor:
    def __init__(self, readings):
        self.readings = readings

    def latest_valid(self):
        return self.readings


# Create resource measurements for a worker
def create_reading(worker, cpu_cores=0, memory=10):
    return {
        "cpu_capacity": ra.capacity[worker],
        "cpu_cores": cpu_cores,
        "memory_utilization": memory
    }


# Run one test and display the request distribution
def run_test(title, readings, healthy_workers, expected):
    # Reset the scores before each independent test
    for worker in ra.capacity:
        ra.scores[worker] = 0

    ra.monitor = MockMonitor(readings)
    counts = {worker: 0 for worker in ra.capacity}

    for _ in range(NUM_REQUESTS):
        selected = ra.select_worker_resource_aware(healthy_workers)
        if selected is not None:
            counts[selected] += 1

    print("\n" + title)
    for worker in counts:
        print(f"{worker}: {counts[worker]} requests "
              f"({counts[worker] / NUM_REQUESTS * 100:.1f}%)")

    # Allow one request of rounding difference for nonzero targets
    passed = all(
        counts[worker] == 0 if expected[worker] == 0
        else abs(counts[worker] - expected[worker]) <= 1
        for worker in counts
    ) and sum(counts.values()) == NUM_REQUESTS

    print("PASS" if passed else "FAIL")
    return passed


def main():
    healthy = list(ra.capacity)
    idle = {worker: create_reading(worker) for worker in healthy}

    results = []

    results.append(run_test(
        "Test 1: All workers idle", idle, healthy,
        {"worker1": 10, "worker2": 20, "worker3": 30}
    ))

    readings = idle.copy()
    readings["worker1"] = create_reading("worker1", cpu_cores=0.45)
    results.append(run_test(
        "Test 2: Worker1 busy", readings, healthy,
        {"worker1": 60 * 0.05 / 2.55,
         "worker2": 60 * 1.0 / 2.55,
         "worker3": 60 * 1.5 / 2.55}
    ))

    readings = idle.copy()
    readings["worker3"] = create_reading("worker3", cpu_cores=1.45)
    results.append(run_test(
        "Test 3: Worker3 busy", readings, healthy,
        {"worker1": 60 * 0.5 / 1.55,
         "worker2": 60 * 1.0 / 1.55,
         "worker3": 60 * 0.05 / 1.55}
    ))

    results.append(run_test(
        "Test 4: Worker2 unhealthy", idle, ["worker1", "worker3"],
        {"worker1": 15, "worker2": 0, "worker3": 45}
    ))

    readings = idle.copy()
    readings["worker2"] = create_reading("worker2", memory=95)
    results.append(run_test(
        "Test 5: Worker2 high memory utilization", readings, healthy,
        {"worker1": 15, "worker2": 0, "worker3": 45}
    ))

    readings = idle.copy()
    readings["worker1"] = create_reading("worker1", cpu_cores=0.45)
    del readings["worker2"]
    results.append(run_test(
        "Test 6: Missing valid measurements", readings, healthy,
        {"worker1": 10, "worker2": 20, "worker3": 30}
    ))

    print(f"\nPassed {sum(results)}/{len(results)} tests")
    return all(results)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
