# components/opensearch_builder.py

import json
from aws_cdk import (
    aws_opensearchservice as opensearch,
    aws_opensearchserverless as aoss,
    aws_ec2 as ec2,
    aws_iam as iam,
    RemovalPolicy,
    CfnOutput
)
from constructs import Construct


def build_classic_opensearch(scope: Construct, vpc: ec2.Vpc, sg: ec2.SecurityGroup, project_name: str, env_name: str):
    """
    Creates a Classic (provisioned) OpenSearch domain.
    """
    domain_name = f"{project_name}-{env_name}-classic"

    private_subnet = vpc.select_subnets(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS).subnets[0]

    domain = opensearch.Domain(
        scope,
        "ClassicOpenSearchDomain",
        domain_name=domain_name,
        version=opensearch.EngineVersion.OPENSEARCH_2_11,
        capacity=opensearch.CapacityConfig(
            data_node_instance_type="t3.small.search",
            data_nodes=1
        ),
        ebs=opensearch.EbsOptions(
            enabled=True,
            volume_size=10,
            volume_type=ec2.EbsDeviceVolumeType.GP3,
            iops=3000,
            throughput=125
        ),
        zone_awareness=opensearch.ZoneAwarenessConfig(enabled=False),
        removal_policy=RemovalPolicy.RETAIN,
        enforce_https=True,
        node_to_node_encryption=True,
        encryption_at_rest=opensearch.EncryptionAtRestOptions(enabled=True),
        access_policies=[
            iam.PolicyStatement(
                actions=["es:*"],
                effect=iam.Effect.ALLOW,
                principals=[iam.AnyPrincipal()],
                resources=["*"]
            )
        ],
        vpc=vpc,
        vpc_subnets=[ec2.SubnetSelection(subnets=[private_subnet])],
        security_groups=[sg]
    )

    CfnOutput(scope, "ClassicOpenSearchDomainEndpoint", value=domain.domain_endpoint)
    return domain


def build_aoss_encryption_policy(scope: Construct, project_name: str, env_name: str):
    """
    Optional — Creates a security policy required before AOSS collections.
    """
    policy = aoss.CfnSecurityPolicy(
        scope,
        "AOSSEncryptionPolicy",
        name=f"{project_name[:10]}-{env_name}-enc-policy",
        type="encryption",
        policy=json.dumps({
            "Rules": [{"ResourceType": "collection", "Resource": ["collection/*"]}],
            "AWSOwnedKey": True
        })
    )
    CfnOutput(scope, "AOSSEncryptionPolicyName", value=policy.name)
    return policy


def build_aoss_collections(scope: Construct, config: dict, lambda_role, encryption_policy, project_name: str, env_name: str):
    """
    Optional — Creates collections + access policy for AOSS.
    """
    aoss_regions = config.get("aoss_region", [])
    if not aoss_regions:
        raise ValueError("No AOSS regions defined in config.yaml under 'aoss_region'")

    collections = {}
    collection_names = []

    for region in aoss_regions:
        name = f"{project_name}-{env_name}-{region}"
        logical_id = f"AOSSCollection{region.capitalize()}"

        collection = aoss.CfnCollection(
            scope,
            logical_id,
            name=name,
            type="SEARCH",
            description=f"AOSS collection for {region}"
        )
        collection.add_dependency(encryption_policy)
        collections[region] = collection
        collection_names.append(name)

        CfnOutput(scope, f"{region.capitalize()}AOSSCollectionName", value=collection.name)

    # Access policy for Lambda
    policy = aoss.CfnAccessPolicy(
        scope,
        "LambdaAOSSAccessPolicy",
        name=f"{project_name}-{env_name}-aoss-access",
        type="data",
        policy=json.dumps([{
            "Rules": [{
                "ResourceType": "collection",
                "Resource": [f"collection/{name}" for name in collection_names],
                "Permission": ["aoss:*"]
            }],
            "Principal": [lambda_role.role_arn]
        }])
    )

    CfnOutput(scope, "AOSSAccessPolicyName", value=policy.name)
    return collections
