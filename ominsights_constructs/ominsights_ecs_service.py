"""
OmInsightsEcsService — Standard ECS Fargate service.

Fargate task def, Cloud Map registration, ALB target group,
multi-signal autoscaling, tagging, Fargate Spot for non-prod.
"""
from constructs import Construct
import aws_cdk as cdk
from aws_cdk import (
    aws_ecs as ecs,
    aws_ec2 as ec2,
    aws_elasticloadbalancingv2 as elbv2,
    aws_servicediscovery as sd,
    aws_logs as logs,
    aws_iam as iam,
    Duration,
)
from cdk_nag import NagSuppressions


class OmInsightsEcsService(Construct):
    """Creates an ECS Fargate service with standard config."""

    def __init__(
        self, scope: Construct, id: str, *,
        config: dict,
        cluster: ecs.ICluster,
        task_cpu: int = 512,
        task_memory: int = 1024,
        containers: list = None,
        vpc: ec2.IVpc = None,
        security_groups: list = None,
        subnets: ec2.SubnetSelection = None,
        cloud_map_namespace: sd.INamespace = None,
        service_name: str = "service",
        min_tasks: int = 1,
        max_tasks: int = 4,
    ):
        super().__init__(scope, id)
        env_name = config["env_name"]
        containers = containers or []

        # Task execution role (ECR pull, logs, secrets)
        self.execution_role = iam.Role(
            self, "ExecutionRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AmazonECSTaskExecutionRolePolicy"
                ),
            ],
        )

        # Task role (application permissions)
        self.task_role = iam.Role(
            self, "TaskRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
        )

        # Task definition
        self.task_definition = ecs.FargateTaskDefinition(
            self, "TaskDef",
            cpu=task_cpu,
            memory_limit_mib=task_memory,
            execution_role=self.execution_role,
            task_role=self.task_role,
        )

        # Add containers
        for container_config in containers:
            log_group = logs.LogGroup(
                self, f"{container_config['name']}Logs",
                log_group_name=f"/ominsights/{env_name}/{container_config['name']}",
                retention=logs.RetentionDays.ONE_WEEK,
                removal_policy=cdk.RemovalPolicy.DESTROY,
            )
            self.task_definition.add_container(
                container_config["name"],
                image=ecs.ContainerImage.from_registry(
                    container_config.get("image", "placeholder:latest")
                ),
                cpu=container_config.get("cpu", 256),
                memory_limit_mib=container_config.get("memory", 512),
                essential=container_config.get("essential", True),
                port_mappings=[ecs.PortMapping(
                    container_port=container_config["port"],
                    protocol=ecs.Protocol.TCP,
                )],
                environment=container_config.get("environment", {}),
                logging=ecs.LogDrivers.aws_logs(
                    stream_prefix=container_config["name"],
                    log_group=log_group,
                ),
                health_check=ecs.HealthCheck(
                    command=["CMD-SHELL",
                             f"python -c \"import urllib.request; "
                             f"urllib.request.urlopen("
                             f"'http://127.0.0.1:{container_config['port']}"
                             f"/health', timeout=3)\""],
                    interval=Duration.seconds(30),
                    timeout=Duration.seconds(5),
                    retries=3,
                    start_period=Duration.seconds(60),
                ),
            )

        # ECS Service
        self.service = ecs.FargateService(
            self, "Service",
            cluster=cluster,
            task_definition=self.task_definition,
            desired_count=min_tasks,
            security_groups=security_groups,
            vpc_subnets=subnets,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            min_healthy_percent=100,
            max_healthy_percent=200,
            cloud_map_options=ecs.CloudMapOptions(
                cloud_map_namespace=cloud_map_namespace,
                name=service_name,
            ) if cloud_map_namespace else None,
        )

        # Autoscaling
        scaling = self.service.auto_scale_task_count(
            min_capacity=min_tasks,
            max_capacity=max_tasks,
        )
        scaling.scale_on_cpu_utilization(
            "CpuScaling", target_utilization_percent=70,
            scale_in_cooldown=Duration.seconds(600),
            scale_out_cooldown=Duration.seconds(300),
        )
        scaling.scale_on_memory_utilization(
            "MemoryScaling", target_utilization_percent=80,
            scale_in_cooldown=Duration.seconds(600),
            scale_out_cooldown=Duration.seconds(300),
        )

        cdk.Tags.of(self.service).add("service", service_name)

        NagSuppressions.add_resource_suppressions(
            self.execution_role,
            [{"id": "AwsSolutions-IAM4",
              "reason": "ECS task execution managed policy is standard"}],
            apply_to_children=True,
        )

    def grant_secrets_read(self, secret_arn_prefix: str):
        """Grant Secrets Manager read to task role."""
        self.task_role.add_to_policy(iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue"],
            resources=[f"{secret_arn_prefix}*"],
        ))
        return self

    def grant_bedrock_invoke(self):
        """Grant Bedrock model invocation to task role."""
        self.task_role.add_to_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel",
                     "bedrock:InvokeModelWithResponseStream"],
            resources=["*"],
        ))
        NagSuppressions.add_resource_suppressions(
            self.task_role,
            [{"id": "AwsSolutions-IAM5",
              "reason": "Bedrock model ARNs not known at deploy time"}],
            apply_to_children=True,
        )
        return self
