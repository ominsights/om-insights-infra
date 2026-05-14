"""
OmInsightsCdnStack — CloudFront distribution with S3 OAC origin.

Serves the Angular Admin Portal as a single-page application.
Uses OAI (Origin Access Identity) to avoid cross-stack circular dependency
that OAC causes when the bucket is in a different stack.
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    Duration,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_s3 as s3,
    aws_ssm as ssm,
)
from cdk_nag import NagSuppressions
from constructs import Construct


class OmInsightsCdnStack(Stack):

    def __init__(
        self, scope: Construct, id: str, *,
        config: dict,
        assets_bucket: s3.IBucket,
        **kwargs,
    ):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]

        # ── Security headers policy ──────────────────────────────────
        security_headers = cloudfront.ResponseHeadersPolicy(
            self, "SecurityHeaders",
            response_headers_policy_name=f"ominsights-{env_name}-security-headers",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(
                    override=True,
                ),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.DENY,
                    override=True,
                ),
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.seconds(31536000),
                    override=True,
                ),
            ),
        )

        # ── CloudFront distribution ──────────────────────────────────
        # Use S3BucketOrigin with OAI to avoid cross-stack circular dependency
        # that OAC causes when bucket is in StorageStack.
        self.distribution = cloudfront.Distribution(
            self, "Distribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_identity(
                    assets_bucket,
                ),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                response_headers_policy=security_headers,
            ),
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=403,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=Duration.minutes(5),
                ),
                cloudfront.ErrorResponse(
                    http_status=404,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=Duration.minutes(5),
                ),
            ],
            default_root_object="index.html",
            price_class=cloudfront.PriceClass.PRICE_CLASS_200,
            comment=f"OmInsights {env_name} Admin Portal CDN",
        )

        # ── cdk-nag suppressions ─────────────────────────────────────
        NagSuppressions.add_resource_suppressions(
            self.distribution,
            [
                {"id": "AwsSolutions-CFR1",
                 "reason": "Geo restriction not required at P0"},
                {"id": "AwsSolutions-CFR2",
                 "reason": "WAF on CloudFront deferred — WAF is on ALB"},
                {"id": "AwsSolutions-CFR3",
                 "reason": "CloudFront access logging deferred to P0B"},
                {"id": "AwsSolutions-CFR4",
                 "reason": "Custom SSL cert deferred — using default CloudFront cert"},
            ],
            apply_to_children=True,
        )

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "CloudFrontDistributionId",
            value=self.distribution.distribution_id,
            export_name=f"ominsights-{env_name}-cf-distribution-id")

        CfnOutput(self, "CloudFrontDomainName",
            value=self.distribution.distribution_domain_name,
            export_name=f"ominsights-{env_name}-cf-domain-name")

        ssm.StringParameter(
            self,
            "CloudFrontDomainNameParameter",
            parameter_name=f"/ominsights/{env_name}/infra/cf-domain-name",
            string_value=self.distribution.distribution_domain_name,
        )
