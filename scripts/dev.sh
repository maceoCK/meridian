#!/bin/bash

# Meridian Development Environment Management Script
# Usage: ./scripts/dev.sh [command]

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Project root directory
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Function to print colored output
print_color() {
    color=$1
    message=$2
    echo -e "${color}${message}${NC}"
}

# Function to check if .env file exists
check_env() {
    if [ ! -f .env ]; then
        print_color "$YELLOW" "⚠️  .env file not found. Creating from .env.example..."
        cp .env.example .env
        print_color "$GREEN" "✅ .env file created. Please update it with your configuration."
    fi
}

# Function to start all services
start() {
    print_color "$BLUE" "🚀 Starting Meridian development environment..."
    check_env
    docker-compose up -d
    print_color "$GREEN" "✅ All services started successfully!"
    print_color "$BLUE" "📝 Service URLs:"
    echo "   Backend API: http://localhost:8000"
    echo "   Frontend: http://localhost:3000"
    echo "   MinIO Console: http://localhost:9001"
    echo "   PostgreSQL: localhost:5432"
    echo "   Redis: localhost:6379"
}

# Function to stop all services
stop() {
    print_color "$YELLOW" "🛑 Stopping all services..."
    docker-compose down
    print_color "$GREEN" "✅ All services stopped."
}

# Function to restart all services
restart() {
    stop
    start
}

# Function to view logs
logs() {
    service=${1:-}
    if [ -z "$service" ]; then
        docker-compose logs -f
    else
        docker-compose logs -f "$service"
    fi
}

# Function to run database migrations
migrate() {
    print_color "$BLUE" "🗄️  Running database migrations..."
    docker-compose exec backend alembic upgrade head
    print_color "$GREEN" "✅ Migrations completed."
}

# Function to create a new migration
make_migration() {
    message=${1:-"auto migration"}
    print_color "$BLUE" "📝 Creating new migration: $message"
    docker-compose exec backend alembic revision --autogenerate -m "$message"
    print_color "$GREEN" "✅ Migration created."
}

# Function to reset database
reset_db() {
    print_color "$YELLOW" "⚠️  This will delete all data in the database. Are you sure? (y/N)"
    read -r response
    if [[ "$response" =~ ^[Yy]$ ]]; then
        print_color "$RED" "🗑️  Resetting database..."
        docker-compose down -v
        docker-compose up -d postgres
        sleep 5
        migrate
        print_color "$GREEN" "✅ Database reset completed."
    else
        print_color "$BLUE" "Operation cancelled."
    fi
}

# Function to enter shell in a container
shell() {
    service=${1:-backend}
    print_color "$BLUE" "🐚 Entering shell in $service container..."
    docker-compose exec "$service" /bin/bash
}

# Function to run backend tests
test_backend() {
    print_color "$BLUE" "🧪 Running backend tests..."
    docker-compose exec backend pytest
}

# Function to run frontend tests
test_frontend() {
    print_color "$BLUE" "🧪 Running frontend tests..."
    docker-compose exec frontend npm test
}

# Function to clean up everything
clean() {
    print_color "$YELLOW" "⚠️  This will remove all containers, volumes, and images. Are you sure? (y/N)"
    read -r response
    if [[ "$response" =~ ^[Yy]$ ]]; then
        print_color "$RED" "🧹 Cleaning up..."
        docker-compose down -v --rmi all
        print_color "$GREEN" "✅ Cleanup completed."
    else
        print_color "$BLUE" "Operation cancelled."
    fi
}

# Function to check service health
health() {
    print_color "$BLUE" "🏥 Checking service health..."
    echo ""
    
    # Check PostgreSQL
    if docker-compose exec -T postgres pg_isready &>/dev/null; then
        print_color "$GREEN" "✅ PostgreSQL: Healthy"
    else
        print_color "$RED" "❌ PostgreSQL: Unhealthy"
    fi
    
    # Check Redis
    if docker-compose exec -T redis redis-cli ping &>/dev/null; then
        print_color "$GREEN" "✅ Redis: Healthy"
    else
        print_color "$RED" "❌ Redis: Unhealthy"
    fi
    
    # Check MinIO
    if curl -s http://localhost:9000/minio/health/live &>/dev/null; then
        print_color "$GREEN" "✅ MinIO: Healthy"
    else
        print_color "$RED" "❌ MinIO: Unhealthy"
    fi
    
    # Check Backend
    if curl -s http://localhost:8000/health &>/dev/null; then
        print_color "$GREEN" "✅ Backend: Healthy"
    else
        print_color "$RED" "❌ Backend: Unhealthy"
    fi
    
    # Check Frontend
    if curl -s http://localhost:3000 &>/dev/null; then
        print_color "$GREEN" "✅ Frontend: Healthy"
    else
        print_color "$RED" "❌ Frontend: Unhealthy"
    fi
}

# Function to show container status
status() {
    print_color "$BLUE" "📊 Container Status:"
    docker-compose ps
}

# Function to build services
build() {
    service=${1:-}
    if [ -z "$service" ]; then
        print_color "$BLUE" "🔨 Building all services..."
        docker-compose build
    else
        print_color "$BLUE" "🔨 Building $service..."
        docker-compose build "$service"
    fi
    print_color "$GREEN" "✅ Build completed."
}

# Function to pull latest images
pull() {
    print_color "$BLUE" "⬇️  Pulling latest images..."
    docker-compose pull
    print_color "$GREEN" "✅ Images updated."
}

# Function to show help
show_help() {
    cat << EOF
Meridian Development Environment Management

Usage: ./scripts/dev.sh [command] [options]

Commands:
    start           Start all services
    stop            Stop all services
    restart         Restart all services
    logs [service]  View logs (all services or specific one)
    migrate         Run database migrations
    make-migration  Create a new migration
    reset-db        Reset database (WARNING: deletes all data)
    shell [service] Enter shell in container (default: backend)
    test-backend    Run backend tests
    test-frontend   Run frontend tests
    build [service] Build Docker images
    pull            Pull latest Docker images
    health          Check service health
    status          Show container status
    clean           Remove all containers, volumes, and images
    help            Show this help message

Examples:
    ./scripts/dev.sh start              # Start all services
    ./scripts/dev.sh logs backend       # View backend logs
    ./scripts/dev.sh shell postgres     # Enter PostgreSQL shell
    ./scripts/dev.sh make-migration "add user table"  # Create migration

EOF
}

# Main command handler
case "${1:-}" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        restart
        ;;
    logs)
        logs "${2:-}"
        ;;
    migrate)
        migrate
        ;;
    make-migration)
        make_migration "${2:-}"
        ;;
    reset-db)
        reset_db
        ;;
    shell)
        shell "${2:-}"
        ;;
    test-backend)
        test_backend
        ;;
    test-frontend)
        test_frontend
        ;;
    build)
        build "${2:-}"
        ;;
    pull)
        pull
        ;;
    health)
        health
        ;;
    status)
        status
        ;;
    clean)
        clean
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        print_color "$RED" "Unknown command: ${1:-}"
        echo ""
        show_help
        exit 1
        ;;
esac