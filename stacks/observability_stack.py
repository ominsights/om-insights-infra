"""
OmInsightsObservabilityStack — Alarm topic, Bedrock spend alarm, dashboard.

P0A scope: alarm topic + Bedrock spend alarm only.
Full dashboard and service-specific alarms come in P0B.
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    Duration,
    aws_cloudwatch as cw,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_ssm as ssm,
)
from cdk_nag import NagSuppressions
from constructs import Construct


class OmInsightsObservabilityStack(Stack):

    def __init__(self, scope: Construct, id: str, *, config: dict, **kwargs):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]

        # ── SNS alarm topic ──────────────────────────────────────────
        self.alarm_topic = sns.Topic(
            self, "AlarmTopic",
            topic_name=f"ominsights-alarms-{env_name}",
        )

        NagSuppressions.add_resource_suppressions(
            self.alarm_topic, [
                {"id": "AwsSolutions-SNS2",
                 "reason": "SNS encryption deferred to P0B"},
                {"id": "AwsSolutions-SNS3",
                 "reason": "SNS SSL enforcement deferred to P0B"},
            ],
        )

        # ── Bedrock spend alarm ──────────────────────────────────────
        bedrock_spend_metric = cw.Metric(
            namespace="AWS/Bedrock",
            metric_name="Invocations",
            statistic="Sum",
            period=Duration.hours(24),
        )

        bedrock_alarm = cw.Alarm(
            self, "BedrockSpendAlarm",
            alarm_name=f"ominsights-{env_name}-bedrock-spend",
            alarm_description="Bedrock invocations exceeding budget threshold",
            metric=bedrock_spend_metric,
            threshold=500,  # proxy: ~500 invocations/day ≈ $50/month
            evaluation_periods=1,
            comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
        )
        bedrock_alarm.add_alarm_action(
            cw_actions.SnsAction(self.alarm_topic),
        )

        # ── Placeholder dashboard ────────────────────────────────────
        cw.Dashboard(
            self, "Dashboard",
            dashboard_name=f"OmInsights-{env_name}-Overview",
            widgets=[
                [cw.TextWidget(
                    markdown="# OmInsights Production Overview\n"
                             "Service-specific panels added in P0B.",
                    width=24, height=2,
                )],
            ],
        )

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "AlarmTopicArn",
            value=self.alarm_topic.topic_arn,
            export_name=f"ominsights-{env_name}-alarm-topic-arn")
