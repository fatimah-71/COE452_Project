from resource_monitor import ResourceMonitor
import time

# Start background monitoring
monitor = ResourceMonitor(interval=5)
monitor.start()

try:
    while True:
        usage = monitor.latest_valid()

        print("\nAvailable workers with valid measurements:")

        for name, metrics in usage.items():
            print(
                f"{name}: "
                f"CPU {metrics['relative_utilization']:.2f}%, "
                f"Memory {metrics['memory_utilization']:.2f}%"
            )

        time.sleep(5)

except KeyboardInterrupt:
    pass

finally:
    monitor.stop()