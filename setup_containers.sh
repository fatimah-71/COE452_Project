#!/bin/bash

# Exit the script if a command fails
set -e

# Build the Docker image for the web application
docker build -t image-service .

# Create the first server container
docker run -d \
    --name worker1 \
    --cpus=0.5 \
    --memory=512m \
    --memory-swap=512m \
    -p 8081:8080 \
    image-service

# Create the second server container
docker run -d \
    --name worker2 \
    --cpus=1.0 \
    --memory=1024m \
    --memory-swap=1024m \
    -p 8082:8080 \
    image-service

# Create the third server container
docker run -d \
    --name worker3 \
    --cpus=1.5 \
    --memory=1536m \
    --memory-swap=1536m \
    -p 8083:8080 \
    image-service

    
# Configure CPU and memory limitations