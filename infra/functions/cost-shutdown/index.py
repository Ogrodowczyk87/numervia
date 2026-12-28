"""Stop configured Numervia resources after a trusted cost/traffic SNS event."""

import json
import os

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

CLIENT_CONFIG = Config(
    connect_timeout=2,
    read_timeout=5,
    retries={"mode": "standard", "total_max_attempts": 2},
)


def disable_schedule(client, schedule):
    current = client.get_schedule(
        Name=schedule["name"], GroupName=schedule["groupName"]
    )
    if current["State"] == "DISABLED":
        return
    # UpdateSchedule replaces the configuration; preserve optional settings too.
    fields = (
        "Name", "GroupName", "Description", "StartDate", "EndDate",
        "ScheduleExpression", "ScheduleExpressionTimezone", "FlexibleTimeWindow",
        "Target", "KmsKeyArn", "ActionAfterCompletion",
    )
    update = {key: current[key] for key in fields if key in current}
    update["State"] = "DISABLED"
    client.update_schedule(**update)


def stop_resources(lambda_client, scheduler_client, cloudfront_client,
                   functions, schedules, distribution_id):
    failures = []
    for name in functions:
        try:
            lambda_client.put_function_concurrency(
                FunctionName=name, ReservedConcurrentExecutions=0
            )
        except (BotoCoreError, ClientError, OSError, KeyError, ValueError, TypeError):
            failures.append("lambda")
    for schedule in schedules:
        try:
            disable_schedule(scheduler_client, schedule)
        except (BotoCoreError, ClientError, OSError, KeyError, ValueError, TypeError):
            failures.append("scheduler")
    try:
        response = cloudfront_client.get_distribution_config(Id=distribution_id)
        config = response["DistributionConfig"]
        if config["Enabled"]:
            config["Enabled"] = False
            cloudfront_client.update_distribution(
                Id=distribution_id,
                IfMatch=response["ETag"],
                DistributionConfig=config,
            )
    except (BotoCoreError, ClientError, OSError, KeyError, ValueError, TypeError):
        failures.append("cloudfront")
    if failures:
        # Do not log SDK responses, account identifiers or full SNS messages.
        raise RuntimeError("Shutdown incomplete: " + ", ".join(failures)) from None
    return {"status": "shutdown_requested"}


def handler(event, context):
    topic = os.environ["SHUTDOWN_TOPIC_ARN"]
    records = event.get("Records", [])
    if not records or any(
        record.get("EventSource") != "aws:sns"
        or record.get("Sns", {}).get("TopicArn") != topic
        for record in records
    ):
        raise ValueError("Expected a notification from the configured SNS topic")
    return stop_resources(
        boto3.client("lambda", config=CLIENT_CONFIG),
        boto3.client("scheduler", config=CLIENT_CONFIG),
        boto3.client("cloudfront", config=CLIENT_CONFIG),
        json.loads(os.environ["TARGET_FUNCTIONS"]),
        json.loads(os.environ["TARGET_SCHEDULES"]),
        os.environ["TARGET_DISTRIBUTION"],
    )
