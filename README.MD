# AI Hub Engineering Request Chatbot

A REST-based backend service that uses an LLM-powered chatbot to collect engineering request information through structured conversations. Built with FastAPI, MongoDB, and Ollama (local LLM).

---

## 🚀 Quick Start

### Prerequisites

- **Docker**: Version 20.10+ (or **Podman** 4.0+ for macOS users)
- **Docker Compose**: Version 2.0+ (or **podman-compose**)
- **System Requirements**:
  - RAM: 8GB minimum (16GB recommended)
  - Disk: ~10GB free space
  - CPU: Multi-core recommended

### Deployment Options

Choose the deployment method that works best for your system:

#### Option 1: Full Docker Deployment (Recommended for Linux/Windows)

**Best for**: Linux and Windows users with Docker installed

1. **Clone and navigate**

   ```bash
   git clone <repository-url>
   cd rabobank-assignment
   ```

2. **Start all services**

   ```bash
   docker-compose up -d
   ```

   This starts MongoDB, Ollama, and the API in containers.

3. **Setup the LLM model** (one-time, ~5-10 minutes)

   ```bash
   chmod +x scripts/setup-ollama.sh
   ./scripts/setup-ollama.sh
   ```

   Downloads Llama 3.2 3B model (~2GB).

4. **Verify**

   ```bash
   curl http://localhost:8000/health
   # Should return: {"status": "healthy"}
   ```

**🎉 Done! The chatbot is ready at `http://localhost:8000`**

#### Option 2: Docker with Host Ollama (macOS/Compatibility Issues)

**Best for**: macOS users or when Ollama container has compatibility issues

⚠️ **macOS Note**: Ollama in Docker may have performance/compatibility issues on macOS. Using native Ollama is recommended.

1. **Install and start Ollama natively**

   ```bash
   # macOS
   brew install ollama
   ollama serve  # Keep running in one terminal

   # In another terminal, pull the model
   ollama pull llama3.2:3b
   ```

2. **Update docker-compose.yml**

   Edit `docker-compose.yml` and make these changes:

   ```yaml
   # Comment out the ollama service (lines 24-47)
   # ollama:
   #   image: ollama/ollama:latest
   #   ...

   # Update API environment (line 62)
   api:
     environment:
       - OLLAMA_URL=http://host.docker.internal:11434 # Changed from http://ollama:11434
     depends_on:
       mongodb:
         condition: service_healthy
       # Remove ollama dependency
   ```

3. **Start MongoDB and API**

   ```bash
   docker-compose up -d mongodb api
   ```

4. **Verify**

   ```bash
   curl http://localhost:8000/health
   ```

#### Option 3: Podman Deployment (macOS)

**Best for**: macOS users using Podman instead of Docker

1. **Install Podman and Ollama**

   ```bash
   # Install Podman
   brew install podman podman-compose
   podman machine init
   podman machine start

   # Install Ollama
   brew install ollama
   ```

2. **Start Ollama and pull model**

   ```bash
   ollama serve  # Keep running in one terminal

   # In another terminal
   ollama pull llama3.2:3b
   ```

3. **Get your host IP address**

   ```bash
   ifconfig | grep "inet " | grep -v 127.0.0.1 | head -1 | awk '{print $2}'
   # Example output: 192.168.x.x
   ```

4. **Update docker-compose.local.yml**

   Edit `docker-compose.local.yml` and update the OLLAMA_URL with your host IP:

   ```yaml
   api:
     environment:
       - OLLAMA_URL=http://localhost:11434 # Use your actual IP from step 3
   ```

5. **Start services**

   ```bash
   podman-compose -f docker-compose.local.yml up -d
   ```

6. **Verify**

   ```bash
   curl http://localhost:8000/health
   ```

---

## 📖 Usage

### Start a Conversation

```bash
curl -X POST http://localhost:8000/chat/start \
  -H "Content-Type: application/json" \
  -d '{}'
```

Response:

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Hello! I'm here to help you submit an engineering request. What type of request do you need?",
  "state": "active",
  "collected_fields": {}
}
```

### Send a Message

```bash
curl -X POST http://localhost:8000/chat/message \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "550e8400-e29b-41d4-a716-446655440000",
    "message": "I need infrastructure provisioning"
  }'
```

### Get Session Status

```bash
curl http://localhost:8000/chat/550e8400-e29b-41d4-a716-446655440000
```

### End Session

```bash
curl -X DELETE http://localhost:8000/chat/550e8400-e29b-41d4-a716-446655440000
```

---

## 🏗️ Architecture

```
┌─────────────────────────────────────┐
│     API Layer (FastAPI Routers)     │  ← REST endpoints
├─────────────────────────────────────┤
│   Service Layer (Business Logic)    │  ← Conversation flow
├─────────────────────────────────────┤
│  LLM Integration Layer (Strategy)   │  ← Ollama client
├─────────────────────────────────────┤
│   Data Layer (MongoDB Operations)   │  ← Persistence
└─────────────────────────────────────┘
```

**Key Features:**

- ✅ **Conversational API**: Multi-turn conversations with state management
- ✅ **Privacy-Preserving Duplicate Detection**: Hash-based user identification
- ✅ **Configuration-Driven Prompts**: YAML-based prompt templates
- ✅ **Schema Evolution**: Flexible MongoDB schema with versioning
- ✅ **Local LLM**: Ollama with Llama 3.2 3B (no API keys needed)

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed design decisions.

---

## 🧪 Testing

### Run All Tests

```bash
# Unit tests
uv run pytest tests/unit/ -v --cov=src

# Integration tests
uv run pytest tests/integration/ -v

# E2E tests (requires running services)
docker-compose up -d
uv run pytest tests/e2e/ -v
```

### Test Coverage

```bash
uv run pytest --cov=src --cov-report=html
open htmlcov/index.html
```

---

## 🛠️ Development

### Local Development (without Docker)

1. **Install dependencies**

   ```bash
   # Install UV package manager
   curl -LsSf https://astral.sh/uv/install.sh | sh

   # Install project dependencies
   uv sync
   ```

2. **Start MongoDB and Ollama**

   ```bash
   docker-compose up -d mongodb ollama
   ./scripts/setup-ollama.sh
   ```

3. **Run API locally**
   ```bash
   uv run uvicorn src.main:app --reload
   ```

### Project Structure

```
rabobank-assignment/
├── src/
│   ├── api/              # FastAPI routes and schemas
│   ├── services/         # Business logic
│   ├── llm/              # LLM integration (Ollama client)
│   ├── data/             # MongoDB repositories
│   └── core/             # Configuration, exceptions
├── tests/
│   ├── unit/             # Unit tests (TDD)
│   ├── integration/      # Integration tests (mocked LLM)
│   └── e2e/              # End-to-end tests (real LLM)
├── config/
│   └── prompts.yaml      # LLM prompt templates
├── scripts/
│   └── setup-ollama.sh   # Model setup script
├── docker-compose.yml    # Service orchestration
└── Dockerfile            # API container
```

---

## 📚 API Documentation

### Interactive Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Endpoints

| Method   | Endpoint             | Description             |
| -------- | -------------------- | ----------------------- |
| `GET`    | `/health`            | Health check            |
| `POST`   | `/chat/start`        | Start new conversation  |
| `POST`   | `/chat/message`      | Send message in session |
| `GET`    | `/chat/{session_id}` | Get session details     |
| `DELETE` | `/chat/{session_id}` | End session             |

---

## 🐛 Troubleshooting

### Ollama Container Issues on macOS

**Problem**: Ollama container fails to start or has poor performance on macOS

**Cause**: Docker on macOS runs in a VM, which can cause compatibility issues with Ollama

**Solution**: Use native Ollama (see Option 2 or 3 in Quick Start)

1. Install Ollama natively: `brew install ollama`
2. Start Ollama: `ollama serve`
3. Pull model: `ollama pull llama3.2:3b`
4. Update `docker-compose.yml`:
   - Comment out the `ollama` service (lines 24-47)
   - Change API's `OLLAMA_URL` to `http://host.docker.internal:11434`
   - Remove `ollama` from API's `depends_on`
5. Start only MongoDB and API: `docker-compose up -d mongodb api`

### Model Not Found Error

**Problem**: API returns "model not found"

**Solution**:

For Docker deployment:

```bash
./scripts/setup-ollama.sh
```

For native Ollama:

```bash
ollama pull llama3.2:3b
```

### Connection Refused (Podman on macOS)

**Problem**: API can't connect to Ollama or MongoDB

**Cause**: Podman networking on macOS requires host IP instead of localhost

**Solution**: Update `docker-compose.local.yml` with your host IP

```bash
# Get your host IP
ifconfig | grep "inet " | grep -v 127.0.0.1 | head -1 | awk '{print $2}'

# Update OLLAMA_URL in docker-compose.local.yml
- OLLAMA_URL=http://192.168.x.x:11434  # Use your actual IP
```

### Ollama Slow Response

**Problem**: Responses take 10+ seconds

**Cause**: CPU-only inference (expected behavior)

**Solutions**:

- Use GPU if available (uncomment GPU section in `docker-compose.yml`)
- Use smaller model: `llama3.2:1b` (faster but less accurate)
- Accept the trade-off (local LLM = no API keys needed)

### Port Already in Use

**Problem**: Port 8000, 11434, or 27017 already in use

**Solution**: Stop conflicting services or change ports in `docker-compose.yml`

```bash
# Find process using port
lsof -i :8000

# Kill process
kill -9 <PID>
```

### Out of Memory

**Problem**: Docker crashes or system freezes

**Solution**: Increase Docker memory limit

- Docker Desktop → Settings → Resources → Memory → 8GB+

### Services Not Starting

**Problem**: `docker-compose up` fails

**Solution**: Check logs

```bash
docker-compose logs mongodb
docker-compose logs ollama
docker-compose logs api

# For Podman
podman logs ai-hub-mongodb-local
podman logs ai-hub-api-local
```

---

## 🔧 Configuration

### Environment Variables

Create `.env` file (see `.env.example`):

```bash
# Application
APP_ENV=development
LOG_LEVEL=INFO

# MongoDB
MONGODB_URL=mongodb://mongodb:27017
MONGODB_DB_NAME=ai_hub_chatbot

# Ollama
OLLAMA_URL=http://ollama:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_TIMEOUT=120

# Security
HASH_SALT=your-secure-random-salt-here

# Session
SESSION_TTL_MINUTES=30
```

### Prompt Configuration

Edit `config/prompts.yaml` to customize chatbot behavior:

```yaml
system_prompt: |
  You are an AI assistant helping collect engineering request information.
  Ask one question at a time. Be concise and professional.

fields_to_collect:
  - request_type: "What type of request? (infrastructure-provisioning, service-deployment, etc.)"
  - environment: "Which environment? (development, staging, production)"
  - justification: "What is the business justification?"
  - requester_name: "Your full name?"
  - employee_id: "Your employee ID?"
```

---

## 📊 Performance

### Expected Response Times

| Operation     | Time    | Notes               |
| ------------- | ------- | ------------------- |
| Health check  | < 10ms  | No LLM call         |
| Start session | < 100ms | No LLM call         |
| Send message  | 5-15s   | LLM inference (CPU) |
| Get session   | < 50ms  | MongoDB query       |

### Optimization Tips

1. **Use GPU**: 10x faster inference (0.5-1s per response)
2. **Smaller model**: `llama3.2:1b` is 2x faster
3. **Optimize prompts**: Fewer tokens = faster responses
4. **Connection pooling**: Already implemented (Motor async driver)

---

## 🔒 Security Considerations

### Current Implementation (Demo)

- ✅ **Privacy**: PII hashed before storage (SHA-256 + salt)
- ✅ **Input validation**: Pydantic models
- ✅ **Error handling**: No sensitive data in errors
- ⚠️ **No authentication**: Open API (demo only)

### Production Enhancements

For production deployment, add:

- 🔐 API authentication (OAuth2/JWT)
- 🔐 HTTPS/TLS encryption
- 🔐 Rate limiting
- 🔐 Audit logging
- 🔐 MongoDB authentication
- 🔐 Network isolation

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed production considerations.

---

## 📝 Assignment Context

This project is a technical assignment for an AI Hub engineering position. Key requirements:

- ✅ Conversational REST API
- ✅ Session management
- ✅ Privacy-preserving duplicate detection
- ✅ Configuration-driven prompts
- ✅ NoSQL persistence (MongoDB)
- ✅ Containerized deployment (Docker)
- ✅ Build script and tests
- ✅ Comprehensive documentation

**Design Principles:**

- **Pragmatic over perfect**: Working solution within 5-day timeline
- **Evaluator-centric**: Easy setup, clear documentation
- **Production-aware**: Documented trade-offs and enhancements

---

## 🤝 Contributing

This is an assignment project, but feedback is welcome!

### Code Quality

```bash
# Linting
uv run ruff check .

# Formatting
uv run ruff format .

# Type checking
uv run mypy src/
```

---

## 📄 License

This project is created for educational purposes as part of a technical assignment.

---

**Made with ❤️ using FastAPI, MongoDB, and Ollama**
