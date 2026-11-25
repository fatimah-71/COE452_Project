
# Base image that includes Python 3.12
FROM python:3.12-slim

# Defining a working directory 
WORKDIR /app

# Copying required Python packages list to /app
COPY python-dependencies.txt .

# Installing the required Python packages during image build
# -m (run this Python module), --no-cache-dir (Tell pip to skip keeping copies of its downloads)
# -r (short for --requirement)
RUN python -m pip install --no-cache-dir -r python-dependencies.txt

# Copying the project files into /app
COPY . .

# Setting the default Flask app for Gunicorn
# Assuming flask file name is app.py and its flask object is app
ENV APP_MODULE=app:app

# Creating an ordinary user and run the service as that user
# Running the service as a non-root user (limits the app permissions)
RUN useradd --create-home appuser
USER appuser

# Documenting the port the service uses inside the container
EXPOSE 8080

# Start Gunicorn and listen to requests on port 8080 inside the container and pass it to Flask.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:8080 --workers 1 --threads 4 \"$APP_MODULE\""]

