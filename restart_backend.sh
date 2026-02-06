#!/bin/bash
# Script to restart the backend server

echo "🔄 Restarting backend server..."

# Kill existing backend processes
pkill -f "python.*main.py" 2>/dev/null
pkill -f "uvicorn.*main:app" 2>/dev/null

# Wait a moment
sleep 1

# Start backend
cd "$(dirname "$0")/backend"
python main.py &
BACKEND_PID=$!

echo "✅ Backend restarted (PID: $BACKEND_PID)"
echo "📡 Backend running on http://localhost:8000"
