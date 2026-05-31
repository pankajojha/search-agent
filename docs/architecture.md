# HAL Agentic Search Platform — Architecture

## Purpose

Replace and extend the static `halcruisesearch` Solr API with a conversational, AI-powered search experience that:

- Serves cruise, ship, excursion, and port data through natural language queries
- Remembers guest context across an entire booking session and across return visits
- Collects behavioral signal from both anonymous and logged-in guests for personalization and lead capture
- Evaluates and improves recommendation quality continuously

---

## Repository Layout

```
/opt/search-agent/
├── pilot/                    # Runnable local prototype — no AWS dependencies
│   ├── app/
│   │   ├── routers/          # FastAPI routes: search, conversation, behavior, admin
│   │   └── services/         # In-memory search, memory, ingestion, crawl, recommendations
│   ├── data/sample_products.json
│   └── docs/architecture.md  # Earlier design notes (superseded by this document)
│
├── shared/                   # Shared Pydantic models and AWS client factories
│   ├── models/
│   │   ├── cruise.py         # Cruise, Ship, Excursion, Port, Itinerary, CabinCategory
│   │   ├── guest.py          # GuestProfile, GuestSession, GuestPreferences
│   │   └── events.py         # BehavioralEvent, EventType enum
│   ├── config.py             # Pydantic Settings — all config from environment variables
│   └── aws_clients.py        # Cached boto3 client factories (Bedrock, DynamoDB, Kinesis, …)
│
├── services/
│   ├── ingestion/
│   │   ├── hal_connector.py  # Pages the halcruisesearch Solr API; normalises cruise docs
│   │   ├── crawler.py        # Async site crawler for ship/port/excursion content enrichment
│   │   ├── transformer.py    # Builds embed_text strings; produces OpenSearch documents
│   │   └── scheduler.py      # Lambda handler + per-job async runners (EventBridge targets)
│   │
│   ├── indexing/
│   │   ├── embeddings.py     # Titan Text Embeddings v2 (1024-dim, normalised cosine)
│   │   ├── opensearch_client.py  # SigV4-authenticated OpenSearch Serverless client
│   │   ├── index_manager.py  # Index creation with k-NN HNSW mappings for all 5 indexes
│   │   └── bulk_indexer.py   # Batched embed + bulk index pipeline (25 docs/batch)
│   │
│   ├── search/
│   │   └── search_service.py # Hybrid BM25 + k-NN search, filter DSL, facet aggregations
│   │
│   ├── agent/
│   │   ├── bedrock_agent.py  # CruiseAgent: AgentCore invoke with Converse API fallback
│   │   ├── memory_manager.py # DynamoDB session state + long-term guest profile + history
│   │   ├── prompts.py        # System prompt (funnel-stage-aware) + intent extraction prompt
│   │   └── tools/
│   │       ├── search_tool.py    # search_cruises + search_global tool wrappers + specs
│   │       └── recommend_tool.py # get_recommendations: Personalize or fallback ranking
│   │
│   ├── behavioral/
│   │   └── event_tracker.py  # Kinesis event publishing + DynamoDB lead capture
│   │
│   └── recommendations/      # Placeholder for custom reranking / SageMaker integration
│
├── api/
│   ├── main.py               # FastAPI app, CORS middleware, router registration
│   └── routes/
│       ├── search.py         # POST /api/v1/search/cruises, GET /api/v1/search/global
│       ├── agent.py          # POST /api/v1/agent/chat, GET /api/v1/agent/session/{id}
│       ├── behavioral.py     # POST /api/v1/behavioral/event, POST /api/v1/behavioral/lead
│       └── health.py         # GET /health, GET /health/deep
│
├── infra/cdk/
│   ├── app.py                # CDK entrypoint — deploys three stacks
│   └── stacks/
│       ├── search_stack.py   # OpenSearch Serverless collection + IAM roles + access policy
│       ├── behavioral_stack.py # Kinesis stream, DynamoDB tables (sessions/guests/leads), S3
│       └── agent_stack.py    # Bedrock IAM grants + EventBridge ingestion schedules + Lambda
│
├── scripts/bootstrap_indexes.py  # One-shot: create indexes + run full ingestion
├── Dockerfile                # Production API image
├── Dockerfile.pilot          # Pilot app image (no AWS)
└── docker-compose.yml        # api (port 8000) + pilot (port 8001) + redis
```

---

## System Architecture

```mermaid
flowchart TB
    subgraph Sources["Data Sources"]
        HAL_API["HAL Search API\nhalcruisesearch"]
        CRAWLER["Site Crawler\nhollandamerica.com"]
    end

    subgraph Ingestion["Ingestion Pipeline (EventBridge + Lambda)"]
        CONNECTOR["HALConnector\ncruises · ships · ports"]
        TRANSFORM["Transformer\nnormalise + build embed_text"]
    end

    subgraph Indexing["Indexing"]
        EMBED["Titan Text Embeddings v2\n1024-dim cosine"]
        OS["OpenSearch Serverless\n5 indexes · hybrid BM25 + k-NN"]
    end

    subgraph Agent["Agent Layer"]
        AGENT["CruiseAgent\nBedrock AgentCore / Converse API"]
        TOOLS["Tools\nsearch_cruises · search_global\nget_recommendations"]
        MEM["MemoryManager\nDynamoDB session + guest profile"]
    end

    subgraph Personalization["Personalization"]
        PERS["Amazon Personalize\ncampaign · user-item model"]
        REDIS["Redis\nresult caching"]
    end

    subgraph Behavior["Behavioral Pipeline"]
        TRACKER["EventTracker\n16 event types"]
        KINESIS["Kinesis Data Streams\nhal-behavioral-events"]
        S3["S3 Data Lake\nAthena / Glue analytics"]
        LEADS["DynamoDB\nhal-search-leads"]
    end

    subgraph Storage["Guest Storage"]
        SESSIONS["DynamoDB\nhal-search-sessions (TTL 4h)"]
        GUESTS["DynamoDB\nhal-search-guests (long-lived)"]
    end

    subgraph API["FastAPI (port 8000)"]
        SEARCH_RT["/search/cruises\n/search/global"]
        CHAT_RT["/agent/chat"]
        BEH_RT["/behavioral/event\n/behavioral/lead"]
    end

    subgraph UI["Booking UI"]
        WEB["hollandamerica.com\nSearch · PDP · Compare · Checkout"]
    end

    HAL_API --> CONNECTOR
    CRAWLER --> TRANSFORM
    CONNECTOR --> TRANSFORM
    TRANSFORM --> EMBED
    EMBED --> OS

    WEB --> API
    SEARCH_RT --> OS
    CHAT_RT --> AGENT
    BEH_RT --> TRACKER

    AGENT --> TOOLS
    TOOLS --> OS
    TOOLS --> PERS
    AGENT --> MEM
    MEM --> SESSIONS
    MEM --> GUESTS

    PERS --> REDIS
    OS --> REDIS

    TRACKER --> KINESIS
    TRACKER --> LEADS
    KINESIS --> S3
```

---

## Component Detail

### 1. Data Ingestion

**Source:** `https://www.hollandamerica.com/search/halcruisesearch` (Solr-compatible JSON API)

`HALConnector` paginates through the API in batches of 100 results, covering departures from today through 18 months out. It extracts:

| Entity | Source | Refresh |
|---|---|---|
| Cruises | `halcruisesearch` API, all pages | Every hour |
| Ships | Facet values from API | Every 24 hours |
| Ports | Facet values from API | Every 24 hours |
| Excursions | API (when available) + crawl | Every 6 hours |
| Site content | Site crawler (ships, destinations, offers pages) | Every 24 hours |

The `Transformer` converts each entity into a plain-text `embed_text` string optimised for the embedding model — combining name, description, region, highlights, themes, and included amenities into a single readable passage.

**Schedule:** Five independent EventBridge rules target a single Lambda function (`hal-search-ingestion`) with a `{"job": "..."}` payload. Each job can be triggered manually or on schedule independently.

---

### 2. Indexing

**Embedding model:** Amazon Titan Text Embeddings v2  
- 1024 dimensions, L2-normalised (cosine similarity)  
- Input limit: ~8192 tokens (~25,000 characters, capped in code)  
- Batch size: 25 documents (Bedrock rate limit headroom)

**OpenSearch Serverless — 5 indexes:**

| Index | Primary key | Notable fields |
|---|---|---|
| `hal-cruises` | voyage code | departure_date, region, ship_name, themes, price_from_usd, is_sale, availability |
| `hal-ships` | ship slug | gross_tonnage, guest_capacity, amenities, dining_venues |
| `hal-excursions` | excursion id | port_code, category, duration_hours, difficulty |
| `hal-ports` | port code | country, region |
| `hal-site-content` | URL | page_type, title, body_text |

All indexes use **HNSW** vector search (`nmslib`, cosine similarity, `m=24`, `ef_construction=128`) alongside standard English-language text analysis for BM25.

---

### 3. Hybrid Search

`search_service.py` runs a single OpenSearch query combining two `should` clauses:

```
score = (1 - knn_weight) × BM25_score  +  knn_weight × cosine_similarity
```

Default `knn_weight = 0.6`. This can be tuned per query type — exact ship/voyage-code queries can shift toward BM25 (0.2), while vague intent queries ("relaxing beach cruise for two") shift toward k-NN (0.8).

**Cruise filter DSL** supports:
- `region`, `ship_name`, `themes`, `departure_port` — term/terms filters
- `departure_date` range (ISO date)
- `duration_nights` range
- `price_from_usd` range
- `is_sale` boolean
- `availability` — available / limited / waitlist / sold_out

**Aggregations** always returned: regions, ships, themes, price stats, duration stats, availability counts, departure month histogram — used to drive the facet panel in the UI.

---

### 4. Agent Layer

`CruiseAgent` selects between two execution paths at startup:

```
BEDROCK_AGENT_ID set?
  Yes → AgentCore invoke_agent  (managed memory, knowledge base, action groups)
  No  → Bedrock Converse API with manual tool loop (local dev / fallback)
```

**AgentCore path** passes `sessionId` (maps to DynamoDB session) and `sessionAttributes` (guest_id, funnel_stage, page_context) per call. AgentCore handles multi-turn memory natively.

**Converse fallback** runs an agentic loop up to 5 turns:

```
user message
  → Converse API (model + tools)
  → stopReason == tool_use: execute tool(s), append results, loop
  → stopReason == end_turn: return text response
```

**Tools available to the agent:**

| Tool | Description |
|---|---|
| `search_cruises` | Hybrid cruise search with all filter parameters |
| `search_global` | Cross-index search (ships, ports, excursions, site content) |
| `get_recommendations` | Amazon Personalize campaign or fallback popular-cruise ranking |

The system prompt is funnel-stage-aware — it changes tone and guidance depending on whether the guest is in `discovery`, `compare`, `detail`, `cabin`, or `checkout`.

---

### 5. Memory Strategy

Two scopes, both backed by DynamoDB:

**Session memory** (`hal-search-sessions`, TTL 4 hours)
- Created on first chat message per session
- Tracks: `funnel_stage`, `page_context`, `conversation_turns`
- TTL auto-expires inactive sessions via DynamoDB TTL attribute

**Long-term guest profile** (`hal-search-guests`, no TTL, PITR enabled)
- Keyed by `guest_id` (anonymous UUID or merged with Mariner ID after login)
- Stores: preferences (regions, themes, cabin type, budget, party), `viewed_voyages[]`, `saved_voyages[]`, `conversation_history[]` (last 20 turns, 500 chars each)
- GSI on `mariner_id` enables identity merge on login

**Retrieval strategy (per conversation turn):**
1. Load session state from DynamoDB
2. AgentCore or Converse call includes conversation history
3. Tools pull live search results relevant to the current query
4. Agent synthesises session context + search results + long-term preferences into response

---

### 6. Behavioral Tracking

`EventTracker` publishes every guest interaction to **Kinesis Data Streams** (`hal-behavioral-events`, 2 shards) with the guest's `session_id` as the partition key.

**16 event types:**

```
page_view · search · cruise_view · cruise_compare · cruise_save · cruise_remove_save
excursion_view · excursion_add · cabin_select · filter_apply · sort_change
agent_query · agent_recommendation_click
booking_start · booking_abandon · booking_complete
lead_capture
```

**Lead capture** fires automatically on `booking_start`, `cruise_save`, and `lead_capture` events — persisting to `hal-search-leads` DynamoDB table for CRM integration. Works for both anonymous (guest_id only) and logged-in guests (mariner_id present).

**Downstream:** Kinesis → Firehose → S3 data lake → Athena/Glue for:
- Recommendation model training (Amazon Personalize dataset group)
- Null-result rate and abandonment analysis
- A/B test evaluation

---

### 7. Personalization

`get_recommendations` tool calls Amazon Personalize `GetRecommendations` with `userId = guest_id`. If a `context_voyage_id` is provided (guest is on a PDP), it uses item-to-item similarity.

When Personalize is not yet configured (`PERSONALIZE_CAMPAIGN_ARN` empty), the tool falls back to a popularity-ranked search — ensuring the agent always has something useful to recommend.

**Training data** flows from the behavioral S3 lake into a Personalize dataset group containing:
- `Interactions` — search, cruise_view, cruise_save, booking_start events
- `Items` — cruise catalog (region, ship, themes, price)
- `Users` — guest profile features

---

### 8. Identity & Lead Capture Flow

```
Guest arrives (no login)
  → New anonymous guest_id (UUID)
  → Session created in DynamoDB
  → All behavioral events tagged with guest_id

Guest saves a cruise / starts booking
  → lead_capture event fires
  → lead written to hal-search-leads with voyage_id + price

Guest logs in (Mariner Society)
  → mariner_id linked to guest_id via GSI
  → past_voyages, mariner_tier, loyalty preferences merged into profile
  → All prior anonymous history now attributed to the Mariner record
```

---

### 9. API Endpoints

Base path: `http://api:8000/api/v1`

**Search**

| Method | Path | Description |
|---|---|---|
| `POST` | `/search/cruises` | Hybrid cruise search with filters + facets |
| `GET` | `/search/global?q=...` | Cross-index global search |

**Agent**

| Method | Path | Description |
|---|---|---|
| `POST` | `/agent/chat` | Send message; returns AI response + session_id |
| `GET` | `/agent/session/{session_id}` | Retrieve session state |

**Behavioral**

| Method | Path | Description |
|---|---|---|
| `POST` | `/behavioral/event` | Track any guest interaction event |
| `POST` | `/behavioral/lead` | Capture guest contact info (email/phone) |

**Ops**

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `GET` | `/health/deep` | OpenSearch connectivity check |

---

### 10. Infrastructure (AWS CDK)

Three CDK stacks, deployed in dependency order:

**HalSearchStack**
- OpenSearch Serverless collection (`hal-search`, VECTORSEARCH type)
- Encryption + network security policies
- IAM role (`HalSearchRole`) assumed by Lambda and ECS tasks
- Data access policy granting full index CRUD to `HalSearchRole`

**HalBehavioralStack**
- Kinesis stream: `hal-behavioral-events` (2 shards, 24h retention)
- S3 data lake: `hal-search-data-lake` (intelligent tiering after 30d, expire after 2y)
- DynamoDB `hal-search-sessions` (TTL on `ttl` field, pay-per-request)
- DynamoDB `hal-search-guests` (PITR, GSI on `mariner_id`)
- DynamoDB `hal-search-leads` (PITR, GSI on `guest_id`)

**HalAgentStack** (depends on HalSearchStack)
- Attaches Bedrock + Personalize IAM policies to `HalSearchRole`
- Deploys `hal-search-ingestion` Lambda (Python 3.12, 1GB, 15min timeout)
- Five EventBridge rules targeting the Lambda:
  - Cruises: `rate(1 hour)`
  - Ships: `rate(24 hours)`
  - Ports: `rate(24 hours)`
  - Excursions: `rate(6 hours)`
  - Site crawl: `rate(24 hours)`

---

### 11. Local Development

**Pilot app** (`pilot/`, port 8001) — fully self-contained, no AWS required:
- In-memory product store loaded from `pilot/data/sample_products.json`
- Fuzzy text search (rapidfuzz)
- Simple rolling-window conversation memory
- Stub behavior event collection

Use the pilot to validate UX flows, API contracts, and UI integration before wiring AWS services.

**Production API** (`port 8000`) — requires AWS credentials:
- Mount `~/.aws` into the container (see `docker-compose.yml`)
- Needs `OPENSEARCH_ENDPOINT`, `BEDROCK_MODEL_ID` in environment
- Set `ENABLE_EXTERNAL_INGEST=false` locally to skip HAL API calls

```bash
# Start both services
docker compose up

# Run bootstrap (first time, with real AWS)
ENABLE_EXTERNAL_INGEST=true python scripts/bootstrap_indexes.py
```

---

### 12. Configuration Reference

All settings in `shared/config.py`, sourced from environment / `.env`:

| Variable | Default | Description |
|---|---|---|
| `BEDROCK_MODEL_ID` | `us.anthropic.claude-sonnet-4-6-20251101-v1:0` | LLM for conversation |
| `BEDROCK_EMBEDDING_MODEL_ID` | `amazon.titan-embed-text-v2:0` | Embedding model |
| `BEDROCK_AGENT_ID` | *(empty)* | If set, uses AgentCore; else uses Converse API |
| `OPENSEARCH_ENDPOINT` | *(empty)* | OpenSearch Serverless collection endpoint |
| `PERSONALIZE_CAMPAIGN_ARN` | *(empty)* | If empty, falls back to popular-cruise ranking |
| `ENABLE_EXTERNAL_INGEST` | `false` | Set `true` to call the HAL API |
| `ENABLE_CRAWL` | `false` | Set `true` to crawl hollandamerica.com |
| `KINESIS_BEHAVIORAL_STREAM` | `hal-behavioral-events` | Behavioral event stream name |

---

### 13. Recommendation Evaluation Metrics

Track these at minimum from the behavioral S3 lake:

| Metric | Formula |
|---|---|
| CTR | `agent_recommendation_click` / `agent_query` |
| Booking assist rate | `booking_start` / `agent_recommendation_click` |
| Null result rate | queries with `total == 0` / total queries |
| Session abandonment rate | sessions with no `booking_start` / total sessions |
| Revenue per session | booking value / sessions (phase 2, requires booking data join) |

Run A/B experiments by varying `knn_weight` (search blend), Personalize model version, and system prompt tone. Evaluation uses offline replay against the behavioral log before online rollout.

---

### 14. Security and Compliance

- All DynamoDB tables use AWS-managed encryption at rest
- OpenSearch Serverless uses AWS-owned keys (configurable to CMK)
- PII (email, phone) stored only in `hal-search-guests` and `hal-search-leads` — not in Kinesis or S3 raw event stream
- Guest consent for behavioral tracking must be captured and stored before `EventTracker` is called — enforcement point is the UI / API middleware
- DynamoDB PITR on guest and leads tables enables point-in-time recovery for privacy deletion requests
- `hal-search-sessions` TTL auto-purges session state after 4 hours of inactivity
- Crawl jobs identify as `HAL-SearchAgent/1.0 (+https://hollandamerica.com)` and cap link expansion to 50 child pages per seed

---

### 15. Phased Delivery

| Phase | Scope | Exit criteria |
|---|---|---|
| **1 — Foundation** | Pilot running, HAL API connector, OpenSearch indexes, basic Converse chat, DynamoDB session memory, behavioral events to Kinesis | All 5 indexes populated; chat returns relevant cruises; events flowing to Kinesis |
| **2 — Production retrieval** | Hybrid BM25 + k-NN search live, query rewriting, facet UI integration, null-result monitoring | Null-result rate < 5%; latency p95 < 800ms |
| **3 — Personalization** | Amazon Personalize trained on behavioral data, `get_recommendations` tool active, lead capture CRM integration | Personalize CTR > baseline fallback CTR |
| **4 — Agentic intelligence** | Bedrock AgentCore configured, cross-session memory active, funnel-stage prompt tuning, booking flow handoff | Agent can guide guest from discovery to cabin selection in one session |
| **5 — Optimization** | A/B experimentation framework, automated relevance tuning, SageMaker reranking endpoint, recommendation quality dashboard | Booking assist rate improving week-over-week |
