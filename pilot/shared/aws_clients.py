"""Singleton AWS client factories — avoids re-creating connections per request."""

from functools import lru_cache
import boto3
from botocore.config import Config
from shared.config import get_settings


_retry_config = Config(retries={"max_attempts": 3, "mode": "adaptive"})


@lru_cache
def get_bedrock_runtime():
    s = get_settings()
    return boto3.client("bedrock-runtime", region_name=s.aws_region, config=_retry_config)


@lru_cache
def get_bedrock_agent_runtime():
    s = get_settings()
    return boto3.client("bedrock-agent-runtime", region_name=s.aws_region, config=_retry_config)


@lru_cache
def get_dynamodb():
    s = get_settings()
    return boto3.resource("dynamodb", region_name=s.aws_region)


@lru_cache
def get_kinesis():
    s = get_settings()
    return boto3.client("kinesis", region_name=s.aws_region, config=_retry_config)


@lru_cache
def get_s3():
    s = get_settings()
    return boto3.client("s3", region_name=s.aws_region)


@lru_cache
def get_personalize_runtime():
    s = get_settings()
    return boto3.client("personalize-runtime", region_name=s.aws_region, config=_retry_config)
