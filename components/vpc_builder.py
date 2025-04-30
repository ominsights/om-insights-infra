# components/vpc_builder.py

from aws_cdk import aws_ec2 as ec2
from constructs import Construct

def build_vpc(scope: Construct, config: dict) -> ec2.Vpc:
    """
    Creates a cost-effective VPC with public and private subnets.
    Adds S3 and DynamoDB Gateway Endpoints.
    Optionally adds NAT Gateway based on context.
    """
    nat_gateway_enabled = scope.node.try_get_context("nat_gateway_enabled") == "true"

    vpc = ec2.Vpc(
        scope,
        "OmInsightsVpc",
        max_azs=2,
        nat_gateways=1 if nat_gateway_enabled else 0,
        subnet_configuration=[
            ec2.SubnetConfiguration(
                name="PublicSubnet",
                subnet_type=ec2.SubnetType.PUBLIC,
                cidr_mask=24
            ),
            ec2.SubnetConfiguration(
                name="PrivateSubnet",
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                cidr_mask=24
            ),
        ]
    )

    # Add Gateway Endpoints (free)
    vpc.add_gateway_endpoint(
        "S3Endpoint",
        service=ec2.GatewayVpcEndpointAwsService.S3
    )
    vpc.add_gateway_endpoint(
        "DynamoDBEndpoint",
        service=ec2.GatewayVpcEndpointAwsService.DYNAMODB
    )
    interface_services = config.get("interface_endpoints", [])
    for name in interface_services:
        vpc.add_interface_endpoint(
            f"{name.replace('.', '').capitalize()}Endpoint",
            service=ec2.InterfaceVpcEndpointAwsService(name)
        )

    return vpc
