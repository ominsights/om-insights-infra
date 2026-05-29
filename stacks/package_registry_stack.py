"""
OmInsightsPackageRegistryStack — private Python package registry.

The shared layer publishes here first. Service Docker and Lambda package builds
install pinned `ominsights-shared` versions from this CodeArtifact repository.
"""
from aws_cdk import (
    Aws,
    CfnOutput,
    Stack,
    aws_codeartifact as codeartifact,
    aws_iam as iam,
    aws_ssm as ssm,
)
from constructs import Construct
from cdk_nag import NagSuppressions


class OmInsightsPackageRegistryStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, config: dict, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        env_name = config["env_name"]
        domain_name = config.get("codeartifact_domain", "ominsights")
        repository_name = config.get("codeartifact_python_repository", "ominsights-python")
        github_owner = config.get("github_actions_owner", "ominsights")
        github_shared_repo = config.get("github_shared_package_repository", "ominsights-shared")
        github_read_repos = config.get("github_codeartifact_read_repositories", [])

        domain = codeartifact.CfnDomain(
            self,
            "PythonPackageDomain",
            domain_name=domain_name,
        )

        repository = codeartifact.CfnRepository(
            self,
            "PythonPackageRepository",
            domain_name=domain_name,
            repository_name=repository_name,
            description="Private Python packages for OmInsights services",
            external_connections=["public:pypi"],
        )
        repository.add_dependency(domain)

        prefix = f"/ominsights/{env_name}/package-registry"
        ssm.StringParameter(
            self,
            "SsmCodeArtifactDomain",
            parameter_name=f"{prefix}/codeartifact-domain",
            string_value=domain_name,
        )
        ssm.StringParameter(
            self,
            "SsmCodeArtifactRepository",
            parameter_name=f"{prefix}/python-repository",
            string_value=repository_name,
        )
        ssm.StringParameter(
            self,
            "SsmCodeArtifactRegion",
            parameter_name=f"{prefix}/region",
            string_value=self.region,
        )

        github_oidc_provider = iam.OpenIdConnectProvider(
            self,
            "GitHubActionsOidcProvider",
            url="https://token.actions.githubusercontent.com",
            client_ids=["sts.amazonaws.com"],
        )

        publish_role = iam.Role(
            self,
            "SharedLayerPublishRole",
            role_name=f"ominsights-shared-publish-{env_name}",
            assumed_by=iam.FederatedPrincipal(
                github_oidc_provider.open_id_connect_provider_arn,
                conditions={
                    "StringEquals": {
                        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                    },
                    "StringLike": {
                        "token.actions.githubusercontent.com:sub": f"repo:{github_owner}/{github_shared_repo}:*",
                    },
                },
                assume_role_action="sts:AssumeRoleWithWebIdentity",
            ),
            description="GitHub Actions role for publishing ominsights-shared to CodeArtifact",
        )

        read_role = iam.Role(
            self,
            "CodeArtifactReadRole",
            role_name=f"ominsights-codeartifact-read-{env_name}",
            assumed_by=iam.FederatedPrincipal(
                github_oidc_provider.open_id_connect_provider_arn,
                conditions={
                    "StringEquals": {
                        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                    },
                    "StringLike": {
                        "token.actions.githubusercontent.com:sub": [
                            f"repo:{github_owner}/{repo}:*" for repo in github_read_repos
                        ],
                    },
                },
                assume_role_action="sts:AssumeRoleWithWebIdentity",
            ),
            description="GitHub Actions role for installing private OmInsights Python packages from CodeArtifact",
        )

        domain_arn = f"arn:{Aws.PARTITION}:codeartifact:{self.region}:{self.account}:domain/{domain_name}"
        repository_arn = (
            f"arn:{Aws.PARTITION}:codeartifact:{self.region}:{self.account}:repository/"
            f"{domain_name}/{repository_name}"
        )
        package_arn = (
            f"arn:{Aws.PARTITION}:codeartifact:{self.region}:{self.account}:package/"
            f"{domain_name}/{repository_name}/pypi//ominsights-shared"
        )

        publish_role.add_to_policy(
            iam.PolicyStatement(
                actions=["codeartifact:GetAuthorizationToken"],
                resources=[domain_arn],
            )
        )
        read_role.add_to_policy(
            iam.PolicyStatement(
                actions=["codeartifact:GetAuthorizationToken"],
                resources=[domain_arn],
            )
        )
        publish_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "codeartifact:DescribeRepository",
                    "codeartifact:GetRepositoryEndpoint",
                    "codeartifact:ReadFromRepository",
                ],
                resources=[repository_arn],
            )
        )
        read_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "codeartifact:DescribeRepository",
                    "codeartifact:GetRepositoryEndpoint",
                    "codeartifact:ReadFromRepository",
                ],
                resources=[repository_arn],
            )
        )
        publish_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "codeartifact:ListPackageVersions",
                    "codeartifact:PublishPackageVersion",
                    "codeartifact:PutPackageMetadata",
                ],
                resources=[package_arn],
            )
        )
        publish_role.add_to_policy(
            iam.PolicyStatement(
                actions=["sts:GetServiceBearerToken"],
                conditions={"StringEquals": {"sts:AWSServiceName": "codeartifact.amazonaws.com"}},
                resources=["*"],
            )
        )
        read_role.add_to_policy(
            iam.PolicyStatement(
                actions=["sts:GetServiceBearerToken"],
                conditions={"StringEquals": {"sts:AWSServiceName": "codeartifact.amazonaws.com"}},
                resources=["*"],
            )
        )
        NagSuppressions.add_resource_suppressions(
            publish_role,
            [{
                "id": "AwsSolutions-IAM5",
                "reason": "sts:GetServiceBearerToken for CodeArtifact requires Resource '*' and is constrained by sts:AWSServiceName.",
            }],
            apply_to_children=True,
        )
        NagSuppressions.add_resource_suppressions(
            read_role,
            [{
                "id": "AwsSolutions-IAM5",
                "reason": "sts:GetServiceBearerToken for CodeArtifact requires Resource '*' and is constrained by sts:AWSServiceName.",
            }],
            apply_to_children=True,
        )

        ssm.StringParameter(
            self,
            "SsmGitHubPublishRoleArn",
            parameter_name=f"{prefix}/github-publish-role-arn",
            string_value=publish_role.role_arn,
        )
        ssm.StringParameter(
            self,
            "SsmGitHubReadRoleArn",
            parameter_name=f"{prefix}/github-read-role-arn",
            string_value=read_role.role_arn,
        )

        CfnOutput(
            self,
            "CodeArtifactDomain",
            value=domain_name,
            export_name=f"ominsights-{env_name}-codeartifact-domain",
        )
        CfnOutput(
            self,
            "CodeArtifactPythonRepository",
            value=repository_name,
            export_name=f"ominsights-{env_name}-codeartifact-python-repository",
        )
        CfnOutput(
            self,
            "GitHubSharedLayerPublishRoleArn",
            value=publish_role.role_arn,
            export_name=f"ominsights-{env_name}-shared-layer-publish-role-arn",
        )
        CfnOutput(
            self,
            "GitHubCodeArtifactReadRoleArn",
            value=read_role.role_arn,
            export_name=f"ominsights-{env_name}-codeartifact-read-role-arn",
        )
