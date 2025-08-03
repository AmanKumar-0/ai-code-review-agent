#!/bin/bash

# Start Ollama in background
OLLAMA_HOST=0.0.0.0 ollama serve &

# Wait for the server to be up
echo "Waiting for Ollama to start..."
until curl -s http://localhost:11434 > /dev/null; do
  sleep 1
done

echo "Ollama is up! Preloading model..."
ollama run codellama:7b

# Keep container alive
wait
