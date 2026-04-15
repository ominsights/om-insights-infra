"""
OmInsightsLambdaFunction — Standard Lambda construct.

arm64 (Graviton), standard env vars, VPC placement, log group,
tagging, and chainable permission grants.
"""
from constructs import Construct
import aws_cdk as cdk
from aws_cdk import (
    aws_lambda as _lambda,
    aws_logs as logs,
    aws_iam as iam,
    aws_ec2 as ec2,
    Duration,
)
from cdk_nag import NagSuppressions


class OmInsightsLambdaFunction(Construct):

    def __init__(
        self, scope: Construct, id: str, *,
        config: dict,
        function_name: str,
        code: _lambda.Code,
        handler: str,
        memory_size: int = 512,
        timeout_seconds: int = 30,
        runtime: _lambda.Runtime = _lambda.Runtime.PYTHON_3_11,
        environment: dict = None,
        vpc: ec2.IVpc = None,
        security_groups: list = None,
        subnets: ec2.SubnetSelection = None,
        description: str = "",
    ):
        super().__init__(scope, id)

        env_name = config["env_name"]
        env_vars = {
            "ENVIRONMENT": env_name,
            "SERVICE": function_name,
            "LOG_LEVEL": "INFO",
            "POWERTOOLS_SERVICE_NAME": function_name,
        }
        if environment:
            env_vars.update(environment)

        self.log_group = logs.LogGroup(
            self, "LogGroup",
            log_group_name=f"/ominsights/{env_name}/{function_name}",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )

        self.function = _lambda.Function(
            self, "Function",
            function_name=f"ominsights-{function_name}-{env_name}",
            runtime=runtime,
            architecture=_lambda.Architecture.ARM_64,
            handler=handler,
            code=code,
            memory_size=memory_size,
            timeout=Duration.seconds(timeout_seconds),
            environment=env_vars,
            vpc=vpc,
            security_groups=security_groups,
            vpc_subnets=subnets,
            log_group=self.log_group,
            description=description,
            tracing=_lambda.Tracing.ACTIVE,
        )

        cdk.Tags.of(self.function).add("service", function_name)

        NagSuppressions.add_resource_suppressions(
            self.function.role,
            [{"id": "AwsSolutions-IAM4",
              "reason": "Lambda basic execution managed policy is acceptable"}],
            apply_to_children=True,
        )

    def grant_secrets_read(self, secret_arn_prefix: str):
        """Grant read access to Secrets Manager secrets."""
        self.function.add_to_role_policy(iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue"],
            resources=[f"{secret_arn_prefix}*"],
        ))
        return self

    def grant_s3_read_write(self, bucket):
        """Grant read/write to an S3 bucket."""
        bucket.grant_read_write(self.function)
        return self

    def grant_sqs_send(self, queue):
        """Grant send message to an SQS queue."""
        queue.grant_send_messages(self.function)
        return self

    def grant_sns_publish(self, topic):
        """Grant publish to an SNS topic."""
        topic.grant_publish(self.function)
        return self

    def grant_bedrock_invoke(self):
        """Grant Bedrock model invocation."""
        self.function.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=["*"],
        ))
        NagSuppressions.add_resource_suppressions(
            self.function.role,
            [{"id": "AwsSolutions-IAM5",
              "reason": "Bedrock model ARNs are not known at deploy time"}],
            apply_to_children=True,
        )
        return self

    def grant_ssm_read(self, parameter_prefix: str):
        """Grant read access to SSM parameters."""
        self.function.add_to_role_policy(iam.PolicyStatement(
            actions=["ssm:GetParameter", "ssm:GetParameters"],
            resources=[f"arn:aws:ssm:*:*:parameter{parameter_prefix}*"],
        ))
        return self
