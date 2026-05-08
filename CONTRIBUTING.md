# Contributing to om-insights-infra

The infra repo owns base/shared AWS infrastructure for OmInsights: network, storage, messaging, API edge, CDN, observability, secrets, parkable resources, and the CodeArtifact package registry.

## Prerequisites

Baseline OmInsights tools: Python 3.11, Node.js 20+ for current UI/CDK tooling, AWS CLI, and Docker. Install only the tools needed by this repo.

- Python 3.11
- Node.js and AWS CDK CLI
- AWS CLI authenticated to account `119623945317`
- Docker for image-build validation when touching service deployment paths

## Configure Pip

```bash
aws codeartifact login --tool pip --domain ominsights --domain-owner 119623945317 --repository ominsights-python --region ap-south-1
```

The infra repo itself does not import `ominsights-shared`; this command is included so every OmInsights repo has the same private-package bootstrap note.

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

## Configure Environment

```bash
cp .env.example .env
```

Fill local values only. Never commit real secrets.

## Run Locally

```bash
cdk synth --context env=prod
```

## Test

```bash
python -m compileall app.py stacks config ominsights_constructs
```

## Verify

```bash
cdk synth --context env=prod
```

## Shared Layer

The infra repo owns the CodeArtifact stack used by `ominsights-shared`, but it does not import the package at runtime.

Shared repo: https://github.com/ominsights/ominsights-shared

Platform onboarding: https://github.com/ominsights/ominsights-docs/blob/main/ONBOARDING.md
