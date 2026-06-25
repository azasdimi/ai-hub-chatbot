# Request Model Documentation

## Overview

The **Request** model represents a **completed engineering request** that has been successfully collected through the chatbot conversation and permanently saved to the database.

---

## Session → Request Transition

### When Does a Session Become a Request?

A **Session** becomes a **Request** when **ALL** of the following conditions are met:

1. ✅ **All Required Fields Collected**
   - request_type
   - environment
   - justification
   - requester_name
   - employee_id

2. ✅ **Duplicate Detection Passed**
   - Either: No similar request found
   - Or: Similar request found BUT user confirmed to proceed

3. ✅ **User Confirmation Received** (if duplicate detected)
   - User explicitly says "yes" or "proceed" when asked about duplicate

### Transition Flow

```
Conversation Complete (all fields collected)
    ↓
Run Duplicate Detection
    ↓
    ├─→ No Duplicate Found
    │   ↓
    │   Create Request immediately
    │   ↓
    │   Mark Session as COMPLETED
    │
    └─→ Duplicate Found
        ↓
        Ask User: "Similar request found. Proceed anyway?"
        ↓
        ├─→ User Confirms ("yes", "proceed", etc.)
        │   ↓
        │   Create Request
        │   ↓
        │   Mark Session as COMPLETED
        │
        └─→ User Declines ("no", "cancel", etc.)
            ↓
            Do NOT create Request
            ↓
            Mark Session as COMPLETED (without saving request)
```

---

## Session vs Request

### Session (Temporary)

- **Purpose**: Track active conversation
- **Lifecycle**: Created → Active → Completed → Auto-deleted (TTL)
- **Contains**:
  - Conversation history (all messages)
  - Partially collected data
  - Session state (active/completed/expired)
- **Storage**: `sessions` collection
- **Duration**: 30 minutes (configurable via `SESSION_TTL_MINUTES`)
- **Size**: Large (includes full conversation)

### Request (Permanent)

- **Purpose**: Store completed engineering request
- **Lifecycle**: Created once → Stored forever
- **Contains**:
  - Final collected data only
  - User hash (for duplicate detection)
  - Metadata (version, timestamps)
- **Storage**: `requests` collection
- **Duration**: Permanent (for historical records, compliance, analytics)
- **Size**: Small (only final data, no conversation history)

---

## Request Document Structure

```python
{
    # Unique identifier
    "request_id": "550e8400-e29b-41d4-a716-446655440000",

    # Privacy-preserving user identifier (SHA-256 hash)
    "user_hash": "a1b2c3d4e5f6...",  # Hash of (name + employee_id + salt)

    # The actual request data (flexible schema)
    "request_data": {
        "request_type": "infrastructure-provisioning",
        "environment": "production",
        "justification": "Need PostgreSQL database for new microservice",
        "requester_name": "John Smith",  # Stored in plain text
        "employee_id": "EMP12345"        # Stored in plain text
        # Future fields can be added here without breaking old records
    },

    # Metadata for tracking and schema evolution
    "metadata": {
        "prompt_version": "v1.0",        # Which prompt config was used
        "schema_version": "1.0",         # Data format version
        "created_at": "2024-06-25T16:00:00Z",
        "session_id": "original-session-uuid"  # Link back to original session
    }
}
```

---

## Key Design Decisions

### 1. Flexible Schema (`request_data` as dict)

**Problem**: Prompt configuration may change over time

- Today: 5 fields (type, env, justification, name, id)
- Tomorrow: 7 fields (add priority, deadline, cost_center)
- Next month: Different fields entirely

**Solution**: Store as flexible JSON document

- Old requests remain valid
- New fields don't break old records
- Track version in `metadata.prompt_version`

**Example Evolution**:

```python
# Version 1.0 (current)
"request_data": {
    "request_type": "...",
    "environment": "...",
    "justification": "...",
    "requester_name": "...",
    "employee_id": "..."
}

# Version 2.0 (future)
"request_data": {
    "request_type": "...",
    "environment": "...",
    "justification": "...",
    "requester_name": "...",
    "employee_id": "...",
    "priority": "high",        # NEW FIELD
    "deadline": "2024-07-01",  # NEW FIELD
    "cost_center": "CC-1234"   # NEW FIELD
}
```

Both versions coexist in the same collection!

### 2. User Hash for Privacy-Preserving Duplicate Detection

**Problem**: Need to find previous requests from same user WITHOUT exposing PII in queries

**Solution**: Store SHA-256 hash of (name + employee_id + salt)

**Benefits**:

- ✅ Can query by user without exposing name/ID
- ✅ Deterministic (same user = same hash)
- ✅ One-way (can't reverse hash to get name)
- ✅ Salted (adds security)

**Trade-off**:

- ⚠️ Typos in name create different hashes
- **Mitigation**: Normalize before hashing (lowercase, trim, remove spaces)
- **Production**: Would use SSO user ID instead of user-entered name

### 3. Metadata Tracking

**Purpose**: Schema evolution and auditability

**Fields**:

- `prompt_version`: Know which prompt configuration collected this data
- `schema_version`: Handle data format changes
- `created_at`: When request was created
- `session_id`: Trace back to original conversation (for debugging)

**Use Cases**:

- Query only requests from current prompt version
- Migrate old data when schema changes
- Audit trail for compliance
- Debug issues by reviewing original session

### 4. Permanent Storage

**Why**: Business requirements and compliance

- Historical record of all requests
- Audit trail for security/compliance
- Analytics and reporting
- Trend analysis

**Contrast with Sessions**:

- Sessions are temporary (30 min TTL)
- Requests are permanent (no TTL)

---

## Usage in the System

### 1. Creating a Request (After Conversation Completes)

```python
# In ConversationService.finalize_request()

# Step 1: Create user hash
user_hash = create_user_hash(
    name=session.collected_data["requester_name"],
    employee_id=session.collected_data["employee_id"]
)

# Step 2: Create request document
request = RequestDocument(
    request_id=str(uuid.uuid4()),
    user_hash=user_hash,
    request_data=session.collected_data,  # All collected fields
    metadata=RequestMetadata(
        prompt_version="v1.0",
        schema_version="1.0",
        created_at=datetime.utcnow(),
        session_id=session.session_id
    )
)

# Step 3: Save permanently
await request_repository.create(request)

# Step 4: Mark session as completed
session.mark_completed()
await session_repository.update(session)
```

### 2. Duplicate Detection (Before Creating Request)

```python
# In DuplicateDetectionService.check_duplicate()

# Step 1: Create user hash from current session
user_hash = create_user_hash(
    name=session.collected_data["requester_name"],
    employee_id=session.collected_data["employee_id"]
)

# Step 2: Find previous requests from same user
previous_requests = await request_repository.get_by_user_hash(
    user_hash=user_hash,
    limit=10  # Check last 10 requests
)

# Step 3: Compare with each previous request
for prev_request in previous_requests:
    is_similar = await llm_similarity_check(
        current=session.collected_data,
        previous=prev_request.request_data
    )

    if is_similar:
        # Return duplicate info (don't expose PII!)
        return DuplicateMatch(
            found=True,
            request_type=prev_request.request_data["request_type"],
            environment=prev_request.request_data["environment"],
            created_at=prev_request.metadata.created_at
        )

# No duplicates found
return DuplicateMatch(found=False)
```

### 3. Querying Requests (For Analytics/Reporting)

```python
# Get all requests for a user (by hash)
user_requests = await request_repository.get_by_user_hash(user_hash)

# Get requests by type
infra_requests = await request_repository.get_by_type(
    request_type="infrastructure-provisioning"
)

# Get recent requests
recent = await request_repository.get_recent(
    limit=100,
    days=30
)

# Get requests by environment
prod_requests = await request_repository.get_by_environment(
    environment="production"
)
```

---

## Why Separate Collections?

**Sessions** and **Requests** are stored in **separate MongoDB collections** because:

### 1. Different Lifecycles

- **Sessions**: Temporary (30 min TTL, auto-deleted)
- **Requests**: Permanent (no expiration)

### 2. Different Query Patterns

- **Sessions**: Query by `session_id` (active conversations)
- **Requests**: Query by `user_hash`, `request_type`, `created_at` (analytics)

### 3. Different Indexes

- **Sessions**:
  - `session_id` (unique)
  - `expires_at` (TTL index)
  - `state` (for filtering active sessions)
- **Requests**:
  - `user_hash` (for duplicate detection)
  - `metadata.created_at` (for time-based queries)
  - `request_data.request_type` (for filtering by type)

### 4. Different Data Size

- **Sessions**: Large (includes full conversation history)
- **Requests**: Small (only final collected data)

### 5. Different Access Patterns

- **Sessions**: High write frequency (updated on every message)
- **Requests**: Write once, read many (analytics)

---

## MongoDB Collections

### sessions Collection

```javascript
{
  "_id": ObjectId("..."),
  "session_id": "uuid",
  "user_hash": "hash",  // Set when all fields collected
  "state": "active",
  "collected_data": {...},
  "conversation_history": [...],  // LARGE
  "created_at": ISODate("..."),
  "updated_at": ISODate("..."),
  "expires_at": ISODate("...")  // TTL index
}
```

### requests Collection

```javascript
{
  "_id": ObjectId("..."),
  "request_id": "uuid",
  "user_hash": "hash",
  "request_data": {...},  // Flexible schema
  "metadata": {
    "prompt_version": "v1.0",
    "schema_version": "1.0",
    "created_at": ISODate("..."),
    "session_id": "uuid"
  }
}
```

---

## Summary

### Request Model Purpose

- ✅ Permanent storage of completed engineering requests
- ✅ Privacy-preserving duplicate detection via user_hash
- ✅ Flexible schema for evolving requirements
- ✅ Audit trail with metadata
- ✅ Separate from temporary session data

### Transition Criteria

A Session becomes a Request when:

1. All required fields are collected
2. Duplicate detection passes (no duplicate OR user confirms)
3. User confirmation received (if duplicate was found)

### Key Benefits

- **Flexibility**: Schema can evolve without breaking old data
- **Privacy**: User hash enables queries without exposing PII
- **Auditability**: Metadata tracks versions and origins
- **Performance**: Separate collections optimize for different access patterns
- **Compliance**: Permanent storage for historical records

---

**Document Version**: 1.0  
**Last Updated**: 2024-06-25  
**Related Files**:

- `src/data/models/request.py` - Request document model
- `src/data/repositories/request_repository.py` - Request CRUD operations
- `src/services/duplicate_detection.py` - Duplicate detection logic
