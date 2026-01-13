#!/bin/bash
echo "🛑 Stopping Vito..."

# 1. Stop Docker Compose
docker-compose down

# 2. Optional: Stop Ollama (Commented out by default to avoid stopping user's global service)
# echo "🤖 Stopping Ollama..."
# pkill -x ollama

echo "👋 Vito stopped."
