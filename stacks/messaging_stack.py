"""
OmInsightsMessagingStack — SQS queues, DLQs, SNS cache invalidation topic.

Uses the OmInsightsQueue construct for standard DLQ wiring.
"""
from aws_cdk import (
    Stack,
    CfnOutput,
    aws_sns as sns,
    aws_ssm as ssm,
)
from cdk_nag import NagSuppressions
from constructs import Construct

from ominsights_constructs.ominsights_queue import OmInsightsQueue


class OmInsightsMessagingStack(Stack):

    def __init__(self, scope: Construct, id: str, *, config: dict, **kwargs):
        super().__init__(scope, id, **kwargs)

        env_name = config["env_name"]

        # ── Input Queue (standard) ───────────────────────────────────
        input_q = OmInsightsQueue(
            self, "InputQueue",
            config=config,
            queue_name="document-input",
            fifo=False,
            visibility_timeout_seconds=config.get("input_queue_visibility_timeout", 180),
            max_receive_count=config.get("max_receive_count", 3),
            dlq_retention_days=config.get("dlq_retention_days", 14),
        )
        self.input_queue = input_q.queue
        self.input_dlq = input_q.dlq

        # ── Worker Queue (FIFO) ──────────────────────────────────────
        worker_q = OmInsightsQueue(
            self, "WorkerQueue",
            config=config,
            queue_name="document-worker",
            fifo=True,
            visibility_timeout_seconds=config.get("worker_queue_visibility_timeout", 1800),
            max_receive_count=config.get("max_receive_count", 3),
            dlq_retention_days=config.get("dlq_retention_days", 14),
            content_based_deduplication=True,
        )
        self.worker_queue = worker_q.queue
        self.worker_dlq = worker_q.dlq

        # ── SNS cache invalidation topic ─────────────────────────────
        self.cache_invalidation_topic = sns.Topic(
            self, "CacheInvalidationTopic",
            topic_name=f"ominsights-cache-invalidation-{env_name}",
        )

        # ── cdk-nag suppressions ─────────────────────────────────────
        for q in [self.input_queue, self.input_dlq,
                  self.worker_queue, self.worker_dlq]:
            NagSuppressions.add_resource_suppressions(q, [
                {"id": "AwsSolutions-SQS3",
                 "reason": "DLQ queues do not need their own DLQ"},
                {"id": "AwsSolutions-SQS4",
                 "reason": "SQS SSE deferred to P0B — low-sensitivity payloads"},
            ])

        NagSuppressions.add_resource_suppressions(
            self.cache_invalidation_topic, [
                {"id": "AwsSolutions-SNS2",
                 "reason": "SNS encryption deferred to P0B — cache invalidation only"},
                {"id": "AwsSolutions-SNS3",
                 "reason": "SNS SSL enforcement deferred to P0B"},
            ],
        )

        # ── SSM Parameters ───────────────────────────────────────────
        prefix = f"/ominsights/{env_name}/infra"

        ssm.StringParameter(self, "SsmInputQueueUrl",
            parameter_name=f"{prefix}/input-queue-url",
            string_value=self.input_queue.queue_url)

        ssm.StringParameter(self, "SsmInputQueueArn",
            parameter_name=f"{prefix}/input-queue-arn",
            string_value=self.input_queue.queue_arn)

        ssm.StringParameter(self, "SsmWorkerQueueUrl",
            parameter_name=f"{prefix}/worker-queue-url",
            string_value=self.worker_queue.queue_url)

        ssm.StringParameter(self, "SsmWorkerQueueArn",
            parameter_name=f"{prefix}/worker-queue-arn",
            string_value=self.worker_queue.queue_arn)

        ssm.StringParameter(self, "SsmCacheTopicArn",
            parameter_name=f"{prefix}/cache-topic-arn",
            string_value=self.cache_invalidation_topic.topic_arn)

        # ── CfnOutput exports ────────────────────────────────────────
        CfnOutput(self, "InputQueueArn",
            value=self.input_queue.queue_arn,
            export_name=f"ominsights-{env_name}-input-queue-arn")

        CfnOutput(self, "InputQueueUrl",
            value=self.input_queue.queue_url,
            export_name=f"ominsights-{env_name}-input-queue-url")

        CfnOutput(self, "WorkerQueueArn",
            value=self.worker_queue.queue_arn,
            export_name=f"ominsights-{env_name}-worker-queue-arn")

        CfnOutput(self, "WorkerQueueUrl",
            value=self.worker_queue.queue_url,
            export_name=f"ominsights-{env_name}-worker-queue-url")

        CfnOutput(self, "InputDlqArn",
            value=self.input_dlq.queue_arn,
            export_name=f"ominsights-{env_name}-input-dlq-arn")

        CfnOutput(self, "WorkerDlqArn",
            value=self.worker_dlq.queue_arn,
            export_name=f"ominsights-{env_name}-worker-dlq-arn")

        CfnOutput(self, "CacheInvalidationTopicArn",
            value=self.cache_invalidation_topic.topic_arn,
            export_name=f"ominsights-{env_name}-cache-topic-arn")
