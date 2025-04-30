# stacks/routing_stack.py

import os
import yaml
from aws_cdk import (
    Stack,
    aws_ecr as ecr,
    aws_lambda as lambda_,
    aws_logs as logs,
    aws_s3 as s3,
    aws_ec2 as ec2,
    aws_iam as iam,
    aws_dynamodb as dynamodb,
    aws_efs as efs,
    Duration,
    CfnOutput
)
from constructs import Construct


class RoutingLambdaStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        vpc: ec2.Vpc,
        lambda_role: iam.Role,
        sqs_queues: dict,
        file_bucket: s3.Bucket,
        worker_sqs_queues: dict,
        file_metadata_table: dynamodb.Table,
        efs_file_system: efs.FileSystem,
        efs_access_point: efs.AccessPoint,
        lambda_security_group: ec2.SecurityGroup,
        **kwargs
    ):
        super().__init__(scope, construct_id, **kwargs)

        # Load config
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "routing_config.yaml")
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)

        project_name = self.node.try_get_context('project_name') or config["project_name"]
        environment = self.node.try_get_context('environment') or config["environment"]
        ecr_repo_name = self.node.try_get_context('ecr_repo_name') or config["ecr_repo"]["name"]
        image_tag = self.node.try_get_context('image_tag') or config["ecr_repo"]["image_tag"]
        memory_size = config["lambda"]["memory_size"]
        timeout = config["lambda"]["timeout_seconds"]

        # ECR repository reference
        repository = ecr.Repository.from_repository_name(
            self,
            "OmInsightsBackendRepo",
            repository_name=ecr_repo_name
        )
        self.repository = repository
        self.image_tag = image_tag
        # Assemble environment variables
        lambda_env = {
            "DYNAMODB_TABLE": file_metadata_table.table_name,
            "S3_BUCKET_NAME": file_bucket.bucket_name,
            "LOG_LEVEL": "DEBUG"
        }
        for queue_name, queue in worker_sqs_queues.items():
            lambda_env[f"{queue_name.upper()}_QUEUE_URL"] = queue.queue_url

        # Create Docker-based routing Lambda
        routing_lambda = lambda_.DockerImageFunction(
            self,
            "RoutingLambda",
            function_name=f"{project_name}-routing-{environment}",
            code=lambda_.DockerImageCode.from_ecr(repository=repository, tag_or_digest=image_tag),
            timeout=Duration.seconds(timeout),
            memory_size=memory_size,
            role=lambda_role,
            log_retention=logs.RetentionDays.ONE_WEEK,
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            environment=lambda_env,
            security_groups=[lambda_security_group],
            filesystem=lambda_.FileSystem.from_efs_access_point(efs_access_point, "/mnt/efs")
        )

        routing_lambda.node.add_dependency(efs_file_system)
        routing_lambda.node.add_dependency(efs_access_point)

        # Permissions
        file_metadata_table.grant_write_data(routing_lambda)
        file_bucket.grant_read_write(routing_lambda)
        for queue in worker_sqs_queues.values():
            queue.grant_send_messages(routing_lambda)

        # Event sources from region-tier queues
        for queue in sqs_queues.values():
            queue.grant_consume_messages(routing_lambda)
            lambda_.EventSourceMapping(
                self,
                f"{queue.node.id}-EventSource",
                target=routing_lambda,
                event_source_arn=queue.queue_arn,
                batch_size=5,
                max_batching_window=Duration.seconds(30)
            )

        # Outputs
        for queue_name, queue in worker_sqs_queues.items():
            CfnOutput(self, f"{queue_name.capitalize()}QueueUrl", value=queue.queue_url)
        CfnOutput(self, "LambdaFunctionName", value=routing_lambda.function_name)
        CfnOutput(self, "FileUploadBucketName", value=file_bucket.bucket_name)
