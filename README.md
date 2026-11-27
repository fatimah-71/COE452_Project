# Resource-Aware Load Balancing for a Cloud-Based Image Compression Service
COE452 — Principles of Cloud-Based Systems | KFUPM
## Overview
This project implements a containerized image compression service and compares Fixed Weighted Round Robin (WRR) with Resource-Aware WRR (Dynamic WRR). The objective is to evaluate whether adapting request allocation to current resource availability improves performance under varying workloads and worker availability.
## System Design and Architecture
The image compression service consists of an Nginx reverse proxy, two Flask gateway containers, and three worker containers, all connected through a shared Docker network. Docker Compose manages the containers, while Gunicorn runs the Flask applications in the gateway and worker containers. The three workers run the same image compression code but have different CPU and memory limits. Each gateway implements a separate load-balancing strategy: Fixed Weighted Round Robin (WRR) or Resource-Aware WRR. The resource-aware gateway includes a resource monitor that collects each worker's CPU and memory usage through the Python Docker library.
During testing, Locust sends image requests to Nginx through host port 8080 for Fixed WRR or port 8081 for Resource-Aware WRR. Nginx forwards the requests to the corresponding gateway, which applies its load-balancing algorithm to select a worker and uses the Python Requests library to forward the image. The selected worker compresses the image using the Pillow library and returns the resulting JPEG to the client through the gateway and Nginx.
## Resource Configuration

| Worker  | CPU cores | Memory (MiB) | Fixed weight |
|---------|-----------|--------------|--------------|
| worker1 | 0.5       | 512          | 1            |
| worker2 | 1.0       | 1024         | 2            |
| worker3 | 1.5       | 1536         | 3            |

## Requirements
* Linux VM with Docker Engine, Docker Compose v2 and cgroup v2
* Python 3 and Locust on the load-generating host
* JPEG sample images for testing
## Build and Run
sudo docker compose up -d --build  
sudo docker compose ps
### Send a compression request
curl -f -F "image=@sample.jpg" http://localhost:8080/compress -o fixed.jpg  
curl -f -F "image=@sample.jpg" http://localhost:8081/compress -o dynamic.jpg
