FROM python:3.11-slim

# Install tini for signal handling and openssl for cert generation
RUN apt-get update \
 && apt-get install -y --no-install-recommends tini openssl iproute2 iputils-ping \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy application files
COPY chat_server_secure.py chat_client_secure.py scripted_client_secure.py ./ 
COPY scripts ./scripts

# Copy entrypoint script (handles cert generation fallback)
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Use tini as PID 1, then delegate to our entrypoint script
ENTRYPOINT ["/usr/bin/tini", "--", "/entrypoint.sh"]