# components/iam_builder.py

from aws_cdk import (
    aws_iam as iam
)
from constructs import Construct


def build_lambda_execution_role(scope: Construct, region: str, account: str, efs_file_system_arn: str) -> iam.Role:
    """
    Creates a Lambda execution role with:
    - Managed policies
    - Inline permissions for EFS, Lambda invoke, AOSS, Bedrock, etc.
    """
    role = iam.Role(
        scope,
        "LambdaExecutionRole",
        assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
        managed_policies=[
            iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole"),
            iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaVPCAccessExecutionRole"),
            iam.ManagedPolicy.from_aws_managed_policy_name("AWSLambda_FullAccess"),
            iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSSMFullAccess"),
            iam.ManagedPolicy.from_aws_managed_policy_name("AmazonS3FullAccess"),
            iam.ManagedPolicy.from_aws_managed_policy_name("AmazonDynamoDBFullAccess"),
            iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSQSFullAccess"),
            iam.ManagedPolicy.from_aws_managed_policy_name("CloudWatchFullAccess"),
            iam.ManagedPolicy.from_aws_managed_policy_name("CloudWatchLogsFullAccess"),
            iam.ManagedPolicy.from_aws_managed_policy_name("AWSBatchFullAccess"),
        ]
    )

    # Inline permissions
    role.add_to_policy(iam.PolicyStatement(
        actions=["lambda:InvokeFunction"],
        resources=[f"arn:aws:lambda:{region}:{account}:function:*"],
        effect=iam.Effect.ALLOW
    ))

    role.add_to_policy(iam.PolicyStatement(
        actions=[
            "elasticfilesystem:ClientMount",
            "elasticfilesystem:ClientWrite",
            "elasticfilesystem:ClientRootAccess"
        ],
        resources=[efs_file_system_arn],
        effect=iam.Effect.ALLOW
    ))

    role.add_to_policy(iam.PolicyStatement(
        actions=["iam:PassRole"],
        resources=[role.role_arn],
        effect=iam.Effect.ALLOW
    ))

    role.add_to_policy(iam.PolicyStatement(
        actions=["bedrock:InvokeModel"],
        resources=["arn:aws:bedrock:us-east-1::foundation-model/*"],
        effect=iam.Effect.ALLOW
    ))

    role.add_to_policy(iam.PolicyStatement(
        actions=["aoss:*"],
        resources=["*"],
        effect=iam.Effect.ALLOW
    ))

    role.add_to_policy(iam.PolicyStatement(
        actions=["es:ESHttpGet", "es:ESHttpPost", "es:ESHttpPut", "es:ESHttpDelete"],
        resources=["*"],
        effect=iam.Effect.ALLOW
    ))

    return role
