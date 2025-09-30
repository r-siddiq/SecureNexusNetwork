#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

SESSION="threadchat-secure"

# Start/refresh server in background
docker compose up --build -d server

# Wait for server health
echo "Waiting for chat_server to become healthy..."
for i in {1..40}; do
  STATUS="$(docker inspect -f '{{.State.Health.Status}}' chat_server 2>/dev/null || echo starting)"
  if [ "$STATUS" = "healthy" ]; then
    echo "Server is healthy."
    break
  fi
  sleep 1
done

# Create tmux session
tmux new-session -d -s "$SESSION" -c "$DIR"

# Pane 0: server logs
tmux send-keys -t "$SESSION":0.0 "docker compose logs -f server" C-m

# Pane 1: client1 (interactive)
tmux split-window -h -t "$SESSION":0 -c "$DIR"
tmux send-keys -t "$SESSION":0.1 "docker compose run --rm -it client1" C-m

# Pane 2: client2 (interactive)
tmux split-window -v -t "$SESSION":0.1 -c "$DIR"
tmux send-keys -t "$SESSION":0.2 "docker compose run --rm -it client2" C-m

# Focus a client pane by default
tmux select-pane -t "$SESSION":0.1
tmux attach-session -t "$SESSION"
