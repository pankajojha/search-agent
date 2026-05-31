# Architecture Blueprint: Agentic Cruise Search

## Target Outcomes

- Unified search across cruises, ships, excursions, ports, and crawled web content.
- Conversational assistant that keeps memory through the booking funnel.
- Personalization from guest behavior for both logged-in and anonymous sessions.
- Continuous ingestion and index freshness.
- Recommendation quality tracking and experimentation.

## Logical Components

```mermaid
flowchart LR
    A[Source APIs and CMS] --> B[Ingestion Jobs]
    C[Website Crawl] --> B
    D[Guest Events] --> E[Behavior Stream]
    B --> F[Normalization and Enrichment]
    F --> G[Search Index]
    F --> H[Product Store]
    E --> I[Profile and Session Store]
    G --> J[Search Agent]
    I --> J
    H --> J
    J --> K[Conversational API]
    K --> L[Web and Mobile Booking UI]
    J --> M[Recommendation Engine]
    M --> K
    E --> N[Evaluation and Experimentation]
    M --> N
```

## AWS Mapping (Aligned with Bedrock AgentCore direction)

- Agentic orchestration and tool use:
  - Amazon Bedrock AgentCore as the primary orchestration runtime.
  - Tools: `search_products`, `get_guest_profile`, `recommend_products`, `explain_recommendation`, `fetch_booking_rules`.
- Foundation models:
  - Bedrock models for intent parsing, query rewriting, and conversational response generation.
- Search index:
  - OpenSearch Service for lexical + vector/hybrid retrieval.
- Memory:
  - Short-term session memory in DynamoDB (TTL).
  - Long-term preferences and profile features in DynamoDB.
  - Conversation summaries and transcripts in S3/OpenSearch.
- Ingestion and crawl:
  - EventBridge scheduled pipelines -> Step Functions -> Lambda/ECS tasks.
  - Crawl jobs respect robots.txt and legal constraints.
- Behavior analytics:
  - Kinesis or EventBridge ingestion -> S3 data lake -> Athena/Glue.
  - Optional near-real-time aggregates in Redis/DynamoDB.
- Recommendation training/evaluation:
  - SageMaker pipelines for batch training.
  - Online reranking model endpoint and A/B testing guardrails.

## Core Service Contracts

- Ingestion:
  - Input: API payloads and crawl documents.
  - Output: canonical `ProductDocument` records with source lineage.
- Search:
  - Input: natural language query + guest/session context.
  - Output: ranked products + reasons.
- Conversation:
  - Input: message + context.
  - Output: response + actions + recommendations.
- Behavior:
  - Input: clickstream and booking events.
  - Output: session profile features and metrics.

## Data Domains

- Product entities:
  - Cruise, Ship, Excursion, Port, Page.
- User entities:
  - Guest profile, anonymous session, merged identity.
- Event entities:
  - Search, recommendation impression, click, booking started, booking completed.

## Recommendation Evaluation

Track at minimum:

- CTR: recommendation clicks / recommendation impressions.
- Booking assist rate: booking starts / recommendation clicks.
- Revenue per session and attach rate (phase 2).
- Null result rate and abandonment rate.

Use online A/B testing and offline replay to compare model versions.

## Memory Strategy

- Session memory window:
  - Recent turns and active constraints (dates, destination, budget, mobility needs, family preferences).
- Persistent memory:
  - Stable preferences (cabin type, pace, cuisine, activity style).
- Retrieval strategy:
  - Before response generation, load session memory + profile memory + top search results.

## Security and Compliance Notes

- Explicit consent for behavior tracking and personalization.
- PII minimization and encryption at rest/in transit.
- Data retention and deletion workflows for privacy requests.
- Audit logs for tool calls and recommendation decisions.

## Suggested Phased Delivery

1. Foundation MVP:
   - Product ingestion, text search, basic conversation memory, behavior events.
2. Production Retrieval:
   - OpenSearch hybrid retrieval, query rewriting, relevance tuning.
3. Personalization:
   - Candidate generation + reranking with guest/session features.
4. Agentic Intelligence:
   - Multi-tool Bedrock AgentCore orchestration and action-taking in booking flow.
5. Optimization:
   - Experimentation platform and automated model monitoring.
