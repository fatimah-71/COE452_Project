
#!/bin/bash

# Exit the script if a command fails
set -e

# Note: Uncomment the following section if stress is not installed
# Installation is required when deploying new worker containers

# for worker in worker1 worker2 worker3
# do
#     echo "Installing stress in $worker..."
#     docker exec -u root "$worker" apt-get update
#     docker exec -u root "$worker" apt-get install -y stress
# done

# Display configured resource limits
for worker in worker1 worker2 worker3
do
    echo "Resource limits for $worker"

    echo "CPU limit:"
    docker exec "$worker" cat /sys/fs/cgroup/cpu.max

    echo "Memory limit:"
    docker exec "$worker" cat /sys/fs/cgroup/memory.max

    echo "Swap limit:"
    docker exec "$worker" cat /sys/fs/cgroup/memory.swap.max

    echo "--------------------------------"
done

# Test CPU limitations for each worker
for worker in worker1 worker2 worker3
do
    echo "Testing CPU limitation for $worker"

    # Set the number of stress processes
    if [ "$worker" = "worker1" ]
    then
        cpu_processes=1
    else
        cpu_processes=2
    fi

    # Record CPU statistics and time before testing
    time_before=$(date +%s%6N)

    stats_before=$(docker exec "$worker" cat /sys/fs/cgroup/cpu.stat)

    usage_before=$(echo "$stats_before" | awk '$1 == "usage_usec" {print $2}')
    throttled_before=$(echo "$stats_before" | awk '$1 == "nr_throttled" {print $2}')

    # Generate CPU-intensive workload
    docker exec "$worker" stress --cpu "$cpu_processes" --timeout 30s

    # Record CPU statistics and time after testing
    stats_after=$(docker exec "$worker" cat /sys/fs/cgroup/cpu.stat)

    time_after=$(date +%s%6N)

    usage_after=$(echo "$stats_after" | awk '$1 == "usage_usec" {print $2}')
    throttled_after=$(echo "$stats_after" | awk '$1 == "nr_throttled" {print $2}')

    # Calculate differences
    usage_diff=$((usage_after - usage_before))
    time_diff=$((time_after - time_before))
    throttled_diff=$((throttled_after - throttled_before))

    # Display throttling
    echo "Throttled periods: $throttled_diff"

    # Calculate average CPU consumption and utilization
    awk -v usage="$usage_diff" -v elapsed="$time_diff" \
        'BEGIN {
            printf "Average CPU cores consumed: %.3f\n", usage/elapsed
            printf "CPU utilization: %.2f%%\n", (usage/elapsed)*100
        }'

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

    echo "Memory events before testing:"
    docker exec "$worker" cat /sys/fs/cgroup/memory.events

    # Test memory allocation below the limit
    echo "Testing memory allocation below the limit: ${below_limit}M"

    docker exec "$worker" stress --vm 1 --vm-bytes "${below_limit}M" --vm-keep --timeout 30s &
    stress_pid=$!

    sleep 5

    # Capture memory utilization
    memory_usage=$(docker stats --no-stream --format "{{.MemUsage}}" "$worker")
    echo "Memory utilization: $memory_usage"

    wait "$stress_pid"

    echo "Memory events after below-limit test:"
    docker exec "$worker" cat /sys/fs/cgroup/memory.events

    # Test memory allocation above the limit
    echo "Testing memory allocation above the limit: ${above_limit}M"

    docker exec "$worker" stress --vm 1 --vm-bytes "${above_limit}M" --vm-keep --timeout 30s || true

    echo "Memory events after above-limit test:"
    docker exec "$worker" cat /sys/fs/cgroup/memory.events

    echo "--------------------------------"
done

echo "Resource testing completed"
