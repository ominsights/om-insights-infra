#!/usr/bin/env python3
"""
OmInsights End-to-End Smoke Test.

Verifies all services are reachable and healthy after deployment.
Run after deploying all stacks + service-level infra.

Usage:
    python scripts/smoke_test.py --env prod
"""
import argparse
import json
import sys
import urllib.request
import urllib.error

import boto3


def check(name: str, passed: bool, detail: str = ""):
    status = "✅ PASS" if passed else "❌ FAIL"
    msg = f"  {status}  {name}"
    if detail:
        msg += f" — {detail}"
    print(msg)
    return passed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", default="prod")
    parser.add_argument("--region", default="ap-south-1")
    args = parser.parse_args()

    env = args.env
    region = args.region
    ssm = boto3.client("ssm", region_name=region)
    results = []

    print(f"\n=== OmInsights Smoke Test ({env}) ===\n")

    # 1. Check API Gateway URL exists in SSM
    try:
        api_url = ssm.get_parameter(
            Name=f"/ominsights/{env}/infra/api-gateway-url"
        )["Parameter"]["Value"]
        results.append(check("API Gateway URL in SSM", True, api_url))
    except Exception as e:
        results.append(check("API Gateway URL in SSM", False, str(e)))
        api_url = None

    # 2. Check API Gateway /health endpoint
    if api_url:
        try:
            req = urllib.request.Request(f"{api_url}/health", method="GET")
            with urllib.request.urlopen(req, timeout=10) as resp:
                results.append(check(
                    "API Gateway /health",
                    resp.status == 200,
                    f"HTTP {resp.status}",
                ))
        except Exception as e:
            results.append(check("API Gateway /health", False, str(e)))

    # 3. Check ALB DNS exists in SSM
    try:
        alb_dns = ssm.get_parameter(
            Name=f"/ominsights/{env}/infra/alb-dns"
        )["Parameter"]["Value"]
        results.append(check("ALB DNS in SSM", True, alb_dns))
    except Exception as e:
        results.append(check("ALB DNS in SSM", False, str(e)))

    # 4. Check ElastiCache endpoint exists in SSM
    try:
        redis_ep = ssm.get_parameter(
            Name=f"/ominsights/{env}/infra/elasticache-endpoint"
        )["Parameter"]["Value"]
        results.append(check("ElastiCache endpoint in SSM", True, redis_ep))
    except Exception as e:
        results.append(check("ElastiCache endpoint in SSM", False, str(e)))

    # 5. Check SQS queues exist
    sqs = boto3.client("sqs", region_name=region)
    for queue_name in ["document-input", "document-worker"]:
        try:
            ssm_key = f"/ominsights/{env}/infra/{queue_name.replace('document-', '')}-queue-url"
            # Use direct queue name lookup
            url = ssm.get_parameter(
                Name=f"/ominsights/{env}/infra/{'input' if 'input' in queue_name else 'worker'}-queue-url"
            )["Parameter"]["Value"]
            sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])
            results.append(check(f"SQS {queue_name}", True, "accessible"))
        except Exception as e:
            results.append(check(f"SQS {queue_name}", False, str(e)))

    # 6. Check Secrets Manager secrets exist
    sm = boto3.client("secretsmanager", region_name=region)
    for secret_name in [
        "mongodb-uri",
        "jwt-secret",
        "openai-api-key",
        "ce-api-key",
        "internal-service-api-key",
        "legal/ecourts-india-api-token",
    ]:
        try:
            secret = sm.get_secret_value(SecretId=f"ominsights/{env}/{secret_name}")
            secret_value = secret.get("SecretString") or ""
            ready = "REPLACE_ME" not in secret_value and bool(secret_value.strip())
            results.append(check(f"Secret {secret_name}", ready, "configured" if ready else "placeholder"))
        except Exception as e:
            results.append(check(f"Secret {secret_name}", False, str(e)))

    # 7. Check CloudFront distribution
    try:
        cf_domain = ssm.get_parameter(
            Name=f"/ominsights/{env}/infra/cf-domain-name"
        )["Parameter"]["Value"]
        results.append(check("CloudFront domain in SSM", True, cf_domain))
    except Exception:
        # CDN SSM param may not exist yet — check CfnOutput instead
        results.append(check("CloudFront domain in SSM", False, "not found"))

    # Summary
    passed = sum(1 for r in results if r)
    total = len(results)
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed")

    if passed == total:
        print("🎉 All checks passed — First Working Prod milestone!")
        sys.exit(0)
    else:
        print("⚠️  Some checks failed — review above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
