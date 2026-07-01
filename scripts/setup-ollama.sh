#!/bin/bash
# Setup script for Ollama model

set -e

echo "🚀 Setting up Ollama with Llama 3.2 3B model..."

# Check if Ollama container is running
if ! docker ps | grep -q ai-hub-ollama; then
    echo "❌ Ollama container is not running. Please start it first with:"
    echo "   docker-compose up -d ollama"
    exit 1
fi

echo "✅ Ollama container is running"

# Wait for Ollama to be ready
echo "⏳ Waiting for Ollama to be ready..."
max_attempts=30
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "✅ Ollama is ready"
        break
    fi
    attempt=$((attempt + 1))
    echo "   Attempt $attempt/$max_attempts..."
    sleep 2
done

if [ $attempt -eq $max_attempts ]; then
    echo "❌ Ollama failed to start after $max_attempts attempts"
    exit 1
fi

# Pull the model
echo "📥 Pulling llama3.2:3b model (this may take a few minutes)..."
docker exec ai-hub-ollama ollama pull llama3.2:3b

# Verify model is available
echo "🔍 Verifying model..."
if docker exec ai-hub-ollama ollama list | grep -q "llama3.2:3b"; then
    echo "✅ Model llama3.2:3b is ready!"
else
    echo "❌ Model verification failed"
    exit 1
fi

# Test the model
echo "🧪 Testing model with a simple prompt..."
response=$(docker exec ai-hub-ollama ollama run llama3.2:3b "Say 'Hello, I am ready!' in one sentence." --verbose=false 2>/dev/null || echo "")

if [ -n "$response" ]; then
    echo "✅ Model test successful!"
    echo "   Response: $response"
else
    echo "⚠️  Model test returned empty response (this might be normal)"
fi

echo ""
echo "🎉 Ollama setup complete!"
echo ""
echo "📊 Model Information:"
docker exec ai-hub-ollama ollama list

echo ""
echo "💡 You can now use the model via:"
echo "   - API: http://localhost:11434"
echo "   - CLI: docker exec ai-hub-ollama ollama run llama3.2:3b"

# Made with Bob
