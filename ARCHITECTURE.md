# System Architecture - AI Hub Engineering Request Chatbot

## Executive Summary

This document outlines the architecture for a REST-based backend service that uses an LLM-powered chatbot to collect engineering request information through structured conversations. The system prioritizes **pragmatic simplicity**, **evaluator experience**, and **production-ready patterns** within a 5-day development timeline.

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Architectural Decisions](#architectural-decisions)
3. [Technology Stack](#technology-stack)
4. [System Components](#system-components)
5. [Data Flow](#data-flow)
6. [Privacy-Preserving Duplicate Detection](#privacy-preserving-duplicate-detection)
7. [Database Schema Design](#database-schema-design)
8. [Testing Strategy](#testing-strategy)
9. [Deployment Architecture](#deployment-architecture)
10. [Trade-offs and Future Enhancements](#trade-offs-and-future-enhancements)

---

## System Overview

### Core Requirements

- **Conversational REST API**: Guide users through structured conversations
- **Session Management**: Maintain conversation state across multiple interactions
- **Privacy-Preserving Duplicate Detection**: Detect similar requests without exposing PII
- **Configuration-Driven Prompts**: Flexible chatbot behavior via configuration files
- **NoSQL Persistence**: Store requests with schema flexibility
- **Containerized Deployment**: Docker-based setup for easy evaluation

### Design Principles

1. **Pragmatic Over Perfect**: Deliver working features over architectural purity
2. **Evaluator-Centric**: Optimize for easy setup and demonstration
3. **Production-Aware**: Document production considerations without over-engineering
4. **Test-Driven for Stability**: TDD for business logic, iterate-then-test for LLM integration

---

## Architectural Decisions

### 1. LLM Provider: Ollama (Local)

**Decision**: Use Ollama with Llama 3.2 3B model running in Docker container

**Rationale**:

- ✅ **Zero External Dependencies**: Fully self-contained, no API keys required
- ✅ **Evaluator-Friendly**: Works offline, no account creation needed
- ✅ **Privacy**: No data leaves local environment
- ✅ **Demonstrates Infrastructure Skills**: Shows ability to handle complex Docker setups

**Trade-offs Accepted**:

- ❌ **Slower Inference**: 5-15 seconds per response on CPU (vs <1s with cloud APIs)
- ❌ **Larger Image Size**: ~4-6GB total (Ollama + model)
- ❌ **Memory Requirements**: 4-6GB RAM needed

**Mitigation Strategies**:

- Use lightweight model (Llama 3.2 3B instead of 7B/13B)
- Document performance expectations in README
- Provide instructions for native Ollama on Apple Silicon for better performance
- Design prompts to minimize back-and-forth (fewer LLM calls)

**Alternative Considered**: Groq Cloud API

- **Why Not Chosen**: Requires evaluator to create account and manage API keys
- **Future Enhancement**: Easy to swap via Strategy pattern (documented in code)

---

### 2. Database: MongoDB (NoSQL)

**Decision**: Single MongoDB instance for all data storage

**Rationale**:

- ✅ **Assignment Requirement**: Explicitly requested NoSQL database
- ✅ **Schema Flexibility**: Supports evolving prompt requirements
- ✅ **Document Model**: Natural fit for storing conversation data
- ✅ **TTL Indexes**: Built-in session expiration

**What We Store**:

- **Sessions Collection**: Active conversation state with TTL
- **Requests Collection**: Completed engineering requests
- **Duplicate Hashes Collection**: Privacy-preserving user identifiers

**Why Not PostgreSQL**:

- Assignment specifies NoSQL
- Would provide better ACID guarantees and query performance
- Documented as production consideration

**Why Not Redis + MongoDB (Polyglot Persistence)**:

- Over-engineering for 5-day timeline
- MongoDB with proper indexes is sufficient for session management
- Adds complexity without clear benefit for demo

---

### 3. Architecture Pattern: Layered Architecture with Async I/O

**Decision**: Clean separation of concerns with FastAPI's async capabilities

**Layers**:

```
┌─────────────────────────────────────┐
│     API Layer (FastAPI Routers)     │  ← REST endpoints, request validation
├─────────────────────────────────────┤
│   Service Layer (Business Logic)    │  ← Conversation flow, duplicate detection
├─────────────────────────────────────┤
│  LLM Integration Layer (Strategy)   │  ← Prompt management, LLM abstraction
├─────────────────────────────────────┤
│   Data Layer (MongoDB Operations)   │  ← Database queries, session management
└─────────────────────────────────────┘
```

**Why Not Event-Driven**:

- Synchronous request/response pattern (user waits for chatbot)
- No need for message queues (RabbitMQ/Kafka)
- Async/await provides sufficient I/O efficiency
- Avoids over-engineering

**Dependency Injection**:

- FastAPI's native DI for clean testing
- Easy to mock services in unit tests

---

### 4. Testing Strategy: Hybrid TDD Approach

**Decision**: TDD for stable components, iterate-then-test for LLM integration

**Test Pyramid**:

```
        ┌──────────┐
        │   E2E    │  ← 1 test with real Ollama (slow but proves it works)
        └──────────┘
       ┌────────────┐
       │Integration │  ← Mocked LLM, real MongoDB (fast, reliable)
       └────────────┘
      ┌──────────────┐
      │  Unit Tests  │  ← Business logic, data layer (TDD approach)
      └──────────────┘
```

**Rationale**:

- **Unit Tests (TDD)**: Write first for data layer, session management, duplicate detection
- **Integration Tests**: Mock LLM responses based on real behavior after manual testing
- **E2E Test**: One complete flow with real Ollama to prove system works

**Why Not Pure TDD**:

- LLM responses are non-deterministic
- Prompt engineering requires iteration
- Writing tests first for LLM would waste time on brittle mocks

---

## Technology Stack

### Core Technologies

| Component             | Technology       | Version | Justification                           |
| --------------------- | ---------------- | ------- | --------------------------------------- |
| **Package Manager**   | UV               | Latest  | 10-100x faster than pip, modern tooling |
| **Backend Framework** | FastAPI          | 0.115+  | Async support, auto-docs, modern Python |
| **LLM Provider**      | Ollama           | Latest  | Self-contained, no API keys             |
| **LLM Model**         | Llama 3.2 3B     | Latest  | Fast inference, good quality            |
| **Database**          | MongoDB          | 7.0+    | NoSQL requirement, flexible schema      |
| **Python**            | 3.11+            | Latest  | Performance, type hints                 |
| **Testing**           | pytest + httpx   | Latest  | Async test support                      |
| **Containerization**  | Docker + Compose | Latest  | Easy deployment                         |

### Package Management: UV

**Decision**: Use UV as the Python package manager

**Benefits**:

- ✅ **10-100x faster** than pip for dependency resolution and installation
- ✅ **Reproducible builds** with `uv.lock` file (like package-lock.json)
- ✅ **Built-in virtual environment** management
- ✅ **Better dependency resolution** algorithm (handles conflicts better)
- ✅ **Modern tooling** (shows up-to-date Python practices)
- ✅ **Single tool** for project management (replaces pip, venv, pip-tools)

**Setup**:

```bash
# Install UV
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create project with pyproject.toml
uv init

# Add dependencies
uv add fastapi motor pydantic ollama pytest httpx

# Install all dependencies
uv sync

# Run commands in UV environment
uv run pytest
uv run uvicorn app.main:app
```

**Why UV over pip**:

- Faster CI/CD builds (critical for Docker image building)
- Lock file ensures exact same dependencies across environments
- Better for evaluators (faster setup time)

### Key Python Libraries

- **fastapi**: Modern async web framework with automatic OpenAPI docs
- **motor**: Async MongoDB driver (works with FastAPI's async/await)
- **pydantic**: Data validation and settings management
- **pydantic-settings**: Environment variable management (replaces python-dotenv)
- **ollama**: Official Ollama Python client library
- **pytest**: Testing framework
- **pytest-asyncio**: Async test support for FastAPI
- **httpx**: Async HTTP client for testing API endpoints
- **ruff**: Fast Python linter and formatter (replaces flake8, black, isort)

---

## System Components

### 1. API Layer

**Responsibilities**:

- Expose REST endpoints
- Request/response validation
- Error handling and HTTP status codes

**Key Endpoints**:

```
POST   /api/v1/chat/start          → Start new conversation session
POST   /api/v1/chat/message        → Send message in active session
GET    /api/v1/chat/session/{id}   → Get session status
DELETE /api/v1/chat/session/{id}   → End session early
GET    /api/v1/health              → Health check
```

**Technologies**: FastAPI routers, Pydantic models

---

### 2. Service Layer

**Responsibilities**:

- Conversation flow orchestration
- Business logic (duplicate detection, validation)
- Session lifecycle management

**Key Services**:

```python
class ConversationService:
    """Orchestrates conversation flow"""
    async def start_conversation() -> Session
    async def process_message() -> Response
    async def check_completion() -> bool

class DuplicateDetectionService:
    """Privacy-preserving duplicate detection"""
    async def check_duplicate() -> Optional[DuplicateMatch]
    async def confirm_proceed() -> bool

class SessionService:
    """Session lifecycle management"""
    async def create_session() -> Session
    async def get_session() -> Session
    async def update_session() -> Session
    async def expire_session() -> None
```

---

### 3. LLM Integration Layer

**Responsibilities**:

- Abstract LLM provider details
- Prompt template management
- Response parsing and validation

**Design Pattern**: Strategy Pattern

```python
class LLMClient(ABC):
    """Abstract LLM interface"""
    @abstractmethod
    async def chat(self, messages: List[Message]) -> str:
        pass

class OllamaClient(LLMClient):
    """Ollama implementation"""
    async def chat(self, messages: List[Message]) -> str:
        # Call Ollama API
        pass

class PromptManager:
    """Load and manage prompt templates"""
    def load_prompts() -> Dict[str, str]
    def get_system_prompt() -> str
    def get_extraction_prompt() -> str
```

**Configuration**: YAML file for prompts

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

### 4. Data Layer

**Responsibilities**:

- MongoDB CRUD operations
- Index management
- Query optimization

**Collections**:

```python
# Sessions Collection
{
    "_id": ObjectId,
    "session_id": "uuid",
    "user_hash": "sha256_hash",  # Privacy-preserving identifier
    "state": "active|completed|expired",
    "collected_data": {
        "request_type": "infrastructure-provisioning",
        "environment": "production",
        # ... other fields
    },
    "conversation_history": [
        {"role": "assistant", "content": "..."},
        {"role": "user", "content": "..."}
    ],
    "created_at": ISODate,
    "expires_at": ISODate,  # TTL index
    "updated_at": ISODate
}

# Requests Collection
{
    "_id": ObjectId,
    "request_id": "uuid",
    "user_hash": "sha256_hash",  # For duplicate detection
    "request_data": {
        # Flexible schema - adapts to prompt changes
    },
    "metadata": {
        "prompt_version": "v1.0",
        "created_at": ISODate,
        "session_id": "uuid"
    }
}

# Duplicate Hashes Collection (Optional - for optimization)
{
    "_id": ObjectId,
    "user_hash": "sha256_hash",
    "request_fingerprints": [
        {
            "request_type": "infrastructure-provisioning",
            "environment": "production",
            "keywords": ["database", "scaling"],
            "created_at": ISODate
        }
    ]
}
```

**Indexes**:

- `sessions.session_id` (unique)
- `sessions.expires_at` (TTL index for auto-cleanup)
- `requests.user_hash` (for duplicate detection)
- `requests.metadata.created_at` (for queries)

---

## Data Flow

### 1. Start Conversation

```
User → POST /api/v1/chat/start
  ↓
API Layer: Create session request
  ↓
Service Layer: SessionService.create_session()
  ↓
Data Layer: Insert into sessions collection
  ↓
LLM Layer: Get initial greeting from prompt config
  ↓
Response: { session_id, message: "Hello! What type of request..." }
```

### 2. Process Message

```
User → POST /api/v1/chat/message { session_id, message }
  ↓
API Layer: Validate session exists
  ↓
Service Layer: ConversationService.process_message()
  ↓
  ├─→ Load session from MongoDB
  ├─→ Add user message to history
  ├─→ LLM Layer: Generate response
  ├─→ Parse response for extracted data
  ├─→ Check if all fields collected
  │   ↓
  │   If complete:
  │   ├─→ DuplicateDetectionService.check_duplicate()
  │   │   ↓
  │   │   If duplicate found:
  │   │   └─→ Ask for confirmation
  │   │
  │   If confirmed or no duplicate:
  │   ├─→ Save to requests collection
  │   └─→ Mark session as completed
  │
  └─→ Update session in MongoDB
  ↓
Response: { message, session_state, collected_fields }
```

### 3. Duplicate Detection Flow

```
ConversationService detects all fields collected
  ↓
DuplicateDetectionService.check_duplicate()
  ↓
1. Hash user identity (name + employee_id)
   normalized_name = name.lower().strip().replace(" ", "")
   user_hash = sha256(f"{normalized_name}:{employee_id}")
  ↓
2. Query MongoDB for requests with same user_hash
  ↓
3. For each previous request:
   ├─→ Extract fingerprint (type, env, keywords)
   ├─→ Ask LLM: "Are these requests similar?"
   │   Prompt: "Compare these two requests and determine similarity"
   └─→ If LLM says "similar" → return duplicate match
  ↓
4. If duplicate found:
   └─→ Return to conversation with confirmation question
       "We found a similar request from you. Proceed anyway?"
  ↓
5. User confirms → Save request
   User declines → End conversation
```

---

## Privacy-Preserving Duplicate Detection

### Challenge

Detect duplicate requests from the same person WITHOUT exposing PII (name, employee ID, contact details) in queries or logs.

### Solution: Hash-Based Identity + LLM Similarity

**Step 1: Privacy-Preserving User Identity**

```python
def create_user_hash(name: str, employee_id: str) -> str:
    """Create deterministic hash for user identity

    Note: We hash both name and employee_id as per assignment requirements.
    The assignment explicitly asks to collect both fields from the user.

    Trade-off: Since name is user-entered, it's subject to typos/variations.
    In production, name and employee_id would come from SSO/identity service,
    eliminating this issue. For this demo, we normalize name to handle common
    variations (case, whitespace).

    Alternative considered: Hash employee_id only (more reliable, simpler).
    Decision: Follow assignment requirement to collect both fields.
    """
    # Normalize name to handle common typos/variations
    # - Convert to lowercase (handles "John" vs "john")
    # - Strip whitespace (handles " John Smith " vs "John Smith")
    # - Remove internal spaces (handles "JohnSmith" vs "John Smith")
    normalized_name = name.lower().strip().replace(" ", "")

    # Normalize employee ID (typically more consistent, but just in case)
    normalized_id = employee_id.strip().upper()

    # Hash with salt (stored in environment variable)
    salt = os.getenv("HASH_SALT")
    combined = f"{normalized_name}:{normalized_id}:{salt}"

    return hashlib.sha256(combined.encode()).hexdigest()
```

**Production Consideration**:
In a production environment, user identity would come from an SSO/identity provider (e.g., OAuth, SAML), eliminating typo issues. The hash would be based on a stable user ID from the identity system, not user-entered text.

**Step 2: Request Fingerprint**

```python
def create_request_fingerprint(request_data: dict) -> dict:
    """Extract non-PII features for similarity matching"""
    return {
        "request_type": request_data["request_type"],
        "environment": request_data["environment"],
        "keywords": extract_keywords(request_data["justification"])
    }
```

**Step 3: LLM-Assisted Similarity**

```python
async def check_similarity(current: dict, previous: dict) -> bool:
    """Use LLM to determine if requests are similar"""
    prompt = f"""
    Compare these two engineering requests and determine if they are similar:

    Request 1:
    - Type: {previous['request_type']}
    - Environment: {previous['environment']}
    - Keywords: {', '.join(previous['keywords'])}

    Request 2:
    - Type: {current['request_type']}
    - Environment: {current['environment']}
    - Keywords: {', '.join(current['keywords'])}

    Answer with only 'SIMILAR' or 'DIFFERENT'.
    """

    response = await llm_client.chat([{"role": "user", "content": prompt}])
    return "SIMILAR" in response.upper()
```

### Why This Works

- ✅ **Privacy**: Only hashes stored, never raw PII
- ✅ **Semantic Matching**: LLM handles variations in wording
- ✅ **No Vector DB**: Uses existing LLM, no additional infrastructure
- ✅ **Explainable**: Clear logic for evaluators to understand
- ✅ **Extensible**: Can add vector embeddings later if needed

### Trade-offs

- ⚠️ **Hash Brittleness**: Typos in name/ID create different hashes
  - **Mitigation**: Normalize before hashing (lowercase, trim, remove spaces)
- ⚠️ **LLM Cost**: Extra LLM call per duplicate check
  - **Mitigation**: Only check when all fields collected (once per conversation)
- ⚠️ **False Negatives**: Might miss some duplicates
  - **Acceptable**: Better than exposing PII

---

## Database Schema Design

### Schema Evolution Strategy

**Challenge**: Prompts may change, adding/removing fields. Historical data must be preserved.

**Solution**: Flexible Document Schema with Versioning

```python
# Request Document Structure
{
    "request_id": "uuid",
    "user_hash": "sha256_hash",

    # Flexible data - adapts to prompt changes
    "request_data": {
        # Any fields collected based on current prompt
        "request_type": "...",
        "environment": "...",
        # New fields added in future prompts appear here
    },

    # Metadata tracks schema version
    "metadata": {
        "prompt_version": "v1.0",  # Links to prompt config version
        "schema_version": "1.0",
        "created_at": ISODate,
        "session_id": "uuid"
    }
}
```

**Benefits**:

- ✅ Old requests remain valid when prompt changes
- ✅ Can query by prompt_version to handle different schemas
- ✅ No migrations needed for schema changes
- ✅ Historical data preserved

**Query Example**:

```python
# Get all requests regardless of schema version
requests = await db.requests.find({"user_hash": user_hash})

# Get only requests from current prompt version
requests = await db.requests.find({
    "user_hash": user_hash,
    "metadata.prompt_version": "v1.0"
})
```

---

## Testing Strategy

### Test Pyramid

**Unit Tests (TDD Approach)**:

- Data layer CRUD operations
- Session management logic
- Hash generation and normalization
- Request fingerprint extraction
- **Coverage Target**: 80%+

**Integration Tests (Mocked LLM)**:

- API endpoints with mocked LLM responses
- Conversation flow with predefined responses
- Duplicate detection logic
- Session expiration
- **Coverage Target**: Key user flows

**E2E Test (Real LLM)**:

- One complete conversation flow
- Start → collect all fields → duplicate check → save
- Uses real Ollama (slow but proves it works)
- **Coverage Target**: Happy path

### Test Structure

```
tests/
├── unit/
│   ├── test_data_layer.py          # MongoDB operations
│   ├── test_session_service.py     # Session management
│   ├── test_duplicate_detection.py # Hash + similarity logic
│   └── test_prompt_manager.py      # Prompt loading
├── integration/
│   ├── test_api_endpoints.py       # FastAPI routes
│   ├── test_conversation_flow.py   # Full conversation with mocked LLM
│   └── test_duplicate_workflow.py  # Duplicate detection flow
└── e2e/
    └── test_complete_flow.py        # Real Ollama, real MongoDB
```

### Mocking Strategy

```python
# Mock LLM responses based on real behavior
@pytest.fixture
def mock_llm_client():
    client = Mock(spec=LLMClient)
    client.chat.side_effect = [
        "What type of request do you need?",
        "Which environment?",
        "What is the business justification?",
        # ... predefined responses
    ]
    return client

# Integration test with mocked LLM
async def test_conversation_flow(mock_llm_client):
    service = ConversationService(llm_client=mock_llm_client)
    session = await service.start_conversation()

    response = await service.process_message(
        session.session_id,
        "I need infrastructure provisioning"
    )

    assert response.message == "Which environment?"
    assert session.collected_data["request_type"] == "infrastructure-provisioning"
```

---

## Deployment Architecture

### Docker Compose Setup

```yaml
version: "3.8"

services:
  # FastAPI Application
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - MONGODB_URL=mongodb://mongodb:27017
      - OLLAMA_URL=http://ollama:11434
      - HASH_SALT=${HASH_SALT}
    depends_on:
      - mongodb
      - ollama
    volumes:
      - ./prompts:/app/prompts # Mount prompt configs

  # MongoDB Database
  mongodb:
    image: mongo:7.0
    ports:
      - "27017:27017"
    volumes:
      - mongodb_data:/data/db

  # Ollama LLM Service
  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    # Pull model on startup
    command: >
      sh -c "ollama serve & 
             sleep 5 && 
             ollama pull llama3.2:3b &&
             wait"

volumes:
  mongodb_data:
  ollama_data:
```

### Build Script

```bash
#!/bin/bash
# build.sh - Install → Build → Test → Package

set -e  # Exit on error

echo "=== Installing Dependencies ==="
pip install -r requirements.txt

echo "=== Running Linter ==="
ruff check .

echo "=== Running Type Checker ==="
mypy src/

echo "=== Running Unit Tests ==="
pytest tests/unit/ -v --cov=src --cov-report=term-missing

echo "=== Running Integration Tests ==="
pytest tests/integration/ -v

echo "=== Building Docker Image ==="
docker build -t ai-hub-chatbot:latest .

echo "=== Running E2E Tests ==="
docker-compose up -d
sleep 10  # Wait for services to start
pytest tests/e2e/ -v
docker-compose down

echo "=== Build Complete ==="
echo "Run with: docker-compose up"
```

### Performance Considerations

**Ollama Performance**:

- **CPU-only inference**: 5-15 seconds per response
- **Model size**: Llama 3.2 3B (~2GB)
- **Memory usage**: 4-6GB RAM
- **Mitigation**: Use smallest viable model, optimize prompts

**MongoDB Performance**:

- **Indexes**: session_id, user_hash, expires_at (TTL)
- **Connection pooling**: Motor async driver
- **Query optimization**: Project only needed fields

**API Performance**:

- **Async I/O**: FastAPI async handlers
- **Connection pooling**: Reuse MongoDB connections
- **Timeout handling**: Set reasonable timeouts for LLM calls

---

## Trade-offs and Future Enhancements

### Current Trade-offs

| Trade-off                     | Decision             | Rationale                                       |
| ----------------------------- | -------------------- | ----------------------------------------------- |
| **Ollama vs Cloud API**       | Ollama (local)       | Self-contained, no API keys, evaluator-friendly |
| **Single DB vs Polyglot**     | MongoDB only         | Sufficient for demo, avoid over-engineering     |
| **Pure TDD vs Hybrid**        | Hybrid approach      | Pragmatic for LLM uncertainty                   |
| **Vector DB for duplicates**  | LLM-based similarity | No additional infrastructure needed             |
| **Event-driven architecture** | Synchronous API      | Matches use case, simpler                       |

### Production Enhancements

**If this were a production system, we would add**:

1. **Performance**:
   - Redis for session caching (sub-second lookups)
   - Cloud LLM API (Groq/OpenAI) for faster inference
   - Vector database (Qdrant) for semantic duplicate detection
   - CDN for static assets

2. **Scalability**:
   - Horizontal scaling with load balancer
   - MongoDB replica set for high availability
   - Message queue for async processing (if needed)
   - Rate limiting and request throttling

3. **Security**:
   - API authentication (OAuth2/JWT)
   - Encryption at rest for sensitive data
   - Audit logging for compliance
   - Input sanitization and validation
   - HTTPS/TLS for all connections

4. **Observability**:
   - Structured logging (JSON format)
   - Metrics (Prometheus + Grafana)
   - Distributed tracing (OpenTelemetry)
   - Error tracking (Sentry)
   - Performance monitoring (APM)

5. **Reliability**:
   - Circuit breakers for LLM calls
   - Retry logic with exponential backoff
   - Graceful degradation (fallback responses)
   - Health checks and readiness probes
   - Automated backups

6. **Development**:
   - CI/CD pipeline (GitHub Actions)
   - Automated deployment (Kubernetes)
   - Feature flags for gradual rollout
   - A/B testing for prompt optimization
   - Staging environment

### Documented Alternatives

**LLM Provider Swap**:

```python
# Easy to switch to Groq Cloud
# 1. Update docker-compose.yml: Remove ollama service
# 2. Update .env: Add GROQ_API_KEY
# 3. Update config: LLM_PROVIDER=groq
# 4. Code already supports Strategy pattern - no changes needed
```

**Vector Database for Duplicates**:

```python
# Future enhancement: Use embeddings for better similarity
# 1. Add Qdrant service to docker-compose.yml
# 2. Generate embeddings for request descriptions
# 3. Use cosine similarity for duplicate detection
# 4. Fallback to current hash-based approach if vector DB fails
```

---

## Conclusion

This architecture balances **pragmatic simplicity** with **production-ready patterns**:

- ✅ **Evaluator-Friendly**: Self-contained, no API keys, clear documentation
- ✅ **Production-Aware**: Documented trade-offs and enhancement paths
- ✅ **Testable**: Clear separation of concerns, comprehensive test strategy
- ✅ **Maintainable**: Clean code, layered architecture, configuration-driven
- ✅ **Extensible**: Strategy pattern for LLM, flexible schema for evolution

**Key Success Metrics**:

- Working demo in <5 minutes (docker-compose up)
- All functional requirements met
- Comprehensive tests (unit + integration + E2E)
- Clear documentation of decisions and trade-offs
- Code quality suitable for production (with documented enhancements)

---

**Document Version**: 1.0  
**Last Updated**: 2026-06-25  
**Author**: Dimitris Azas  
**Assignment**: AI Hub Engineering Request Chatbot
