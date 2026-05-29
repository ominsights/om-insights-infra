"""
Production environment configuration.

All sizing, naming, and feature flags for the prod environment.
Consumed by CDK stacks via: app.node.try_get_context("env")
"""

PROD_CONFIG = {
    "env_name": "prod",
    "region": "ap-south-1",

    # VPC
    "vpc_cidr": "10.0.0.0/16",

    # ECS — CE+MCP sidecar
    "ecs_task_cpu": 512,        # 0.5 vCPU
    "ecs_task_memory": 1024,    # 1 GB
    "ecs_min_tasks": 1,
    "ecs_max_tasks": 4,
    "ecs_ce_cpu": 256,
    "ecs_ce_memory": 512,
    "ecs_mcp_cpu": 256,
    "ecs_mcp_memory": 512,

    # Lambda — Business Service
    "bs_lambda_memory": 512,
    "bs_lambda_timeout": 30,

    # Lambda — File Processing
    "fp_router_memory": 256,
    "fp_router_timeout": 30,
    "fp_worker_memory": 1024,
    "fp_worker_timeout": 300,
    "fp_reindex_memory": 1024,
    "fp_reindex_timeout": 900,

    # ElastiCache
    "elasticache_max_ecpu": 1000,
    "elasticache_max_storage_gb": 1,

    # SQS
    "input_queue_visibility_timeout": 180,
    "worker_queue_visibility_timeout": 1800,
    "dlq_retention_days": 14,
    "max_receive_count": 3,

    # CloudWatch
    "log_retention_days": 7,
    # Required before prod synth/deploy. Pass -c alarm_email=ops@example.com
    # if keeping committed config free of personal/operator addresses.
    "alarm_email": None,
    "allow_missing_alarm_subscriber": False,

    # WAF
    "waf_rate_limit": 100,  # per 5 min per IP
    "api_cors_allowed_origins": [
        "https://ominsights.in",
        "https://www.ominsights.in",
        "https://app.ominsights.in",
    ],

    # Python package registry
    "codeartifact_domain": "ominsights",
    "codeartifact_python_repository": "ominsights-python",
    "github_actions_owner": "ominsights",
    "github_shared_package_repository": "ominsights-shared",
    "github_codeartifact_read_repositories": [
        "om-insights-business-service",
        "om-insights-context-engine",
        "om-insights-mcp-servers",
        "om-insights-file-processing",
        "om-insights-infra",
    ],

    # Tags
    "tags": {
        "project": "ominsights",
        "environment": "prod",
    },
}
