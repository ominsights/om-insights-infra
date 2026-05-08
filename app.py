#!/usr/bin/env python3
"""
OmInsights Infrastructure — CDK App Entry Point.

Deploys base infrastructure stacks for the OmInsights platform.
Service-level stacks (BS Lambda, CE ECS, FP Lambda) live in each
service repo's infra/ directory and consume exports from these stacks.

Usage:
    cdk synth --context env=prod
    cdk deploy --all --context env=prod
    cdk destroy OmInsightsParkableStack --context env=prod --force
"""
import aws_cdk as cdk
from cdk_nag import AwsSolutionsChecks

from config.prod import PROD_CONFIG
from stacks.network_stack import OmInsightsNetworkStack
from stacks.storage_stack import OmInsightsStorageStack
from stacks.parkable_stack import OmInsightsParkableStack
from stacks.messaging_stack import OmInsightsMessagingStack
from stacks.api_stack import OmInsightsApiStack
from stacks.cdn_stack import OmInsightsCdnStack
from stacks.observability_stack import OmInsightsObservabilityStack
from stacks.secrets_stack import OmInsightsSecretsStack
from stacks.package_registry_stack import OmInsightsPackageRegistryStack

app = cdk.App()

# Resolve environment config
env_name = app.node.try_get_context("env") or "prod"
if env_name == "prod":
    config = PROD_CONFIG
else:
    config = PROD_CONFIG  # P0A: single env only

aws_env = cdk.Environment(
    region=config["region"],
)

# Apply cdk-nag AwsSolutionsChecks to all stacks
cdk.Aspects.of(app).add(AwsSolutionsChecks(verbose=True))

# Apply global tags
for key, value in config["tags"].items():
    cdk.Tags.of(app).add(key, value)

# ── Phase 1: Foundation ──────────────────────────────────────────────
network = OmInsightsNetworkStack(
    app, f"OmInsightsNetwork-{env_name}",
    env=aws_env, config=config,
)

storage = OmInsightsStorageStack(
    app, f"OmInsightsStorage-{env_name}",
    env=aws_env, config=config,
)

package_registry = OmInsightsPackageRegistryStack(
    app, f"OmInsightsPackageRegistry-{env_name}",
    env=aws_env, config=config,
)

# ── Phase 1.5: Parkable Resources ───────────────────────────────────
parkable = OmInsightsParkableStack(
    app, f"OmInsightsParkable-{env_name}",
    env=aws_env, config=config,
    vpc=network.vpc,
    private_subnets=network.private_subnets,
    public_subnets=network.public_subnets,
    data_subnets=network.data_subnets,
    alb_sg=network.alb_sg,
    elasticache_sg=network.elasticache_sg,
)

# ── Phase 2: Messaging + API ────────────────────────────────────────
messaging = OmInsightsMessagingStack(
    app, f"OmInsightsMessaging-{env_name}",
    env=aws_env, config=config,
)

api = OmInsightsApiStack(
    app, f"OmInsightsApi-{env_name}",
    env=aws_env, config=config,
    alb=parkable.alb,
    vpc=network.vpc,
    private_subnets=network.private_subnets,
    alb_sg=network.alb_sg,
)

# ── Phase 4: Edge + Observability ───────────────────────────────────
cdn = OmInsightsCdnStack(
    app, f"OmInsightsCdn-{env_name}",
    env=aws_env, config=config,
    assets_bucket=storage.assets_bucket,
)

observability = OmInsightsObservabilityStack(
    app, f"OmInsightsObservability-{env_name}",
    env=aws_env, config=config,
    input_dlq=messaging.input_dlq,
    worker_dlq=messaging.worker_dlq,
)

# ── Phase 3: Secrets + Config ───────────────────────────────────────
secrets = OmInsightsSecretsStack(
    app, f"OmInsightsSecrets-{env_name}",
    env=aws_env,
)

app.synth()
