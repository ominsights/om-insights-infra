"""
OmInsightsNetworkStack — VPC, subnets, security groups, Cloud Map.

NAT Gateway is NOT here — it lives in ParkableStack for cost parking.
S3 Gateway endpoint is free and always provisioned.
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    aws_ec2 as ec2,
    aws_servicediscovery as sd,
    aws_ssm as ssm,
)
from cdk_nag import NagSuppressions
from constructs import Construct


class OmInsightsNetworkStack(Stack):

    def __init__(self, scope: Construct, id: str, *, config: dict, **kwargs):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]

        # ── VPC ──────────────────────────────────────────────────────
        self.vpc = ec2.Vpc(
            self, "Vpc",
            ip_addresses=ec2.IpAddresses.cidr(config["vpc_cidr"]),
            max_azs=2,
            nat_gateways=0,  # ParkableStack owns NAT
            create_internet_gateway=True,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="Private", subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS, cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="Data", subnet_type=ec2.SubnetType.PRIVATE_ISOLATED, cidr_mask=24,
                ),
            ],
        )

        # S3 Gateway endpoint — free, always on
        self.vpc.add_gateway_endpoint(
            "S3Endpoint",
            service=ec2.GatewayVpcEndpointAwsService.S3,
        )

        # ── Subnet references ────────────────────────────────────────
        self.public_subnets = self.vpc.public_subnets
        self.private_subnets = self.vpc.private_subnets
        self.data_subnets = self.vpc.isolated_subnets

        # ── Security Groups ──────────────────────────────────────────
        self.alb_sg = ec2.SecurityGroup(
            self, "SgAlb", vpc=self.vpc,
            description="ALB - inbound 80/443 from VPC for API GW VPC link",
            allow_all_outbound=True,
        )
        self.alb_sg.add_ingress_rule(
            ec2.Peer.ipv4(config["vpc_cidr"]), ec2.Port.tcp(80),
            "HTTP from within VPC",
        )
        self.alb_sg.add_ingress_rule(
            ec2.Peer.ipv4(config["vpc_cidr"]), ec2.Port.tcp(443),
            "HTTPS from within VPC",
        )

        self.lambda_sg = ec2.SecurityGroup(
            self, "SgLambda", vpc=self.vpc,
            description="Lambda - outbound only, no inbound",
            allow_all_outbound=True,
        )

        self.ecs_sg = ec2.SecurityGroup(
            self, "SgEcsTasks", vpc=self.vpc,
            description="ECS tasks - inbound 8000-8003 from ALB and Lambda",
            allow_all_outbound=True,
        )
        self.ecs_sg.add_ingress_rule(
            self.alb_sg, ec2.Port.tcp_range(8000, 8003),
            "ALB to ECS tasks",
        )
        self.ecs_sg.add_ingress_rule(
            self.lambda_sg, ec2.Port.tcp_range(8000, 8003),
            "Lambda to ECS tasks",
        )

        self.elasticache_sg = ec2.SecurityGroup(
            self, "SgElasticache", vpc=self.vpc,
            description="ElastiCache - inbound 6379 from ECS and Lambda",
        )
        self.elasticache_sg.add_ingress_rule(
            self.ecs_sg, ec2.Port.tcp(6379), "ECS to Redis",
        )
        self.elasticache_sg.add_ingress_rule(
            self.lambda_sg, ec2.Port.tcp(6379), "Lambda to Redis",
        )

        # ── Cloud Map ────────────────────────────────────────────────
        self.cloud_map_namespace = sd.PrivateDnsNamespace(
            self, "CloudMap", vpc=self.vpc,
            name="ominsights.local",
            description="OmInsights private service discovery",
        )

        # ── cdk-nag suppressions ─────────────────────────────────────
        NagSuppressions.add_resource_suppressions(
            self.vpc,
            [
                {"id": "AwsSolutions-VPC7",
                 "reason": "VPC Flow Logs deferred to P0B observability stack"},
            ],
            apply_to_children=True,
        )

        # ── SSM Parameters ───────────────────────────────────────────
        prefix = f"/ominsights/{env_name}/infra"

        ssm.StringParameter(self, "SsmVpcId",
            parameter_name=f"{prefix}/vpc-id",
            string_value=self.vpc.vpc_id)

        ssm.StringParameter(self, "SsmPrivateSubnetIds",
            parameter_name=f"{prefix}/private-subnet-ids",
            string_value=",".join(s.subnet_id for s in self.private_subnets))

        ssm.StringParameter(self, "SsmAlbSgId",
            parameter_name=f"{prefix}/alb-sg-id",
            string_value=self.alb_sg.security_group_id)

        ssm.StringParameter(self, "SsmEcsSgId",
            parameter_name=f"{prefix}/ecs-sg-id",
            string_value=self.ecs_sg.security_group_id)

        ssm.StringParameter(self, "SsmLambdaSgId",
            parameter_name=f"{prefix}/lambda-sg-id",
            string_value=self.lambda_sg.security_group_id)

        ssm.StringParameter(self, "SsmElasticacheSgId",
            parameter_name=f"{prefix}/elasticache-sg-id",
            string_value=self.elasticache_sg.security_group_id)

        ssm.StringParameter(self, "SsmCloudMapNamespaceId",
            parameter_name=f"{prefix}/cloudmap-namespace-id",
            string_value=self.cloud_map_namespace.namespace_id)

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "VpcId",
            value=self.vpc.vpc_id,
            export_name=f"ominsights-{env_name}-vpc-id")

        for i, s in enumerate(self.public_subnets):
            CfnOutput(self, f"PublicSubnet{i}",
                value=s.subnet_id,
                export_name=f"ominsights-{env_name}-public-subnet-{i}")

        for i, s in enumerate(self.private_subnets):
            CfnOutput(self, f"PrivateSubnet{i}",
                value=s.subnet_id,
                export_name=f"ominsights-{env_name}-private-subnet-{i}")

        for i, s in enumerate(self.data_subnets):
            CfnOutput(self, f"DataSubnet{i}",
                value=s.subnet_id,
                export_name=f"ominsights-{env_name}-data-subnet-{i}")

        CfnOutput(self, "AlbSgId",
            value=self.alb_sg.security_group_id,
            export_name=f"ominsights-{env_name}-alb-sg-id")

        CfnOutput(self, "EcsSgId",
            value=self.ecs_sg.security_group_id,
            export_name=f"ominsights-{env_name}-ecs-sg-id")

        CfnOutput(self, "LambdaSgId",
            value=self.lambda_sg.security_group_id,
            export_name=f"ominsights-{env_name}-lambda-sg-id")

        CfnOutput(self, "ElasticacheSgId",
            value=self.elasticache_sg.security_group_id,
            export_name=f"ominsights-{env_name}-elasticache-sg-id")

        CfnOutput(self, "CloudMapNamespaceId",
            value=self.cloud_map_namespace.namespace_id,
            export_name=f"ominsights-{env_name}-cloudmap-namespace-id")
