#!/bin/bash
echo "🚀 Starting Vito..."

# 1. Check & Start Ollama (if running locally on host)
if command -v ollama &> /dev/null; then
    if ! pgrep -x "ollama" > /dev/null; then
        echo "🦾 Starting Ollama..."
        ollama serve &
        sleep 5
    else
        echo "✅ Ollama is already running."
    fi
else
    echo "⚠️ Ollama not found in PATH. Assuming it's running elsewhere or not needed if using remote API."
fi

# 2. Start Docker Compose
echo "🐳 Starting Docker Services..."
docker-compose up -d # --build

echo "✨ Vito is ready!"
echo "👉 Frontend: http://localhost:8501"
echo "👉 Backend:  http://localhost:8000"
