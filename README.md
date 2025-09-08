# Meridian AI Agent System

An intelligent web content analysis system that uses LLMs to extract insights from web pages based on natural language prompts.

## Architecture Overview

- **Backend**: FastAPI with async Python
- **Database**: PostgreSQL with pgvector extension for semantic search
- **Queue**: Redis for job queuing and caching
- **Storage**: MinIO (S3-compatible) for file storage
- **Frontend**: React-based web interface (placeholder)
- **LLM Integration**: OpenAI and Anthropic API support

## Prerequisites

- Docker and Docker Compose
- Git
- OpenAI or Anthropic API key (for LLM features)

## Quick Start

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd meridian
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

3. **Start the development environment**
   ```bash
   ./scripts/dev.sh start
   ```

4. **Check service health**
   ```bash
   ./scripts/dev.sh health
   ```

## Development Commands

The project includes a comprehensive development script at `./scripts/dev.sh`:

### Basic Operations
```bash
./scripts/dev.sh start          # Start all services
./scripts/dev.sh stop           # Stop all services
./scripts/dev.sh restart        # Restart all services
./scripts/dev.sh status         # Show container status
./scripts/dev.sh health         # Check service health
```

### Logging and Debugging
```bash
./scripts/dev.sh logs           # View all logs
./scripts/dev.sh logs backend   # View specific service logs
./scripts/dev.sh shell          # Enter backend shell
./scripts/dev.sh shell postgres # Enter PostgreSQL shell
```

### Database Operations
```bash
./scripts/dev.sh migrate        # Run database migrations
./scripts/dev.sh make-migration "description"  # Create new migration
./scripts/dev.sh reset-db       # Reset database (WARNING: deletes data)
```

### Testing
```bash
./scripts/dev.sh test-backend   # Run backend tests
./scripts/dev.sh test-frontend  # Run frontend tests
```

### Maintenance
```bash
./scripts/dev.sh build          # Build all Docker images
./scripts/dev.sh build backend  # Build specific service
./scripts/dev.sh pull           # Pull latest base images
./scripts/dev.sh clean          # Remove all containers and volumes
```

## Service URLs

After starting the development environment, services are available at:

- **Backend API**: http://localhost:8000
  - API Documentation: http://localhost:8000/docs
  - Alternative Docs: http://localhost:8000/redoc
- **Frontend**: http://localhost:3000
- **MinIO Console**: http://localhost:9001
  - Default credentials: minioadmin/minioadmin
- **PostgreSQL**: localhost:5432
  - Default credentials: meridian/meridian_dev
- **Redis**: localhost:6379

## Project Structure

```
meridian/
├── backend/              # FastAPI backend application
│   ├── app/             # Application code
│   ├── tests/           # Backend tests
│   └── Dockerfile       # Backend container definition
├── frontend/            # React frontend application
│   ├── src/            # Frontend source code
│   └── Dockerfile.dev  # Frontend development container
├── docker/             # Docker-related files
│   └── postgres/       # PostgreSQL initialization
│       └── init.sql    # Database schema and setup
├── scripts/            # Development scripts
│   └── dev.sh         # Main development script
├── docker-compose.yml  # Service orchestration
├── .env.example       # Environment variable template
└── README.md          # This file
```

## Database Schema

The system uses PostgreSQL with the pgvector extension for semantic search capabilities. Key tables include:

- **users**: User authentication and management
- **projects**: Project organization
- **web_sources**: Scraped web content metadata
- **content_chunks**: Vectorized content for semantic search
- **analysis_prompts**: LLM prompts for analysis
- **analysis_results**: LLM analysis outputs
- **jobs**: Background job queue

## Environment Variables

Key configuration options in `.env`:

### Database
- `POSTGRES_USER`: Database username
- `POSTGRES_PASSWORD`: Database password
- `POSTGRES_DB`: Database name

### LLM Configuration
- `OPENAI_API_KEY`: OpenAI API key
- `ANTHROPIC_API_KEY`: Anthropic API key
- `LLM_PROVIDER`: Default LLM provider (openai/anthropic)

### Application
- `APP_ENV`: Environment (development/staging/production)
- `LOG_LEVEL`: Logging level (DEBUG/INFO/WARNING/ERROR)
- `SECRET_KEY`: JWT secret key (change in production)

## Development Workflow

1. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature
   ```

2. **Make changes and test locally**
   ```bash
   ./scripts/dev.sh restart
   ./scripts/dev.sh logs backend
   ```

3. **Run tests**
   ```bash
   ./scripts/dev.sh test-backend
   ```

4. **Create database migrations if needed**
   ```bash
   ./scripts/dev.sh make-migration "add new feature"
   ./scripts/dev.sh migrate
   ```

5. **Commit and push changes**
   ```bash
   git add .
   git commit -m "Add new feature"
   git push origin feature/your-feature
   ```

## Troubleshooting

### Services won't start
```bash
# Check Docker daemon is running
docker ps

# Check for port conflicts
lsof -i :8000  # Backend
lsof -i :3000  # Frontend
lsof -i :5432  # PostgreSQL

# Reset everything
./scripts/dev.sh clean
./scripts/dev.sh start
```

### Database connection issues
```bash
# Check PostgreSQL is healthy
./scripts/dev.sh health

# View PostgreSQL logs
./scripts/dev.sh logs postgres

# Reset database
./scripts/dev.sh reset-db
```

### Permission issues
```bash
# Make sure scripts are executable
chmod +x scripts/dev.sh
```

## Security Notes

- Default credentials are for development only
- Change all passwords and secrets in production
- Use environment-specific `.env` files
- Never commit `.env` files to version control
- Rotate API keys regularly

## Contributing

1. Follow the existing code structure
2. Write tests for new features
3. Update documentation as needed
4. Use conventional commit messages
5. Keep commits focused and atomic

## License

[Your License Here]

## Support

For issues and questions, please create an issue in the repository.