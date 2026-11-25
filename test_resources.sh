#!/bin/bash

# Exit the script if a command fails
set -e

# Note: uncomment the below lines if stress is not installed
# Install stress in all three containers
# for worker in worker1 worker2 worker3
# do
#     docker exec -u root "$worker" apt-get update
#     docker exec -u root "$worker" apt-get install -y stress
# done

# Test CPU limitations for each worker
for worker in worker1 worker2 worker3
do
    echo "Testing CPU limitation for $worker"

    # Display configured CPU limit
    docker exec "$worker" cat /sys/fs/cgroup/cpu.max

    # Generate CPU-intensive workload
    docker exec "$worker" stress --cpu 2 --timeout 30s

    echo "--------------------------------"
done

# Test memory limitations for each worker
for i in 1 2 3
do
    worker="worker$i"

    # Calculate memory workloads based on worker capacity
    below_limit=$((400 * i))
    above_limit=$((600 * i))

    echo "Testing memory limitation for $worker"

    # Display configured memory limit
    docker exec "$worker" cat /sys/fs/cgroup/memory.max

    # Test memory allocation below the limit
    echo "Testing memory allocation below the limit: ${below_limit}M"

    docker exec "$worker" stress --vm 1 --vm-bytes "${below_limit}M" --vm-keep --timeout 30s &
    stress_pid=$!

    sleep 5

    # Capture memory utilization
    memory_usage=$(docker stats --no-stream --format "{{.MemUsage}}" "$worker")
    echo "Memory utilization: $memory_usage"

    wait "$stress_pid"

    docker exec "$worker" cat /sys/fs/cgroup/memory.events

    # Test memory allocation above the limit
    echo "Testing memory allocation above the limit: ${above_limit}M"

    docker exec "$worker" stress --vm 1 --vm-bytes "${above_limit}M" --vm-keep --timeout 30s || true

    docker exec "$worker" cat /sys/fs/cgroup/memory.events

    echo "--------------------------------"
done

echo "Resource testing completed"