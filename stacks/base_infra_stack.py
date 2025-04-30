# stacks/base_infra_stack.py

import os
import yaml
from aws_cdk import (
    Stack,
    CfnOutput
)
from constructs import Construct

# Builder imports
from components.vpc_builder import build_vpc
from components.efs_builder import build_efs
from components.s3_builder import build_file_upload_bucket
from components.sqs_builder import build_region_subscription_queues, build_worker_queues
from components.iam_builder import build_lambda_execution_role
from components.dynamodb_builder import build_file_metadata_table, build_processing_tables
from components.opensearch_builder import build_classic_opensearch  # Optional: + AOSS later


class BaseInfrastructureStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        # Load config
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "infra_config.yaml")
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)

        self.project_name = self.node.try_get_context("project_name") or self.config["project_name"]
        self.env_name = self.node.try_get_context("environment") or self.config["environment"]

        # Core infra
        self.vpc = build_vpc(self, self.config)
        self.efs_file_system, self.efs_access_point, self.lambda_security_group = build_efs(self, self.vpc)
        self.file_bucket = build_file_upload_bucket(self, self.config)
        self.sqs_queues = build_region_subscription_queues(self, self.file_bucket, self.config)
        self.worker_queues = build_worker_queues(self, self.config, self.project_name, self.env_name)

        self.lambda_role = build_lambda_execution_role(
            self,
            region=self.region,
            account=self.account,
            efs_file_system_arn=self.efs_file_system.file_system_arn
        )

        self.file_metadata_table = build_file_metadata_table(self, self.config, self.lambda_role)
        self.tables = build_processing_tables(self, self.config, self.lambda_role)

        self.classic_opensearch = build_classic_opensearch(
            self, self.vpc, self.lambda_security_group, self.project_name, self.env_name
        )

        # Outputs (you can add more here)
        CfnOutput(self, "BucketName", value=self.file_bucket.bucket_name)
        CfnOutput(self, "LambdaRoleArn", value=self.lambda_role.role_arn)
        CfnOutput(self, "FileMetadataTableName", value=self.file_metadata_table.table_name)
