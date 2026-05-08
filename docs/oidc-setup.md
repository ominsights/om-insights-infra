# GitHub OIDC Federation Setup

> Current note: `OmInsightsPackageRegistry-prod` now manages the GitHub OIDC
> provider and the scoped `ominsights-shared-publish-prod` role for shared-layer
> CodeArtifact publishing. Use this document for broader deploy-role setup, not
> for the shared package publish path.

## Why OIDC
Eliminates long-lived IAM access keys in GitHub secrets.
GitHub Actions assumes an IAM role via short-lived OIDC tokens.

## Setup Steps

### 1. Create GitHub OIDC Provider (one-time)
```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1
```

### 2. Create Deploy Role
```bash
# Create trust policy (save as trust-policy.json)
cat > /tmp/trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringLike": {
        "token.actions.githubusercontent.com:sub": [
          "repo:YOUR_ORG/ominsights-infra:*",
          "repo:YOUR_ORG/om-insights-*:*"
        ]
      }
    }
  }]
}
EOF

aws iam create-role \
  --role-name ominsights-deploy-prod \
  --assume-role-policy-document file:///tmp/trust-policy.json
```

### 3. Attach Permissions
```bash
# CDK deploy needs broad permissions — scope down after P0A
aws iam attach-role-policy \
  --role-name ominsights-deploy-prod \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
```
> **P0B:** Replace AdministratorAccess with scoped policy.

### 4. GitHub Actions Usage
```yaml
- uses: aws-actions/configure-aws-credentials@v4
  with:
    role-to-assume: arn:aws:iam::ACCOUNT_ID:role/ominsights-deploy-prod
    aws-region: ap-south-1
```
