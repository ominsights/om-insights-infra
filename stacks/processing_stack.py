# stacks/processing_stack.py

import os
import yaml
from aws_cdk import (
    Stack,
    aws_lambda as lambda_,
    aws_logs as logs,
    aws_ec2 as ec2,
    aws_efs as efs,
    aws_iam as iam,
    aws_ecr as ecr,
    Duration,
    Size
)
from aws_cdk.aws_lambda_event_sources import SqsEventSource
from constructs import Construct


class ProcessingLambdasStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        vpc: ec2.Vpc,
        lambda_role: iam.Role,
        repository: ecr.IRepository,
        image_tag: str,
        sqs_queues: dict,
        efs_file_system: efs.FileSystem,
        efs_access_point: efs.AccessPoint,
        lambda_security_group: ec2.SecurityGroup,
        **kwargs
    ):
        super().__init__(scope, construct_id, **kwargs)

        # Load config
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'lambda_config.yaml')
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)

        project_name = self.node.try_get_context('project_name') or config['project_name']
        environment = self.node.try_get_context('environment') or config['default_environment']

        for key, lambda_config in config["lambda_functions"].items():
            handler = lambda_config.get("handler")
            if not handler:
                raise ValueError(f"No handler defined for Lambda '{key}'")

            function_name = f"{project_name}-{lambda_config['function_name_suffix']}-{environment}"
            env_vars = lambda_config.get("env_vars", {})
            memory = lambda_config.get("memory", 1024)
            timeout = lambda_config.get("timeout", 240)
            storage = lambda_config.get("ephemeral_storage", 4096)
            provisioned_concurrency = lambda_config.get("provisioned_concurrency", 0)

            docker_lambda = lambda_.DockerImageFunction(
                self,
                f"{key.capitalize()}Lambda",
                function_name=function_name,
                code=lambda_.DockerImageCode.from_ecr(
                    repository=repository,
                    tag_or_digest=image_tag,
                    cmd=[handler]
                ),
                timeout=Duration.seconds(timeout),
                memory_size=memory,
                ephemeral_storage_size=Size.mebibytes(storage),
                role=lambda_role,
                log_retention=logs.RetentionDays.ONE_WEEK,
                environment=env_vars,
                vpc=vpc,
                security_groups=[lambda_security_group],
                filesystem=lambda_.FileSystem.from_efs_access_point(
                    efs_access_point,
                    "/mnt/efs"
                )
            )

            docker_lambda.node.add_dependency(efs_file_system)
            docker_lambda.node.add_dependency(efs_access_point)

            # Provisioned concurrency (optional)
            if provisioned_concurrency > 0:
                docker_lambda.add_alias("live", provisioned_concurrent_executions=provisioned_concurrency)

            # Bind to SQS (required)
            if key not in sqs_queues:
                raise ValueError(f"SQS queue '{key}' not found for Lambda '{function_name}'")

            queue = sqs_queues[key]
            queue.grant_consume_messages(docker_lambda)
            docker_lambda.add_event_source(SqsEventSource(
                queue,
                batch_size=5,
                max_batching_window=Duration.seconds(30)
            ))
