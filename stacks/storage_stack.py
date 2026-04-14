"""
OmInsightsStorageStack — S3 buckets for documents and static assets.

ElastiCache is NOT here — it lives in ParkableStack for cost parking.
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    RemovalPolicy,
    aws_s3 as s3,
    aws_ssm as ssm,
)
from cdk_nag import NagSuppressions
from constructs import Construct


class OmInsightsStorageStack(Stack):

    def __init__(self, scope: Construct, id: str, *, config: dict, **kwargs):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]

        # ── Documents bucket ─────────────────────────────────────────
        self.documents_bucket = s3.Bucket(
            self, "DocumentsBucket",
            bucket_name=f"ominsights-documents-{env_name}",
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

        # ── Assets bucket (served via CloudFront OAC) ────────────────
        self.assets_bucket = s3.Bucket(
            self, "AssetsBucket",
            bucket_name=f"ominsights-assets-{env_name}",
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

        # ── cdk-nag suppressions ─────────────────────────────────────
        for bucket in [self.documents_bucket, self.assets_bucket]:
            NagSuppressions.add_resource_suppressions(bucket, [
                {"id": "AwsSolutions-S1",
                 "reason": "S3 access logging deferred to P0B — cost optimisation"},
            ])

        # ── SSM Parameters ───────────────────────────────────────────
        prefix = f"/ominsights/{env_name}/infra"

        ssm.StringParameter(self, "SsmDocsBucketName",
            parameter_name=f"{prefix}/documents-bucket-name",
            string_value=self.documents_bucket.bucket_name)

        ssm.StringParameter(self, "SsmAssetsBucketName",
            parameter_name=f"{prefix}/assets-bucket-name",
            string_value=self.assets_bucket.bucket_name)

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "DocumentsBucketArn",
            value=self.documents_bucket.bucket_arn,
            export_name=f"ominsights-{env_name}-documents-bucket-arn")

        CfnOutput(self, "DocumentsBucketName",
            value=self.documents_bucket.bucket_name,
            export_name=f"ominsights-{env_name}-documents-bucket-name")

        CfnOutput(self, "AssetsBucketArn",
            value=self.assets_bucket.bucket_arn,
            export_name=f"ominsights-{env_name}-assets-bucket-arn")

        CfnOutput(self, "AssetsBucketName",
            value=self.assets_bucket.bucket_name,
            export_name=f"ominsights-{env_name}-assets-bucket-name")
