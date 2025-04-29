import os
import sys
from aws_cdk import App, Environment

# Add the stacks directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), "stacks"))

from stacks.base_infrastructure_stack import BaseInfrastructureStack
from stacks.file_processing_routing_stack import FileProcessingStack
from stacks.processing_lambdas_stack import ProcessingLambdasStack

app = App()

env = Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
    region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1")
)

# Deploy base infra
base_stack = BaseInfrastructureStack(app, "OmInsightsBaseInfraStack", env=env)

# Deploy routing Lambda
routing_stack = FileProcessingStack(
    app,
    "OmInsightsFileProcessingStack",
    vpc=base_stack.vpc,
    lambda_role=base_stack.lambda_role,
    sqs_queues=base_stack.sqs_queues,
    file_bucket=base_stack.file_bucket,
    worker_sqs_queues=base_stack.worker_queues,
    file_metadata_table=base_stack.file_metadata_table,
    efs_file_system=base_stack.efs_file_system,
    efs_access_point=base_stack.efs_access_point,
    lambda_security_group=base_stack.lambda_security_group,
    env=env
)

# Deploy processing Lambdas
processing_stack = ProcessingLambdasStack(
    app,
    "OmInsightsProcessingLambdasStack",
    vpc=base_stack.vpc,
    lambda_role=base_stack.lambda_role,
    repository=routing_stack.repository,  # Reuse the same ECR repo
    image_tag=app.node.try_get_context("image_tag") or "dev-latest-1745870166-26cf2f5e-fdeb7b09",
    sqs_queues=base_stack.worker_queues,
    efs_file_system=base_stack.efs_file_system,
    efs_access_point=base_stack.efs_access_point,
    lambda_security_group=base_stack.lambda_security_group,
    env=env
)

# Ensure proper deployment order
routing_stack.node.add_dependency(base_stack)
processing_stack.node.add_dependency(routing_stack)

app.synth()
