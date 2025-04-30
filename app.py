import os
from aws_cdk import App, Environment

# Import stacks
from stacks.base_infra_stack import BaseInfrastructureStack
from stacks.routing_stack import RoutingLambdaStack
from stacks.processing_stack import ProcessingLambdasStack

app = App()

# CDK environment: pull from environment or fallback to us-east-1
env = Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
    region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1")
)

# 1. Base Infrastructure
base_stack = BaseInfrastructureStack(app, "OmInsightsBaseInfraStack", env=env)

# 2. Routing Lambda Stack
routing_stack = RoutingLambdaStack(
    app,
    "OmInsightsRoutingStack",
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

# 3. Worker Lambdas Stack
processing_stack = ProcessingLambdasStack(
    app,
    "OmInsightsProcessingStack",
    vpc=base_stack.vpc,
    lambda_role=base_stack.lambda_role,
    repository=routing_stack.repository,  # reused from routing stack
    image_tag=app.node.try_get_context("image_tag") or "dev-latest-1745983123-26cf2f5e-fdeb7b09",
    sqs_queues=base_stack.worker_queues,
    efs_file_system=base_stack.efs_file_system,
    efs_access_point=base_stack.efs_access_point,
    lambda_security_group=base_stack.lambda_security_group,
    env=env
)

# Optional: ensure deployment order
routing_stack.node.add_dependency(base_stack)
processing_stack.node.add_dependency(routing_stack)

app.synth()
