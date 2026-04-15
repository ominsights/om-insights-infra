"""
OmInsightsQueue — Standard SQS queue with DLQ.
"""
from constructs import Construct
import aws_cdk as cdk
from aws_cdk import (
    aws_sqs as sqs,
    Duration,
)


class OmInsightsQueue(Construct):

    def __init__(
        self, scope: Construct, id: str, *,
        config: dict,
        queue_name: str,
        fifo: bool = False,
        visibility_timeout_seconds: int = 180,
        max_receive_count: int = 3,
        dlq_retention_days: int = 14,
        content_based_deduplication: bool = False,
    ):
        super().__init__(scope, id)

        env_name = config["env_name"]
        suffix = ".fifo" if fifo else ""

        self.dlq = sqs.Queue(
            self, "DLQ",
            queue_name=f"ominsights-{queue_name}-dlq-{env_name}{suffix}",
            fifo=fifo,
            retention_period=Duration.days(dlq_retention_days),
        )

        self.queue = sqs.Queue(
            self, "Queue",
            queue_name=f"ominsights-{queue_name}-{env_name}{suffix}",
            fifo=fifo,
            visibility_timeout=Duration.seconds(visibility_timeout_seconds),
            content_based_deduplication=content_based_deduplication if fifo else None,
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=max_receive_count,
                queue=self.dlq,
            ),
        )

        cdk.Tags.of(self.queue).add("service", "shared")
