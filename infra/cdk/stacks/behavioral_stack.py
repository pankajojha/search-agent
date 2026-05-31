"""Kinesis + DynamoDB for behavioral event pipeline."""

from aws_cdk import Stack, Duration, RemovalPolicy, CfnOutput
from aws_cdk import aws_kinesis as kinesis
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_event_sources as sources
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_kinesisfirehose as firehose
from aws_cdk import aws_iam as iam
from constructs import Construct


class BehavioralStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Kinesis stream for real-time behavioral events
        self.event_stream = kinesis.Stream(
            self, "BehavioralStream",
            stream_name="hal-behavioral-events",
            shard_count=2,
            retention_period=Duration.hours(24),
        )

        # S3 data lake for Firehose delivery (Athena/Glue analytics)
        self.data_lake = s3.Bucket(
            self, "DataLake",
            bucket_name="hal-search-data-lake",
            lifecycle_rules=[
                s3.LifecycleRule(
                    transitions=[s3.Transition(storage_class=s3.StorageClass.INTELLIGENT_TIERING, transition_after=Duration.days(30))],
                    expiration=Duration.days(730),
                )
            ],
        )

        # DynamoDB — sessions (short TTL)
        self.sessions_table = dynamodb.Table(
            self, "SessionsTable",
            table_name="hal-search-sessions",
            partition_key=dynamodb.Attribute(name="session_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.RETAIN,
        )

        # DynamoDB — guest profiles (long-lived)
        self.guests_table = dynamodb.Table(
            self, "GuestsTable",
            table_name="hal-search-guests",
            partition_key=dynamodb.Attribute(name="guest_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN,
            point_in_time_recovery=True,
        )
        # GSI: look up by mariner_id
        self.guests_table.add_global_secondary_index(
            index_name="mariner-id-index",
            partition_key=dynamodb.Attribute(name="mariner_id", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # DynamoDB — leads
        self.leads_table = dynamodb.Table(
            self, "LeadsTable",
            table_name="hal-search-leads",
            partition_key=dynamodb.Attribute(name="lead_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="timestamp", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN,
            point_in_time_recovery=True,
        )
        # GSI: leads by guest
        self.leads_table.add_global_secondary_index(
            index_name="guest-leads-index",
            partition_key=dynamodb.Attribute(name="guest_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="timestamp", type=dynamodb.AttributeType.STRING),
        )

        CfnOutput(self, "StreamArn", value=self.event_stream.stream_arn)
        CfnOutput(self, "DataLakeBucket", value=self.data_lake.bucket_name)
