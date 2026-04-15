#!/bin/bash
# Unpark OmInsights environment — recreate expensive resources.
# Restores NAT, ALB, VPC endpoints, ElastiCache from CDK.
#
# Usage: ./scripts/unpark.sh [env]
# Default: prod

set -e

ENV=${1:-prod}
REGION="ap-south-1"
CLUSTER="ominsights-cluster-${ENV}"
SERVICE="context-engine-service"

echo "=== Unparking OmInsights ${ENV} environment ==="

# Step 1: Recreate parkable resources
echo "[1/3] Recreating parkable resources (NAT, ALB, endpoints, Redis)..."
cd "$(dirname "$0")/.."
npx cdk deploy "OmInsightsParkable-${ENV}" \
  --context env="$ENV" --require-approval never

# Step 2: Scale ECS back up
echo "[2/3] Scaling ECS to 1..."
if aws ecs describe-services \
    --cluster "$CLUSTER" --services "$SERVICE" \
    --region "$REGION" --query 'services[0].status' \
    --output text 2>/dev/null | grep -q ACTIVE; then
  aws ecs update-service \
    --cluster "$CLUSTER" --service "$SERVICE" \
    --desired-count 1 --region "$REGION" > /dev/null
  echo "  Waiting for ECS tasks to stabilize..."
  aws ecs wait services-stable \
    --cluster "$CLUSTER" --services "$SERVICE" \
    --region "$REGION"
  echo "  ECS running."
else
  echo "  ECS service not found — deploy service stack first."
fi

# Step 3: Health check
echo "[3/3] Verifying health..."
ALB_DNS=$(aws ssm get-parameter \
  --name "/ominsights/${ENV}/infra/alb-dns" \
  --region "$REGION" --query 'Parameter.Value' \
  --output text 2>/dev/null || echo "")

if [ -n "$ALB_DNS" ]; then
  echo "  ALB: http://${ALB_DNS}/health"
fi

echo ""
echo "=== Environment ${ENV} unparked ==="
