# Context Engine CORS Learnings

## Incident

Frontend requests from CloudFront to:

- `https://eb7o5qf02e.execute-api.ap-south-1.amazonaws.com/v1/context-engine`

started failing in the browser with:

- `No 'Access-Control-Allow-Origin' header is present`

The failure happened only on the Context Engine path, not on the Business Service Lambda routes.

## Root Cause

The failing request included:

- `Content-Type: application/json`
- `X-API-Key: ...`
- sometimes `Authorization: Bearer ...`

That forced a browser preflight `OPTIONS` request.

The deployed HTTP API Gateway CORS config only allowed:

- `authorization`
- `content-type`

It did **not** allow:

- `x-api-key`

As a result, the preflight for the CE route failed before the browser allowed the real `POST`.

## Why This Was Easy To Misread

The CE route is not a simple Lambda route. It is:

- Browser
- CloudFront
- HTTP API Gateway
- VPC Link
- internal ALB
- Context Engine ECS

Because the route is created with low-level `CfnRoute` + `HTTP_PROXY`, preflight behavior is less obvious than the Business Service routes.

Two things can be true at the same time:

- API Gateway CORS must allow every browser-requested header.
- Context Engine should still return correct CORS headers itself for routed `OPTIONS` and normal responses.

Do not rely on one layer accidentally compensating for the other.

## Verification That Identified The Issue

Direct preflight test that worked:

```bash
curl -i -X OPTIONS 'https://eb7o5qf02e.execute-api.ap-south-1.amazonaws.com/v1/context-engine' \
  -H 'Origin: https://d1gv3zl2cx2tt8.cloudfront.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,authorization'
```

Direct preflight test that failed:

```bash
curl -i -X OPTIONS 'https://eb7o5qf02e.execute-api.ap-south-1.amazonaws.com/v1/context-engine' \
  -H 'Origin: https://d1gv3zl2cx2tt8.cloudfront.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,authorization,x-api-key'
```

Live API inspection confirmed the deployed Gateway CORS config was missing `x-api-key`:

```bash
aws apigatewayv2 get-api --api-id eb7o5qf02e --region ap-south-1
```

## Permanent Fix

1. API Gateway CORS config must explicitly allow:
   - `authorization`
   - `content-type`
   - `x-api-key`
2. Context Engine must explicitly configure CORS instead of depending on wildcard behavior.
3. Context Engine must keep a deterministic `OPTIONS /v1/context-engine` fallback handler.
4. Frontend auth behavior must not be used as a CORS workaround.

## Operational Rules

When adding any browser-sent header to CE requests:

1. update frontend code
2. update API Gateway `cors_preflight.allow_headers`
3. update CE CORS allow-headers
4. deploy the affected stack before testing in browser

When debugging future CORS issues:

1. inspect browser preflight request headers exactly
2. verify live API Gateway CORS with `aws apigatewayv2 get-api`
3. test the preflight directly with `curl -X OPTIONS`
4. do not assume repo code matches the deployed API

## Files Changed For This Fix

- `om-insights-infra/stacks/api_stack.py`
- `om-insights-context-engine/context_engine/app.py`
- `om-insights-context-engine/context_engine/config/cors.py`
- `om-insights-context-engine/context_engine/api/routers/query.py`
