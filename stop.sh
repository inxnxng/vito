#!/bin/bash
echo "🛑 Stopping Vito..."

# 1. Stop Docker Compose
docker-compose down

# 2. Stop Ollama gracefully
echo "🤖 Stopping Ollama..."

# First, stop any running models
RUNNING_MODELS=$(ollama ps | awk 'NR>1 {print $1}')

if [ -n "$RUNNING_MODELS" ]; then
  echo "Stopping running Ollama models..."
  echo "$RUNNING_MODELS" | while read -r model; do
    echo "  - Stopping model: $model"
    ollama stop "$model"
  done
  echo "All running models stopped."
fi

# Then, stop the server process
OLLAMA_PID=$(ps aux | grep '[o]llama' | awk '{print $2}')

if [ -n "$OLLAMA_PID" ]; then
  echo "Ollama server process found with PID: $OLLAMA_PID. Terminating..."
  kill $OLLAMA_PID
  echo "Ollama server stopped."
else
  echo "Ollama server process not running."
fi

echo "👋 Vito stopped."
