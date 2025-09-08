# Meridian

## AI-Powered Signal Detection & Analysis Platform

Meridian is a sophisticated web intelligence platform that leverages Large Language Models (LLMs) to search, analyze, and extract actionable business insights from web content at scale. Originally developed as a founding full-stack engineer challenge for Spice, it demonstrates enterprise-grade architecture and advanced AI capabilities.

### Key Features

- **Intelligent Web Search**: Automated search across thousands of sources using Tavily API
- **LLM-Powered Analysis**: Multi-model support through OpenRouter for content analysis
- **Real-time Processing**: WebSocket-based live updates for analysis progress
- **Semantic Search**: Vector similarity search using PostgreSQL with pgvector
- **Insight Extraction**: Automated extraction of business-critical insights with confidence scoring
- **Pattern Recognition**: Cross-source aggregation and clustering of related insights
- **Cost Management**: Real-time LLM usage tracking and budget controls

## Architecture

```
┌─────────────────────┐
│   Next.js Frontend  │ ← React 19, Material-UI, Real-time WebSockets
│     (Port 3000)     │
└─────────┬───────────┘
          │ REST API + WebSocket
┌─────────▼───────────┐
│   FastAPI Backend   │ ← Python 3.13, Async, Background Tasks
│     (Port 8000)     │
└─────────┬───────────┘
          │
┌─────────▼───────────┐
│   Data & Services   │ ← PostgreSQL (pgvector), Redis, External APIs
└─────────────────────┘
```

## Tech Stack

### Backend
- **Framework**: FastAPI (Python 3.13) with async/await
- **Database**: PostgreSQL 16 with pgvector extension
- **Cache**: Redis 7 for caching and pub/sub
- **Search API**: Tavily for web search
- **LLM Provider**: OpenRouter (multi-model support)
- **Embeddings**: FastEmbed for local vector generation
- **Task Queue**: Background task processing with WebSocket updates

### Frontend
- **Framework**: Next.js 15 with React 19 and Turbopack
- **UI Library**: Material-UI (MUI) v7
- **State Management**: Zustand + TanStack Query
- **Real-time**: WebSocket client for live updates
- **Styling**: Tailwind CSS + Emotion
- **Charts**: Recharts for data visualization

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- Docker & Docker Compose
- API Keys: Tavily, OpenRouter

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/yourusername/meridian.git
cd meridian
```

2. **Set up environment variables**
```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Configure the following in `backend/.env`:
```env
# Database
DATABASE_URL=postgresql://meridian:meridian@localhost:5432/meridian

# Redis
REDIS_URL=redis://localhost:6379

# External APIs
TAVILY_API_KEY=your_tavily_key
OPENROUTER_API_KEY=your_openrouter_key

# LLM Configuration
DEFAULT_LLM_MODEL=anthropic/claude-3-5-sonnet
MAX_TOKENS=2048
TEMPERATURE=0.7
```

3. **Start with Docker Compose**
```bash
# Start all services
docker-compose up -d

# Initialize database
cd backend
alembic upgrade head
python init_db.py  # Optional: Load sample data
```

4. **Or run services separately**
```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

5. **Access the application**
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Documentation: http://localhost:8000/docs

## Project Structure

```
meridian/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # API endpoints
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # Business logic
│   │   │   ├── analysis/    # Analysis pipeline
│   │   │   ├── llm/         # LLM providers
│   │   │   ├── search/      # Search providers
│   │   │   └── storage/     # Data persistence
│   │   └── main.py          # FastAPI application
│   ├── alembic/             # Database migrations
│   ├── tests/               # Test suites
│   └── docker-compose.yml   # Docker services
├── frontend/
│   ├── src/
│   │   ├── app/             # Next.js app router
│   │   ├── components/      # React components
│   │   ├── hooks/           # Custom React hooks
│   │   ├── lib/             # Utilities & clients
│   │   └── stores/          # Zustand stores
│   └── package.json         # Dependencies
└── docker-compose.yml       # Full-stack setup
```

## API Endpoints

### Run Management
- `POST /api/v1/runs` - Create new analysis run
- `GET /api/v1/runs` - List all runs
- `GET /api/v1/runs/{id}` - Get run details
- `GET /api/v1/runs/{id}/status` - Get run status
- `DELETE /api/v1/runs/{id}` - Cancel run

### Insights
- `GET /api/v1/insights` - List insights
- `GET /api/v1/insights/{id}` - Get insight details
- `POST /api/v1/insights/search` - Semantic search
- `PATCH /api/v1/insights/{id}` - Update insight
- `POST /api/v1/insights/{id}/validate` - Validate insight

### Sources
- `GET /api/v1/sources` - List sources
- `POST /api/v1/sources/upload` - Upload documents
- `GET /api/v1/sources/{id}` - Get source details

### WebSocket
- `WS /api/v1/ws/{run_id}` - Real-time updates

## Testing

### Backend Tests
```bash
cd backend

# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test categories
pytest tests/unit/
pytest tests/integration/
pytest tests/e2e/
```

### Test Coverage Areas
- Unit tests for services and models
- Integration tests for API endpoints
- End-to-end pipeline tests
- Performance and load testing

## Deployment

### Docker Production Build
```bash
# Build production images
docker-compose -f docker-compose.prod.yml build

# Deploy with environment-specific config
docker-compose -f docker-compose.prod.yml up -d
```

### Environment Variables
See `.env.example` files in both `backend/` and `frontend/` directories for all configuration options.

### Key Configurations
- **Database**: PostgreSQL with pgvector for semantic search
- **Caching**: Redis for performance optimization
- **Rate Limiting**: Configurable API rate limits
- **Model Selection**: Support for multiple LLM models
- **Cost Controls**: Budget limits for LLM usage

## Features in Detail

### Analysis Pipeline
1. **Search Phase**: Query expansion and web search
2. **Fetch Phase**: Content retrieval and cleaning
3. **Analysis Phase**: LLM-powered insight extraction
4. **Aggregation Phase**: Deduplication and clustering
5. **Storage Phase**: Vector embeddings and indexing

### Real-time Updates
- WebSocket connection for live progress
- Stage-by-stage status updates
- Error handling and retry logic
- Concurrent processing support

### Semantic Search
- Vector similarity search using pgvector
- Hybrid search combining keywords and semantics
- Relevance ranking and filtering
- Cross-insight similarity detection

## Development

### Code Quality
- Type safety with TypeScript and Python type hints
- Comprehensive error handling
- Structured logging with correlation IDs
- API documentation with OpenAPI/Swagger

### Performance
- Async/await for concurrent processing
- Redis caching for frequently accessed data
- Connection pooling for database
- Optimized vector operations

## Monitoring

### Health Checks
- `GET /api/v1/health` - System health status
- Database connectivity checks
- External service availability
- Resource usage metrics

### Logging
- Structured JSON logging
- Request/response tracking
- Error aggregation
- Performance metrics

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

## Contributing

This project was created as a technical assessment. For any questions or feedback, please open an issue.

## License

This project uses a custom non-commercial license. See [LICENSE](LICENSE) file for details.

## Acknowledgments

- Built for the founding full-stack engineer challenge at Spice
- Powered by Tavily Search API and OpenRouter
- UI components from Material-UI

---

**Note**: This is a demonstration of full-stack engineering capabilities with modern AI integration, real-time processing, and enterprise-grade architecture.