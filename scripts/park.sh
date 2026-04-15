#!/bin/bash
# Park OmInsights environment — destroy expensive idle resources.
# Saves ~$87/month by removing NAT, ALB, VPC endpoints, ElastiCache.
# Stateful resources (VPC, S3, SQS, SNS, Secrets, SSM) are preserved.
#
# Usage: ./scripts/park.sh [env]
# Default: prod

set -e

ENV=${1:-prod}
REGION="ap-south-1"
CLUSTER="ominsights-cluster-${ENV}"
SERVICE="context-engine-service"

echo "=== Parking OmInsights ${ENV} environment ==="

# Step 1: Scale ECS to zero (if service exists)
echo "[1/2] Scaling ECS to zero..."
if aws ecs describe-services \
    --cluster "$CLUSTER" --services "$SERVICE" \
    --region "$REGION" --query 'services[0].status' \
    --output text 2>/dev/null | grep -q ACTIVE; then
  aws ecs update-service \
    --cluster "$CLUSTER" --service "$SERVICE" \
    --desired-count 0 --region "$REGION" > /dev/null
  echo "  Waiting for ECS tasks to drain..."
  aws ecs wait services-stable \
    --cluster "$CLUSTER" --services "$SERVICE" \
    --region "$REGION"
  echo "  ECS scaled to zero."
else
  echo "  ECS service not found — skipping."
fi

# Step 2: Destroy parkable resources
echo "[2/2] Destroying parkable resources..."
cd "$(dirname "$0")/.."
npx cdk destroy "OmInsightsParkable-${ENV}" \
  --context env="$ENV" --force

echo ""
echo "=== Environment ${ENV} parked ==="
echo "Monthly cost: ~\$64 (MongoDB + Secrets + S3 + CloudWatch)"
echo "To unpark: ./scripts/unpark.sh ${ENV}"
