#!/bin/bash
# OIDC Federation setup logic (Placeholder script to be executed manually)

echo "Setting up OIDC Federation between AWS and GitHub..."

# The user must replace these values
GITHUB_ORG="<YOUR_GITHUB_ORG>"
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

echo "1. Register GitHub OIDC provider in AWS IAM:"
echo "aws iam create-open-id-connect-provider \\
  --url \"https://token.actions.githubusercontent.com\" \\
  --client-id-list \"sts.amazonaws.com\" \\
  --thumbprint-list \"6938fd4d98bab03faadb97b34396831e3780aea1\""

echo ""
echo "2. Create the deploy role with Trust Policy:"
cat <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::${AWS_ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringLike": {
          "token.actions.githubusercontent.com:sub": [
            "repo:${GITHUB_ORG}/ominsights-infra:ref:refs/heads/main",
            "repo:${GITHUB_ORG}/om-insights-*:ref:refs/heads/main"
          ]
        },
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        }
      }
    }
  ]
}
EOF

echo ""
echo "Please execute the above via AWS CLI or CDK."
