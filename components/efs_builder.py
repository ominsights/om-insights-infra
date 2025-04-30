# components/efs_builder.py

from aws_cdk import (
    aws_efs as efs,
    aws_ec2 as ec2,
    RemovalPolicy,
    CfnOutput
)
from constructs import Construct

def build_efs(scope: Construct, vpc: ec2.Vpc):
    """
    Creates:
    - An EFS file system
    - An access point for Lambda at /models
    - A security group for Lambda-EFS communication
    Returns: (file_system, access_point, lambda_security_group)
    """
    # ✅ Create EFS File System
    file_system = efs.FileSystem(
        scope,
        "OmInsightsEFS",
        vpc=vpc,
        lifecycle_policy=efs.LifecyclePolicy.AFTER_7_DAYS,
        removal_policy=RemovalPolicy.RETAIN,
    )

    # ✅ Create Access Point
    access_point = file_system.add_access_point(
        "OmInsightsEFSAccessPoint",
        path="/models",
        create_acl=efs.Acl(owner_uid="1001", owner_gid="1001", permissions="755"),
        posix_user=efs.PosixUser(uid="1001", gid="1001"),
    )

    # ✅ Lambda Security Group
    lambda_sg = ec2.SecurityGroup(
        scope,
        "LambdaEfsSecurityGroup",
        vpc=vpc,
        description="Security group for Lambda functions accessing EFS",
        allow_all_outbound=True
    )

    # Allow EFS <-> Lambda SG traffic
    file_system.connections.allow_default_port_from(lambda_sg)

    # Optional: Allow internal HTTPS (443) for OpenSearch
    lambda_sg.add_ingress_rule(
        peer=lambda_sg,
        connection=ec2.Port.tcp(443),
        description="Allow Lambda to communicate with OpenSearch over HTTPS"
    )

    # ✅ Output for visibility
    CfnOutput(scope, "EFSFileSystemId", value=file_system.file_system_id)
    CfnOutput(scope, "EFSAccessPointId", value=access_point.access_point_id)
    CfnOutput(scope, "LambdaSecurityGroupId", value=lambda_sg.security_group_id)

    return file_system, access_point, lambda_sg
