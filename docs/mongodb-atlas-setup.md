# MongoDB Atlas M10 Setup

## Cluster Configuration
- **Tier:** M10 ($57/month)
- **Region:** ap-south-1 (Mumbai)
- **Provider:** AWS
- **Connections:** 1,500 max (vs M0's 500)
- **Storage:** 10 GB

## Databases to Create
1. `business-service` — users, businesses, documents, document_chunks,
   sessions, otp_codes, knowledge_base_entries, projects
2. `mcp-server` — tools, tool_executions
3. `context-engine` — longterm_summaries

## Network Access
For P0A, add the NAT Gateway Elastic IP to the Atlas IP allowlist.
Get the EIP after deploying ParkableStack:
```bash
aws ec2 describe-addresses --region ap-south-1 \
  --filters "Name=tag:aws:cloudformation:stack-name,Values=OmInsightsParkable-prod" \
  --query 'Addresses[0].PublicIp' --output text
```

## Update Secrets Manager
After creating the cluster, update the connection string:
```bash
aws secretsmanager put-secret-value \
  --secret-id ominsights/prod/mongodb-uri \
  --secret-string '{"value":"mongodb+srv://user:pass@cluster.mongodb.net/"}'
```

## Shard Key Strategy (Future)
Primary shard key: `business_id` on all tenant-scoped collections.
Not implemented at P0 — documented for when horizontal scaling is needed.

## Growth Triggers (from design.md Section 8.1)
- document_chunks > 100K → add read replica
- document_chunks > 500K → Atlas Search dedicated
- tool_executions > 1M → TTL index + S3 archival
- Connection count > 80% → upgrade to M30
