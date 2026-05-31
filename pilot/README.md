# Agentic Cruise Search Platform (Starter)

This repository is a practical starter for an agentic search platform that supports:

- Product search across cruises, ships, excursions, ports.
- Regular index refresh (scheduled ingestion).
- Guest behavior tracking (login and non-login/session based).
- Conversational memory through booking flow.
- Recommendation evaluation metrics.
- Optional crawl-based global search indexing.
- Natural language search API.

## 1) Quick Start

## Prerequisites

- Python 3.10+
- pip

## Setup

```bash
cd /opt/search-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

Open API docs at `http://127.0.0.1:8000/docs`.

## 2) Core Endpoints

- `POST /admin/ingest`: load local data and optional external API data.
- `POST /admin/crawl`: optional website page crawl for global search documents.
- `POST /search`: natural language-ish text search over indexed documents.
- `POST /conversation/chat`: conversational endpoint with memory summary and recommendations.
- `POST /behavior/event`: collect user behavior telemetry.
- `GET /behavior/recommendation-metrics`: recommendation evaluation metrics (CTR/assist).

## 3) Example Calls

```bash
# Search
curl -sS -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"family alaska cruise with wildlife","limit":5}' | jq

# Conversation with memory
curl -sS -X POST http://127.0.0.1:8000/conversation/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"sess-123","message":"I want an Alaska cruise for family"}' | jq

curl -sS -X POST http://127.0.0.1:8000/conversation/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"sess-123","message":"Prefer easy excursions and wildlife"}' | jq
```

## 4) Data Model (Current)

`ProductDocument` supports:

- `product_type`: `cruise | ship | excursion | port | page`
- `title`, `description`, `tags`
- `metadata` (free-form source fields)

Sample dataset is in `data/sample_products.json`.

## 5) Behavior and Identity

Use either:

- `guest_id` for logged-in users.
- `session_id` for anonymous users and lead capture.

You can stitch identities later when guest logs in (anonymous session history -> guest profile).

## 6) How This Maps to Production on AWS

This starter is intentionally simple and in-memory. For production, map components as follows:

- API + Orchestration: FastAPI service on ECS/Fargate or EKS.
- Agent runtime and tools: Amazon Bedrock AgentCore and Bedrock models.
- Vector/text index: Amazon OpenSearch Service.
- Behavioral/event stream: Kinesis -> S3 -> Glue/Athena + Redshift.
- Feature store: DynamoDB or Redis + offline store in S3.
- Conversation memory: DynamoDB (short-term) + S3/OpenSearch (long-term).
- Scheduler: EventBridge + Lambda/Step Functions for recurring ingestion/crawl jobs.
- Reco experimentation: SageMaker pipelines and A/B testing layer.

See `docs/architecture.md` for detailed flows.

## 7) Next Build Steps

1. Replace in-memory stores with OpenSearch + DynamoDB/Postgres.
2. Add embedding retrieval and hybrid ranking.
3. Add online/offline recommendation models.
4. Add consent management and PII governance.
5. Add observability and quality dashboards.
