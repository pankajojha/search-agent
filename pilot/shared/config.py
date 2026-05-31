from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # AWS
    aws_region: str = "us-east-1"
    aws_account_id: str = ""

    # Bedrock
    bedrock_model_id: str = "us.anthropic.claude-sonnet-4-6-20251101-v1:0"
    bedrock_embedding_model_id: str = "amazon.titan-embed-text-v2:0"
    bedrock_agent_id: str = ""
    bedrock_agent_alias_id: str = ""

    # OpenSearch Serverless
    opensearch_endpoint: str = ""
    opensearch_cruise_index: str = "hal-cruises"
    opensearch_ship_index: str = "hal-ships"
    opensearch_excursion_index: str = "hal-excursions"
    opensearch_port_index: str = "hal-ports"
    opensearch_content_index: str = "hal-site-content"

    # DynamoDB
    dynamodb_sessions_table: str = "hal-search-sessions"
    dynamodb_guests_table: str = "hal-search-guests"
    dynamodb_leads_table: str = "hal-search-leads"

    # Kinesis
    kinesis_behavioral_stream: str = "hal-behavioral-events"

    # S3
    s3_data_lake_bucket: str = "hal-search-data-lake"

    # Amazon Personalize
    personalize_campaign_arn: str = ""
    personalize_dataset_group_arn: str = ""

    # Redis
    redis_url: str = "redis://localhost:6379"

    # HAL API
    hal_search_api_base: str = "https://www.hollandamerica.com/search/halcruisesearch"
    hal_site_base: str = "https://www.hollandamerica.com"

    # App
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    environment: str = "development"
    log_level: str = "INFO"
    enable_external_ingest: bool = False
    enable_crawl: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
