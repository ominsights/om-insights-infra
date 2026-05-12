"""
OmInsightsObservabilityStack — Alarm topic, spend alarms, DLQ alarms, dashboard.

Lean production visibility: alert first on failure queues before building
heavier recovery automation or service-specific dashboards.
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    Duration,
    aws_cloudwatch as cw,
    aws_cloudwatch_actions as cw_actions,
    aws_sqs as sqs,
    aws_sns as sns,
    aws_sns_subscriptions as sns_subscriptions,
)
from cdk_nag import NagSuppressions
from constructs import Construct


class OmInsightsObservabilityStack(Stack):

    def __init__(self, scope: Construct, id: str, *, config: dict,
                 input_dlq: sqs.IQueue | None = None,
                 worker_dlq: sqs.IQueue | None = None,
                 **kwargs):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]

        # ── SNS alarm topic ──────────────────────────────────────────
        self.alarm_topic = sns.Topic(
            self, "AlarmTopic",
            topic_name=f"ominsights-alarms-{env_name}",
        )
        alarm_email = config.get("alarm_email") or self.node.try_get_context("alarm_email")
        allow_missing_alarm_subscriber = str(
            config.get("allow_missing_alarm_subscriber")
            or self.node.try_get_context("allow_missing_alarm_subscriber")
            or "false"
        ).lower() == "true"
        if env_name == "prod" and not alarm_email and not allow_missing_alarm_subscriber:
            raise ValueError(
                "alarm_email is required for prod observability so DLQ/spend alarms have a subscriber. "
                "Set config alarm_email or pass -c alarm_email=ops@example.com."
            )
        if alarm_email:
            self.alarm_topic.add_subscription(
                sns_subscriptions.EmailSubscription(alarm_email)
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

        dlq_widgets = []
        for label, queue in (("Input DLQ", input_dlq), ("Worker DLQ", worker_dlq)):
            if queue is None:
                continue
            metric = queue.metric_approximate_number_of_messages_visible(
                period=Duration.minutes(5),
                statistic="Maximum",
            )
            alarm = cw.Alarm(
                self, f"{label.replace(' ', '')}DepthAlarm",
                alarm_name=f"ominsights-{env_name}-{label.lower().replace(' ', '-')}-depth",
                alarm_description=f"{label} has messages. File Processing documents may need operator recovery.",
                metric=metric,
                threshold=0,
                evaluation_periods=1,
                datapoints_to_alarm=1,
                comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            )
            alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))
            dlq_widgets.append(metric)

        # ── Placeholder dashboard ────────────────────────────────────
        dashboard_widgets = [
            [cw.TextWidget(
                markdown="# OmInsights Production Overview\n"
                         "File Processing DLQ alarms are wired here; richer service panels remain P2.",
                width=24, height=2,
            )],
        ]
        if dlq_widgets:
            dashboard_widgets.append([
                cw.GraphWidget(
                    title="Document Processing DLQ Depth",
                    left=dlq_widgets,
                    width=24,
                    height=6,
                )
            ])

        cw.Dashboard(
            self, "Dashboard",
            dashboard_name=f"OmInsights-{env_name}-Overview",
            widgets=dashboard_widgets,
        )

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "AlarmTopicArn",
            value=self.alarm_topic.topic_arn,
            export_name=f"ominsights-{env_name}-alarm-topic-arn")
