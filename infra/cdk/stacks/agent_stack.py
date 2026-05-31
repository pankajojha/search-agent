"""Bedrock AgentCore + EventBridge scheduled ingestion."""

from aws_cdk import Stack, Duration, CfnOutput
from aws_cdk import aws_iam as iam
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_lambda as lambda_
from constructs import Construct


class AgentStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        search_role: iam.Role,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Bedrock permissions — search role needs to call Bedrock APIs
        search_role.add_to_policy(iam.PolicyStatement(
            actions=[
                "bedrock:InvokeModel",
                "bedrock:InvokeModelWithResponseStream",
                "bedrock:InvokeAgent",
                "bedrock-agent-runtime:InvokeAgent",
                "bedrock-agent-runtime:Retrieve",
                "bedrock-agent-runtime:RetrieveAndGenerate",
            ],
            resources=["*"],
        ))
        search_role.add_to_policy(iam.PolicyStatement(
            actions=["personalize:GetRecommendations"],
            resources=["*"],
        ))

        # Ingestion Lambda
        ingestion_fn = lambda_.Function(
            self, "IngestionLambda",
            function_name="hal-search-ingestion",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="services.ingestion.scheduler.lambda_handler",
            code=lambda_.Code.from_asset(".", exclude=["infra", ".venv", "__pycache__", "*.pyc"]),
            timeout=Duration.minutes(15),
            memory_size=1024,
            role=search_role,
            environment={
                "ENABLE_EXTERNAL_INGEST": "true",
                "ENVIRONMENT": "production",
            },
        )

        # EventBridge rules for scheduled ingestion
        _rule("CruiseIngestion", "rate(1 hour)", ingestion_fn, self, {"job": "cruises"})
        _rule("ShipIngestion", "rate(24 hours)", ingestion_fn, self, {"job": "ships"})
        _rule("PortIngestion", "rate(24 hours)", ingestion_fn, self, {"job": "ports"})
        _rule("SiteCrawl", "rate(24 hours)", ingestion_fn, self, {"job": "site_crawl"})

        CfnOutput(self, "IngestionFunctionArn", value=ingestion_fn.function_arn)


def _rule(id: str, schedule: str, fn: lambda_.Function, stack: Stack, payload: dict) -> None:
    rule = events.Rule(
        stack, f"{id}Rule",
        schedule=events.Schedule.expression(schedule),
    )
    rule.add_target(targets.LambdaFunction(fn, event=events.RuleTargetInput.from_object(payload)))
