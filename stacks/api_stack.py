"""
OmInsightsApiStack — HTTP API Gateway, VPC Link, WAF.

WAF is attached to the internal ALB (HTTP API Gateway does not support
direct WAF association — only REST API, ALB, AppSync, and CloudFront do).
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    aws_apigatewayv2 as apigwv2,
    aws_ec2 as ec2,
    aws_elasticloadbalancingv2 as elbv2,
    aws_ssm as ssm,
    aws_wafv2 as wafv2,
)
from cdk_nag import NagSuppressions
from constructs import Construct


class OmInsightsApiStack(Stack):

    def __init__(
        self, scope: Construct, id: str, *,
        config: dict,
        alb: elbv2.IApplicationLoadBalancer,
        vpc: ec2.IVpc,
        private_subnets: list,
        alb_sg: ec2.ISecurityGroup,
        **kwargs,
    ):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]
        cors_allowed_origins = config.get("api_cors_allowed_origins") or []
        if env_name == "prod" and ("*" in cors_allowed_origins or not cors_allowed_origins):
            raise ValueError("Prod API CORS origins must be explicit; wildcard origins are not allowed")

        # ── VPC Link ─────────────────────────────────────────────────
        self.vpc_link = apigwv2.VpcLink(
            self, "VpcLink",
            vpc=vpc,
            subnets=ec2.SubnetSelection(subnets=private_subnets),
            security_groups=[alb_sg],
        )

        # ── HTTP API Gateway ─────────────────────────────────────────
        self.api = apigwv2.HttpApi(
            self, "HttpApi",
            api_name=f"ominsights-api-{env_name}",
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_headers=["authorization", "content-type", "x-api-key"],
                allow_methods=[apigwv2.CorsHttpMethod.ANY],
                allow_origins=cors_allowed_origins,
            ),
        )

        # ── WAF WebACL (attached to ALB — HTTP API doesn't support WAF) ──
        rate_limit = config.get("waf_rate_limit", 100)

        self.web_acl = wafv2.CfnWebACL(
            self, "WebAcl",
            default_action=wafv2.CfnWebACL.DefaultActionProperty(allow={}),
            scope="REGIONAL",
            visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True,
                metric_name=f"ominsights-{env_name}-waf",
                sampled_requests_enabled=True,
            ),
            rules=[
                # Rate-based rule
                wafv2.CfnWebACL.RuleProperty(
                    name="RateLimit",
                    priority=1,
                    action=wafv2.CfnWebACL.RuleActionProperty(block={}),
                    statement=wafv2.CfnWebACL.StatementProperty(
                        rate_based_statement=wafv2.CfnWebACL.RateBasedStatementProperty(
                            limit=rate_limit,
                            aggregate_key_type="IP",
                        ),
                    ),
                    visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True,
                        metric_name="RateLimit",
                        sampled_requests_enabled=True,
                    ),
                ),
                # AWS Managed Rules — Common Rule Set
                wafv2.CfnWebACL.RuleProperty(
                    name="AWSManagedCommon",
                    priority=2,
                    override_action=wafv2.CfnWebACL.OverrideActionProperty(none={}),
                    statement=wafv2.CfnWebACL.StatementProperty(
                        managed_rule_group_statement=(
                            wafv2.CfnWebACL.ManagedRuleGroupStatementProperty(
                                vendor_name="AWS",
                                name="AWSManagedRulesCommonRuleSet",
                            )
                        ),
                    ),
                    visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True,
                        metric_name="AWSManagedCommon",
                        sampled_requests_enabled=True,
                    ),
                ),
            ],
        )

        # Associate WAF with the internal ALB
        wafv2.CfnWebACLAssociation(
            self, "WafAlbAssociation",
            resource_arn=alb.load_balancer_arn,
            web_acl_arn=self.web_acl.attr_arn,
        )

        # ── cdk-nag suppressions ─────────────────────────────────────
        NagSuppressions.add_stack_suppressions(self, [
            {"id": "AwsSolutions-APIG1",
             "reason": "API Gateway access logging configured at P0B"},
            {"id": "AwsSolutions-APIG4",
             "reason": "JWT authorizer wired when service stacks deploy"},
        ])

        # ── SSM Parameters ───────────────────────────────────────────
        prefix = f"/ominsights/{env_name}/infra"

        ssm.StringParameter(self, "SsmApiGatewayUrl",
            parameter_name=f"{prefix}/api-gateway-url",
            string_value=self.api.api_endpoint)

        ssm.StringParameter(self, "SsmApiGatewayId",
            parameter_name=f"{prefix}/api-gateway-id",
            string_value=self.api.api_id)

        ssm.StringParameter(self, "SsmApiVpcLinkId",
            parameter_name=f"{prefix}/api-vpc-link-id",
            string_value=self.vpc_link.vpc_link_id)

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "ApiGatewayUrl",
            value=self.api.api_endpoint,
            export_name=f"ominsights-{env_name}-api-gateway-url")

        CfnOutput(self, "ApiGatewayId",
            value=self.api.api_id,
            export_name=f"ominsights-{env_name}-api-gateway-id")
