from aws_cdk import (
    aws_ecs as ecs,
    aws_ec2 as ec2,
    aws_servicediscovery as sd,
    aws_elasticloadbalancingv2 as elbv2,
    aws_applicationautoscaling as appscaling,
    Tags,
    Duration
)
from constructs import Construct

class OmInsightsEcsService(Construct):
    """
    Standard OmInsights ECS Fargate Service.
    Configures Fargate with Cloud Map, ALB attachment, and Auto Scaling signals.
    """

    def __init__(self, scope: Construct, id: str, *,
                 cluster: ecs.ICluster,
                 task_definition: ecs.FargateTaskDefinition,
                 vpc: ec2.IVpc,
                 security_group: ec2.ISecurityGroup = None,
                 cloudmap_namespace: sd.IPrivateDnsNamespace = None,
                 service_name: str = None,
                 desired_count: int = 1,
                 target_group: elbv2.ApplicationTargetGroup = None,
                 container_name: str = None,
                 container_port: int = None,
                 **kwargs):
        super().__init__(scope, id)

        # Basic Fargate Service Setup
        service_kwargs = {
            "cluster": cluster,
            "task_definition": task_definition,
            "desired_count": desired_count,
            "capacity_provider_strategies": [
                ecs.CapacityProviderStrategy(
                    capacity_provider="FARGATE",
                    weight=1
                )
            ],
            "vpc_subnets": ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            "circuit_breaker": ecs.DeploymentCircuitBreaker(rollback=True),
        }

        if service_name:
            service_kwargs["service_name"] = service_name

        if security_group:
            service_kwargs["security_groups"] = [security_group]

        # Cloud Map Service Discovery
        if cloudmap_namespace and service_name:
            service_kwargs["cloud_map_options"] = ecs.CloudMapOptions(
                name=service_name,
                cloud_map_namespace=cloudmap_namespace,
                dns_ttl=Duration.seconds(60),
                dns_record_type=sd.DnsRecordType.A
            )

        self.service = ecs.FargateService(
            self, "Service",
            **service_kwargs,
            **kwargs
        )

        # Attach to ALB
        if target_group and container_name and container_port:
            target_group.add_target(
                self.service.load_balancer_target(
                    container_name=container_name,
                    container_port=container_port
                )
            )

        Tags.of(self).add("component", "ecs-service")

    def enable_autoscaling(self, *, min_capacity: int = 1, max_capacity: int = 4,
                           target_cpu_utilization: int = 70, target_memory_utilization: int = 80,
                           scale_in_cooldown: Duration = Duration.seconds(600),
                           scale_out_cooldown: Duration = Duration.seconds(300)):
        """Configure standard target tracking scaling."""
        scaling = self.service.auto_scale_task_count(
            min_capacity=min_capacity,
            max_capacity=max_capacity
        )

        scaling.scale_on_cpu_utilization(
            "CpuScaling",
            target_utilization_percent=target_cpu_utilization,
            scale_in_cooldown=scale_in_cooldown,
            scale_out_cooldown=scale_out_cooldown
        )

        scaling.scale_on_memory_utilization(
            "MemoryScaling",
            target_utilization_percent=target_memory_utilization,
            scale_in_cooldown=scale_in_cooldown,
            scale_out_cooldown=scale_out_cooldown
        )
        
        return scaling
