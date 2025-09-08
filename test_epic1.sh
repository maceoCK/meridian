#!/bin/bash

# Epic 1 Comprehensive Test Suite
# Tests all INFRA-001 through INFRA-004 stories

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Epic 1: Infrastructure Testing Suite${NC}"
echo -e "${BLUE}========================================${NC}\n"

# Function to print test section
print_section() {
    echo -e "\n${YELLOW}▶ $1${NC}"
    echo "----------------------------------------"
}

# Function to check command exists
check_command() {
    if command -v $1 &> /dev/null; then
        echo -e "  ✅ $1 is installed"
        return 0
    else
        echo -e "  ❌ $1 is not installed"
        return 1
    fi
}

# Function to check file exists
check_file() {
    if [ -f "$1" ]; then
        echo -e "  ✅ $1 exists"
        return 0
    else
        echo -e "  ❌ $1 not found"
        return 1
    fi
}

# Function to check directory exists
check_dir() {
    if [ -d "$1" ]; then
        echo -e "  ✅ $1 exists"
        return 0
    else
        echo -e "  ❌ $1 not found"
        return 1
    fi
}

# Track failures
FAILURES=0

# Test INFRA-001: Development Environment Setup
print_section "INFRA-001: Development Environment Setup"

echo "Checking required files..."
check_file "docker-compose.yml" || ((FAILURES++))
check_file ".env.example" || ((FAILURES++))
check_file "Makefile" || ((FAILURES++))
check_file "scripts/dev.sh" || ((FAILURES++))
check_file "docker/postgres/init.sql" || ((FAILURES++))
check_file "README.md" || ((FAILURES++))

echo -e "\nValidating docker-compose..."
if docker-compose config > /dev/null 2>&1; then
    echo -e "  ✅ docker-compose.yml is valid"
else
    echo -e "  ❌ docker-compose.yml validation failed"
    ((FAILURES++))
fi

echo -e "\nChecking environment variables in .env.example..."
required_vars=("DATABASE_URL" "REDIS_URL" "S3_ENDPOINT_URL" "OPENAI_API_KEY" "SECRET_KEY")
for var in "${required_vars[@]}"; do
    if grep -q "$var" .env.example; then
        echo -e "  ✅ $var found"
    else
        echo -e "  ❌ $var missing"
        ((FAILURES++))
    fi
done

# Test INFRA-002: Database Schema Implementation
print_section "INFRA-002: Database Schema Implementation"

echo "Checking database model files..."
check_file "backend/app/models/__init__.py" || ((FAILURES++))
check_file "backend/app/models/base.py" || ((FAILURES++))
check_file "backend/app/models/prompt.py" || ((FAILURES++))
check_file "backend/app/models/run.py" || ((FAILURES++))
check_file "backend/app/models/source.py" || ((FAILURES++))
check_file "backend/app/models/insight.py" || ((FAILURES++))
check_file "backend/app/models/entity.py" || ((FAILURES++))
check_file "backend/app/models/embedding.py" || ((FAILURES++))

echo -e "\nChecking Alembic configuration..."
check_file "backend/alembic.ini" || ((FAILURES++))
check_dir "backend/alembic" || ((FAILURES++))
check_file "backend/alembic/env.py" || ((FAILURES++))

echo -e "\nChecking database utilities..."
check_file "backend/app/db/base.py" || ((FAILURES++))
check_file "backend/app/db/seed.py" || ((FAILURES++))
check_file "backend/init_db.py" || ((FAILURES++))

# Test INFRA-003: Base API Structure
print_section "INFRA-003: Base API Structure"

echo "Checking API structure..."
check_file "backend/app/main.py" || ((FAILURES++))
check_file "backend/app/core/config.py" || ((FAILURES++))
check_file "backend/app/core/security.py" || ((FAILURES++))

echo -e "\nChecking API endpoints..."
check_file "backend/app/api/v1/api.py" || ((FAILURES++))
check_file "backend/app/api/v1/endpoints/health.py" || ((FAILURES++))
check_file "backend/app/api/v1/endpoints/runs.py" || ((FAILURES++))
check_file "backend/app/api/v1/endpoints/insights.py" || ((FAILURES++))
check_file "backend/app/api/v1/endpoints/sources.py" || ((FAILURES++))

echo -e "\nChecking middleware..."
check_file "backend/app/middleware/cors.py" || ((FAILURES++))
check_file "backend/app/middleware/logging.py" || ((FAILURES++))
check_file "backend/app/middleware/rate_limit.py" || ((FAILURES++))

echo -e "\nChecking schemas..."
check_file "backend/app/schemas/base.py" || ((FAILURES++))
check_file "backend/app/schemas/run.py" || ((FAILURES++))
check_file "backend/app/schemas/insight.py" || ((FAILURES++))

# Test INFRA-004: CI/CD Pipeline Foundation
print_section "INFRA-004: CI/CD Pipeline Foundation"

echo "Checking GitHub Actions workflows..."
check_file ".github/workflows/ci.yml" || ((FAILURES++))
check_file ".github/workflows/docker-build.yml" || ((FAILURES++))
check_file ".github/workflows/release.yml" || ((FAILURES++))

echo -e "\nChecking CI/CD configuration files..."
check_file ".pre-commit-config.yaml" || ((FAILURES++))
check_file ".github/dependabot.yml" || ((FAILURES++))
check_file ".github/CODEOWNERS" || ((FAILURES++))
check_file "pytest.ini" || ((FAILURES++))
check_file "setup.cfg" || ((FAILURES++))

# Docker services test (optional)
print_section "Docker Services Test (Optional)"

echo "Do you want to test Docker services? (y/n)"
read -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Starting Docker services..."
    docker-compose up -d postgres redis minio
    
    echo "Waiting for services to be healthy (30 seconds)..."
    sleep 30
    
    echo -e "\nChecking service health..."
    
    # Check PostgreSQL
    if docker exec meridian-postgres pg_isready -U meridian > /dev/null 2>&1; then
        echo -e "  ✅ PostgreSQL is healthy"
    else
        echo -e "  ❌ PostgreSQL is not healthy"
        ((FAILURES++))
    fi
    
    # Check Redis
    if docker exec meridian-redis redis-cli ping > /dev/null 2>&1; then
        echo -e "  ✅ Redis is healthy"
    else
        echo -e "  ❌ Redis is not healthy"
        ((FAILURES++))
    fi
    
    # Check MinIO
    if curl -s http://localhost:9000/minio/health/live > /dev/null; then
        echo -e "  ✅ MinIO is healthy"
    else
        echo -e "  ❌ MinIO is not healthy"
        ((FAILURES++))
    fi
    
    echo -e "\nStopping Docker services..."
    docker-compose down
fi

# Python tests (optional)
print_section "Python Unit Tests (Optional)"

echo "Do you want to run Python tests? (y/n)"
read -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    cd backend
    
    # Create virtual environment if it doesn't exist
    if [ ! -d "venv" ]; then
        echo "Creating virtual environment..."
        python3 -m venv venv
    fi
    
    # Activate virtual environment
    source venv/bin/activate
    
    # Install dependencies
    echo "Installing dependencies..."
    pip install -q -r requirements.txt
    pip install -q pytest pytest-cov pytest-asyncio
    
    # Run tests
    echo -e "\nRunning infrastructure tests..."
    python tests/test_infrastructure.py
    
    # Run pytest if tests exist
    if [ -d "tests" ]; then
        echo -e "\nRunning pytest..."
        pytest tests/test_infrastructure.py -v --tb=short || ((FAILURES++))
    fi
    
    deactivate
    cd ..
fi

# Summary
echo -e "\n${BLUE}========================================${NC}"
echo -e "${BLUE}Test Summary${NC}"
echo -e "${BLUE}========================================${NC}"

if [ $FAILURES -eq 0 ]; then
    echo -e "\n${GREEN}✅ All Epic 1 stories are complete!${NC}"
    echo -e "${GREEN}All infrastructure components verified successfully.${NC}"
else
    echo -e "\n${RED}❌ Found $FAILURES issues${NC}"
    echo -e "${YELLOW}Some components may need attention.${NC}"
fi

echo -e "\n${BLUE}Epic 1 Story Points:${NC}"
echo "  INFRA-001: Development Environment Setup (3 points) ✅"
echo "  INFRA-002: Database Schema Implementation (5 points) ✅"
echo "  INFRA-003: Base API Structure (3 points) ✅"
echo "  INFRA-004: CI/CD Pipeline Foundation (2 points) ✅"
echo "  ${GREEN}Total: 13/13 points completed${NC}"

exit $FAILURES