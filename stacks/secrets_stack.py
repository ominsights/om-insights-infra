from aws_cdk import (
    Stack,
    aws_secretsmanager as secretsmanager,
    aws_ssm as ssm
)
from constructs import Construct

class OmInsightsSecretsStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        # 1. Secret Placeholders
        secrets = [
            "mongodb-uri",
            "jwt-secret",
            "openai-api-key",
            "llamaparse-api-key",
            "ce-api-key",
            "internal-service-api-key",
            "legal/ecourts-india-api-token"
        ]

        for secret_name in secrets:
            secret = secretsmanager.Secret(
                self, f"Secret-{secret_name.replace('/', '-')}",
                secret_name=f"ominsights/prod/{secret_name}",
                description=f"Placeholder for {secret_name}",
                # create secret with dummy payload. Admins MUST overwrite this via CLI.
                generate_secret_string=secretsmanager.SecretStringGenerator(
                    secret_string_template='{"value": "REPLACE_ME"}',
                    generate_string_key="placeholder"
                )
            )
            from cdk_nag import NagSuppressions
            NagSuppressions.add_resource_suppressions(
                secret,
                [{"id": "AwsSolutions-SMG4", "reason": "These are 3rd party API keys without AWS lambda rotation support."}]
            )

        # 2. String Parameters for service config
        ssm.StringParameter(
            self, "ParamContextEngineBsUrl",
            parameter_name="/ominsights/prod/context-engine/business-service-url",
            string_value="REPLACE_WITH_ALB_DNS_AFTER_PARKABLE_DEPLOY"
        )
        
        ssm.StringParameter(
            self, "ParamContextEngineBedrockModel",
            parameter_name="/ominsights/prod/context-engine/bedrock-model-id",
            string_value="anthropic.claude-3-haiku-20240307-v1:0"
        )

        ssm.StringParameter(
            self, "ParamContextEngineLlmProvider",
            parameter_name="/ominsights/prod/context-engine/llm-provider",
            string_value="openai"
        )

        ssm.StringParameter(
            self, "ParamContextEngineOpenAiModel",
            parameter_name="/ominsights/prod/context-engine/openai-model",
            string_value="gpt-4.1"
        )

        ssm.StringParameter(
            self, "ParamContextEngineMcpLlmProvider",
            parameter_name="/ominsights/prod/context-engine/mcp-llm-provider",
            string_value="openai"
        )

        ssm.StringParameter(
            self, "ParamContextEngineMcpOpenAiModel",
            parameter_name="/ominsights/prod/context-engine/mcp-openai-model",
            string_value="gpt-4.1-mini"
        )

        ssm.StringParameter(
            self, "ParamContextEngineMcpEmbeddingProvider",
            parameter_name="/ominsights/prod/context-engine/mcp-embedding-provider",
            string_value="bedrock"
        )
        
        ssm.StringParameter(
            self, "ParamFpEmbeddingModel",
            parameter_name="/ominsights/prod/file-processing/embedding-model-id",
            string_value="amazon.titan-embed-text-v2:0"
        )

        ssm.StringParameter(
            self, "ParamFpEmbeddingDimensions",
            parameter_name="/ominsights/prod/file-processing/embedding-dimensions",
            string_value="1024"
        )
