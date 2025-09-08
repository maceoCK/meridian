#!/bin/bash

# Development server startup script

echo "🚀 Starting Meridian API Development Server"
echo "==========================================="

# Check if .env exists, if not copy from example
if [ ! -f .env ]; then
    echo "📝 Creating .env from .env.example..."
    cp .env.example .env
    echo "⚠️  Please update .env with your configuration"
fi

# Export environment variables
export $(grep -v '^#' .env | xargs)

# Start the development server
echo ""
echo "📡 Starting FastAPI server..."
echo "📚 API Documentation: http://localhost:8000/docs"
echo "📖 ReDoc: http://localhost:8000/redoc"
echo "🔍 Health Check: http://localhost:8000/api/v1/health/"
echo ""

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000