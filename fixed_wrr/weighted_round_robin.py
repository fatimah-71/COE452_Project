
# Code:
# Including the required libraries
from threading import Lock

# Fixed input weights
weights = {"worker1": 1, "worker2": 2, "worker3": 3}

# Updated weights with each new request (global to save previous weights)
scores = {"worker1": 0, "worker2": 0, "worker3": 0}

# To ensure that only one request updates the scored weights at a time
lock = Lock()


def select_worker_wrr(healthy_workers):
  with lock:
    eligible = []
    total_weight = 0

    for worker, weight in weights.items():
      if worker in healthy_workers:
        eligible.append(worker) # Add it to the list of eligible workers
        scores[worker] += weight # Add the corresponding fixed input weight to its scored weight
        total_weight += weight # Add its corresponding fixed input weight to the total weights
      else:
        scores[worker] = 0 # Clear previously scored weight to start from 0 when becomes healthy

    if not eligible: # If none of the workers is healthy
      return None

    selected = max(eligible, key=scores.get) # Select the worker with maximum scored weight
    scores[selected] -= total_weight # Subtract the total weight from the selected worker scored weight
    return selected # Return the selected worker name
