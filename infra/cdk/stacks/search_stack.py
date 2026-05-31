"""OpenSearch Serverless collection + access policies."""

from aws_cdk import Stack, RemovalPolicy, CfnOutput
from aws_cdk import aws_opensearchserverless as aoss
from aws_cdk import aws_iam as iam
from constructs import Construct


class SearchStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Encryption policy
        encryption_policy = aoss.CfnSecurityPolicy(
            self, "EncryptionPolicy",
            name="hal-search-encryption",
            type="encryption",
            policy='{"Rules":[{"ResourceType":"collection","Resource":["collection/hal-search*"]}],"AWSOwnedKey":true}',
        )

        # Network policy — VPC-accessible + public dashboard
        network_policy = aoss.CfnSecurityPolicy(
            self, "NetworkPolicy",
            name="hal-search-network",
            type="network",
            policy='[{"Rules":[{"ResourceType":"collection","Resource":["collection/hal-search*"]},{"ResourceType":"dashboard","Resource":["collection/hal-search*"]}],"AllowFromPublic":true}]',
        )

        # Collection
        self.collection = aoss.CfnCollection(
            self, "HalSearchCollection",
            name="hal-search",
            type="VECTORSEARCH",
            description="HAL Agentic Search — cruise, ship, excursion, port indexes",
        )
        self.collection.add_dependency(encryption_policy)
        self.collection.add_dependency(network_policy)

        # IAM role for the search API / Lambda
        self.search_role = iam.Role(
            self, "HalSearchRole",
            assumed_by=iam.CompositePrincipal(
                iam.ServicePrincipal("lambda.amazonaws.com"),
                iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            ),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole"),
            ],
        )

        # Data access policy — allow search role to read/write all indexes
        aoss.CfnAccessPolicy(
            self, "DataAccessPolicy",
            name="hal-search-access",
            type="data",
            policy=f"""[{{
              "Rules": [
                {{"ResourceType": "index", "Resource": ["index/hal-search/*"], "Permission": ["aoss:CreateIndex","aoss:WriteDocument","aoss:ReadDocument","aoss:DescribeIndex","aoss:DeleteIndex","aoss:UpdateIndex"]}},
                {{"ResourceType": "collection", "Resource": ["collection/hal-search"], "Permission": ["aoss:DescribeCollectionItems","aoss:CreateCollectionItems","aoss:DeleteCollectionItems"]}}
              ],
              "Principal": ["{self.search_role.role_arn}"]
            }}]""",
        )

        CfnOutput(self, "CollectionEndpoint", value=self.collection.attr_collection_endpoint)
        CfnOutput(self, "SearchRoleArn", value=self.search_role.role_arn)
