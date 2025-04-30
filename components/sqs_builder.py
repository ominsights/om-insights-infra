# components/sqs_builder.py

from aws_cdk import (
    aws_sqs as sqs,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
    Duration,
    RemovalPolicy,
    CfnOutput
)
from constructs import Construct

def build_region_subscription_queues(scope: Construct, file_bucket: s3.Bucket, config: dict) -> dict:
    """
    Creates region+subscription SQS queues with DLQs and attaches S3 event notifications.
    Returns: dict {queue_name: sqs.Queue}
    """
    queue_dict = {}
    regions = config["regions"]
    tiers = config["subscription_tiers"]

    for region in regions:
        for tier in tiers:
            queue_name = f"{region}-{tier}-file-processing-queue"
            dlq_name = f"{queue_name}-DLQ"

            dlq = sqs.Queue(
                scope,
                dlq_name,
                queue_name=dlq_name,
                retention_period=Duration.days(7),
                removal_policy=RemovalPolicy.RETAIN
            )

            main_queue = sqs.Queue(
                scope,
                queue_name,
                queue_name=queue_name,
                retention_period=Duration.days(4),
                visibility_timeout=Duration.seconds(30),
                dead_letter_queue=sqs.DeadLetterQueue(
                    max_receive_count=2,
                    queue=dlq
                )
            )

            # S3 notification by prefix
            file_bucket.add_event_notification(
                s3.EventType.OBJECT_CREATED,
                s3n.SqsDestination(main_queue),
                s3.NotificationKeyFilter(prefix=f"{region}/{tier}/")
            )

            queue_dict[queue_name] = main_queue

    return queue_dict


def build_worker_queues(scope: Construct, config: dict, project_name: str, env_name: str) -> dict:
    """
    Creates worker SQS queues from config['queues'] with DLQs.
    Returns: dict {normalized_name: sqs.Queue}
    """
    worker_queues = {}

    for queue_name, queue_id in config["queues"].items():
        normalized = queue_name.lower()
        final_name = f"{project_name}-{queue_id.lower()}-{env_name}"
        dlq_name = f"{final_name}-dlq"

        dlq = sqs.Queue(
            scope,
            f"{queue_id}DLQ",
            queue_name=dlq_name,
            retention_period=Duration.days(14),
            removal_policy=RemovalPolicy.RETAIN
        )

        queue = sqs.Queue(
            scope,
            f"{queue_id}Queue",
            queue_name=final_name,
            visibility_timeout=Duration.seconds(300),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=2,
                queue=dlq
            )
        )

        worker_queues[normalized] = queue

        # Outputs
        CfnOutput(scope, f"{queue_id}QueueName", value=queue.queue_name)
        CfnOutput(scope, f"{queue_id}DLQName", value=dlq.queue_name)

    return worker_queues
