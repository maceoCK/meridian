# Meridian - Signal Detection System

## Founding Full-Stack Engineer - Take Home Challenge

### Context
This is a prototype implementation of Spice, an advanced signal detection system for consumer brands powered by large language models. The system analyzes thousands of AI-generated answers daily to help customers understand their performance through actionable insights.

### Problem Statement
The system addresses the following requirements:
1. **Web Search**: Searches the web for results relevant to natural-language prompts (e.g., "What is the best authentication provider for my application?")
2. **Insight Analysis**: Analyzes retrieved responses for meaningful insights using LLM-powered analysis
3. **Data Storage & API**: Stores all results and analysis insights, surfacing them via an API and web UI for marketers to understand insights

## Architecture Overview

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                           USER INTERFACE                             │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    Next.js Frontend (Port 3000)               │  │
│  │  - React Components                                           │  │
│  │  - Material-UI Design                                         │  │
│  │  - Real-time WebSocket Updates                                │  │
│  └────────────────▲──────────────────────────────────────────────┘  │
│                   │                                                  │
└───────────────────┼──────────────────────────────────────────────────┘
                    │
                    │ HTTP/WebSocket
                    │
┌───────────────────▼──────────────────────────────────────────────────┐
│                         BACKEND SERVICES                             │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │              FastAPI Backend (Port 8000)                      │  │
│  │                                                                │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌────────────────────┐   │  │
│  │  │   API       │  │  Analysis   │  │    WebSocket       │   │  │
│  │  │  Endpoints  │──│   Pipeline  │──│     Handler        │   │  │
│  │  └─────────────┘  └──────┬──────┘  └────────────────────┘   │  │
│  │                           │                                   │  │
│  │  ┌─────────────────────────▼──────────────────────────────┐  │  │
│  │  │              Service Layer                              │  │  │
│  │  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌──────────┐ │  │  │
│  │  │  │ Search  │  │  LLM    │  │Embedding│  │  Insight  │ │  │  │
│  │  │  │ Service │  │ Service │  │ Service │  │ Extractor │ │  │  │
│  │  │  └────┬────┘  └────┬────┘  └────┬────┘  └─────┬────┘ │  │  │
│  │  └───────┼─────────────┼────────────┼─────────────┼──────┘  │  │
│  └──────────┼─────────────┼────────────┼─────────────┼──────────┘  │
│             │             │            │             │              │
└─────────────┼─────────────┼────────────┼─────────────┼──────────────┘
              │             │            │             │
              ▼             ▼            ▼             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      EXTERNAL SERVICES                              │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐ │
│  │   Tavily     │  │  OpenRouter  │  │     FastEmbed             │ │
│  │  Search API  │  │   LLM API    │  │  (Local Embeddings)       │ │
│  └──────────────┘  └──────────────┘  └──────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
              
┌─────────────────────────────────────────────────────────────────────┐
│                        DATA STORAGE                                 │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │            PostgreSQL Database (Port 5432)                    │  │
│  │                                                                │  │
│  │  Tables:                                                      │  │
│  │  - runs: Analysis run metadata                                │  │
│  │  - prompts: User input prompts                                │  │
│  │  - sources: Web search results                                │  │
│  │  - insights: Extracted insights                               │  │
│  │  - embeddings: Vector embeddings (pgvector)                   │  │
│  │                                                                │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │              Redis Cache (Port 6379)                          │  │
│  │  - Session management                                         │  │
│  │  - API response caching                                       │  │
│  │  - Rate limiting                                              │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

### Data Flow

1. **Input Phase**
   - User submits prompts via Next.js UI or REST API
   - Prompts are validated and stored in PostgreSQL
   - A new analysis run is created with unique ID

2. **Search Phase**
   - Backend queries Tavily API for each prompt
   - Search results are fetched, cleaned, and stored
   - Web content is extracted and preprocessed

3. **Analysis Phase**
   - OpenRouter LLM analyzes search results
   - Insights are extracted using custom prompts
   - FastEmbed generates vector embeddings locally

4. **Storage Phase**
   - All data persisted to PostgreSQL
   - Vector embeddings stored with pgvector
   - Redis caches frequently accessed data

5. **Retrieval Phase**
   - Frontend queries insights via REST API
   - WebSocket provides real-time status updates
   - Semantic search enables insight discovery

### Technology Stack

- **Backend**: FastAPI with async Python
- **Database**: PostgreSQL with pgvector extension for semantic search
- **Cache**: Redis for session management and caching
- **Frontend**: Next.js with React and Material-UI
- **Search**: Tavily API for web search
- **LLM**: OpenRouter for multi-model LLM access
- **Embeddings**: FastEmbed for local vector generation
- **Container**: Docker and Docker Compose for orchestration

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

## Deliverables

This submission includes:

1. **Codebase**: Complete project repository with backend and frontend implementation
2. **Architecture Diagram**: Detailed system architecture and data flow diagrams (see above)
3. **README**: Comprehensive setup instructions and documentation (this file)

## Design Decisions & Trade-offs

### Key Decisions
1. **FastAPI + PostgreSQL**: Chosen for production readiness, async support, and robust data persistence
2. **Tavily Search API**: Provides high-quality web search results optimized for LLM consumption
3. **OpenRouter**: Offers access to multiple LLM models with fallback options
4. **Vector Embeddings**: Enables semantic search for better insight discovery
5. **Next.js Frontend**: Modern React framework with excellent developer experience

### Trade-offs
1. **Cost vs Quality**: Using paid APIs (Tavily, OpenRouter) for better results vs free alternatives
2. **Complexity vs Features**: Implemented async processing and WebSockets for better UX despite added complexity
3. **Storage**: PostgreSQL with pgvector vs dedicated vector database (chose PostgreSQL for simplicity)
4. **Local Embeddings**: FastEmbed for privacy and cost savings vs cloud embedding APIs

### Assumptions
1. Prompts are in English and relate to technology/business topics
2. Users need both raw search results and AI-analyzed insights
3. Real-time status updates improve user experience
4. System should handle 100s of prompts per run efficiently

## License

This project is licensed under a Non-Commercial License. See LICENSE file for details.

## Contact

For questions or feedback regarding this challenge submission: zack@trymeridian.com