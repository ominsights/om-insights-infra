# components/s3_builder.py

from aws_cdk import (
    aws_s3 as s3,
    RemovalPolicy
)
from constructs import Construct

def build_file_upload_bucket(scope: Construct, config: dict) -> s3.Bucket:
    """
    Creates a versioned S3 bucket with RETAIN removal policy.
    Returns the created Bucket.
    """
    bucket_name = config["bucket_name"]

    bucket = s3.Bucket(
        scope,
        "FileUploadBucket",
        bucket_name=bucket_name,
        removal_policy=RemovalPolicy.RETAIN,
        auto_delete_objects=False,
        versioned=True
    )

    return bucket
