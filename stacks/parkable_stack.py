"""
OmInsightsParkableStack — NAT Gateway, ALB, VPC endpoints, ElastiCache.

Everything in this stack costs money when idle and can be destroyed/recreated.
Destroying this stack saves ~$87/month during idle periods.
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    aws_ec2 as ec2,
    aws_elasticache as elasticache_module,
    aws_elasticloadbalancingv2 as elbv2,
    aws_ssm as ssm,
)
from cdk_nag import NagSuppressions
from constructs import Construct


class OmInsightsParkableStack(Stack):

    def __init__(
        self, scope: Construct, id: str, *,
        config: dict,
        vpc: ec2.IVpc,
        private_subnets: list,
        public_subnets: list,
        data_subnets: list,
        alb_sg: ec2.ISecurityGroup,
        elasticache_sg: ec2.ISecurityGroup,
        **kwargs,
    ):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]

        # ── NAT Gateway ──────────────────────────────────────────────
        eip = ec2.CfnEIP(self, "NatEip", domain="vpc")

        self.nat_gateway = ec2.CfnNatGateway(
            self, "NatGateway",
            subnet_id=public_subnets[0].subnet_id,
            allocation_id=eip.attr_allocation_id,
        )

        # Add 0.0.0.0/0 → NAT route to every private and data subnet
        for i, subnet in enumerate(private_subnets):
            ec2.CfnRoute(
                self, f"PrivateNatRoute{i}",
                route_table_id=subnet.route_table.route_table_id,
                destination_cidr_block="0.0.0.0/0",
                nat_gateway_id=self.nat_gateway.ref,
            )

        for i, subnet in enumerate(data_subnets):
            ec2.CfnRoute(
                self, f"DataNatRoute{i}",
                route_table_id=subnet.route_table.route_table_id,
                destination_cidr_block="0.0.0.0/0",
                nat_gateway_id=self.nat_gateway.ref,
            )

        # ── Internal ALB ─────────────────────────────────────────────
        self.alb = elbv2.ApplicationLoadBalancer(
            self, "InternalAlb",
            vpc=vpc,
            internet_facing=False,
            security_group=alb_sg,
            vpc_subnets=ec2.SubnetSelection(
                subnets=private_subnets,
            ),
        )

        self.alb_listener = self.alb.add_listener(
            "HttpListener", port=80, open=False,
        )
        self.alb_listener.add_action(
            "Default",
            action=elbv2.ListenerAction.fixed_response(
                status_code=404,
                content_type="text/plain",
                message_body="Not Found",
            ),
        )

        # ── VPC Interface Endpoints ──────────────────────────────────
        sm_endpoint = ec2.InterfaceVpcEndpoint(
            self, "SecretsManagerEndpoint",
            vpc=vpc,
            service=ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER,
            subnets=ec2.SubnetSelection(subnets=private_subnets),
        )

        bedrock_endpoint = ec2.InterfaceVpcEndpoint(
            self, "BedrockRuntimeEndpoint",
            vpc=vpc,
            service=ec2.InterfaceVpcEndpointAwsService("bedrock-runtime"),
            subnets=ec2.SubnetSelection(subnets=private_subnets),
        )

        for ep in [sm_endpoint, bedrock_endpoint]:
            NagSuppressions.add_resource_suppressions(
                ep,
                [{"id": "CdkNagValidationFailure",
                  "reason": "VPC CIDR is an intrinsic ref — cdk-nag cannot evaluate"}],
                apply_to_children=True,
            )

        # ── ElastiCache Serverless (Redis) ───────────────────────────
        self.elasticache = elasticache_module.CfnServerlessCache(
            self, "Redis",
            engine="redis",
            serverless_cache_name=f"ominsights-sessions-{env_name}",
            security_group_ids=[elasticache_sg.security_group_id],
            subnet_ids=[s.subnet_id for s in data_subnets],
            cache_usage_limits=elasticache_module.CfnServerlessCache.CacheUsageLimitsProperty(
                ecpu_per_second=elasticache_module.CfnServerlessCache.ECPUPerSecondProperty(
                    maximum=config.get("elasticache_max_ecpu", 1000),
                ),
                data_storage=elasticache_module.CfnServerlessCache.DataStorageProperty(
                    maximum=config.get("elasticache_max_storage_gb", 1),
                    unit="GB",
                ),
            ),
        )

        # ── cdk-nag suppressions ─────────────────────────────────────
        NagSuppressions.add_resource_suppressions(
            self.alb,
            [{"id": "AwsSolutions-ELB2",
              "reason": "ALB access logs deferred to P0B — internal ALB only"}],
            apply_to_children=True,
        )
        NagSuppressions.add_resource_suppressions(
            self.alb_listener,
            [{"id": "AwsSolutions-ELB2",
              "reason": "ALB access logs deferred to P0B — internal ALB only"}],
            apply_to_children=True,
        )

        # ── SSM Parameters ───────────────────────────────────────────
        prefix = f"/ominsights/{env_name}/infra"

        ssm.StringParameter(self, "SsmAlbArn",
            parameter_name=f"{prefix}/alb-arn",
            string_value=self.alb.load_balancer_arn)

        ssm.StringParameter(self, "SsmAlbDns",
            parameter_name=f"{prefix}/alb-dns",
            string_value=self.alb.load_balancer_dns_name)

        ssm.StringParameter(self, "SsmAlbListenerArn",
            parameter_name=f"{prefix}/alb-listener-arn",
            string_value=self.alb_listener.listener_arn)

        ssm.StringParameter(self, "SsmElasticacheEndpoint",
            parameter_name=f"{prefix}/elasticache-endpoint",
            string_value=self.elasticache.attr_endpoint_address)

        ssm.StringParameter(self, "SsmRedisEndpoint",
            parameter_name=f"{prefix}/redis-endpoint",
            string_value=self.elasticache.attr_endpoint_address)

        ssm.StringParameter(self, "SsmRedisPort",
            parameter_name=f"{prefix}/redis-port",
            string_value="6379")

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "AlbArn",
            value=self.alb.load_balancer_arn,
            export_name=f"ominsights-{env_name}-alb-arn")

        CfnOutput(self, "AlbDnsName",
            value=self.alb.load_balancer_dns_name,
            export_name=f"ominsights-{env_name}-alb-dns")

        CfnOutput(self, "AlbListenerArn",
            value=self.alb_listener.listener_arn,
            export_name=f"ominsights-{env_name}-alb-listener-arn")

        CfnOutput(self, "ElastiCacheEndpoint",
            value=self.elasticache.attr_endpoint_address,
            export_name=f"ominsights-{env_name}-elasticache-endpoint")
