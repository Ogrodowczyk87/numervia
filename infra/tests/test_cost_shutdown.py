"""Offline tests for the emergency stop; no AWS clients are created."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

SPEC = importlib.util.spec_from_file_location(
    "cost_shutdown", Path(__file__).parents[1] / "functions/cost-shutdown/index.py"
)
shutdown = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(shutdown)


def schedule_response(state="ENABLED"):
    return {
        "Name": "news", "GroupName": "numervia", "State": state,
        "ScheduleExpression": "cron(0 0,6,12,18 * * ? *)",
        "ScheduleExpressionTimezone": "UTC",
        "FlexibleTimeWindow": {"Mode": "OFF"},
        "Target": {"Arn": "worker", "RoleArn": "role", "RetryPolicy": {
            "MaximumRetryAttempts": 0, "MaximumEventAgeInSeconds": 300}},
        "Description": "Keep this description", "ActionAfterCompletion": "NONE",
        "Arn": "read-only", "CreationDate": "read-only", "ResponseMetadata": {},
    }


def test_shutdown_disables_configured_resources_and_preserves_settings():
    functions, schedules, frontend = Mock(), Mock(), Mock()
    schedules.get_schedule.return_value = schedule_response()
    frontend.get_distribution_config.return_value = {
        "ETag": "version", "DistributionConfig": {"Enabled": True, "Comment": "keep"}}
    result = shutdown.stop_resources(
        functions, schedules, frontend, ["api", "news", "videos"],
        [{"name": "news", "groupName": "numervia"}], "frontend")
    assert result == {"status": "shutdown_requested"}
    assert functions.put_function_concurrency.call_count == 3
    for call in functions.put_function_concurrency.call_args_list:
        assert call.kwargs["ReservedConcurrentExecutions"] == 0
    update = schedules.update_schedule.call_args.kwargs
    assert update["State"] == "DISABLED"
    assert update["Target"] == schedule_response()["Target"]
    assert update["Description"] == "Keep this description"
    assert "Arn" not in update and "CreationDate" not in update
    frontend.update_distribution.assert_called_once_with(
        Id="frontend", IfMatch="version",
        DistributionConfig={"Enabled": False, "Comment": "keep"})


def test_duplicate_delivery_keeps_resources_disabled():
    functions, schedules, frontend = Mock(), Mock(), Mock()
    schedules.get_schedule.return_value = schedule_response("DISABLED")
    frontend.get_distribution_config.return_value = {
        "ETag": "version", "DistributionConfig": {"Enabled": False}}
    shutdown.stop_resources(functions, schedules, frontend, ["api"],
                            [{"name": "news", "groupName": "numervia"}], "frontend")
    schedules.update_schedule.assert_not_called()
    frontend.update_distribution.assert_not_called()
    functions.put_function_concurrency.assert_called_once_with(
        FunctionName="api", ReservedConcurrentExecutions=0)


@pytest.mark.parametrize("failure", ["lambda", "scheduler", "cloudfront"])
def test_partial_failure_attempts_other_actions_and_requests_retry(failure):
    functions, schedules, frontend = Mock(), Mock(), Mock()
    schedules.get_schedule.return_value = schedule_response()
    frontend.get_distribution_config.return_value = {
        "ETag": "version", "DistributionConfig": {"Enabled": True}}
    if failure == "lambda":
        functions.put_function_concurrency.side_effect = [
            ClientError({"Error": {"Code": "AccessDenied", "Message": "private details"}}, "PutFunctionConcurrency"), None]
    elif failure == "scheduler":
        schedules.update_schedule.side_effect = ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "private details"}}, "UpdateSchedule")
    else:
        frontend.update_distribution.side_effect = ClientError(
            {"Error": {"Code": "PreconditionFailed", "Message": "private details"}}, "UpdateDistribution")
    with pytest.raises(RuntimeError, match="Shutdown incomplete") as error:
        shutdown.stop_resources(functions, schedules, frontend, ["api", "news"],
                                [{"name": "news", "groupName": "numervia"}], "frontend")
    assert "private details" not in str(error.value)
    assert functions.put_function_concurrency.call_count == 2
    frontend.get_distribution_config.assert_called_once()


@pytest.mark.parametrize("event", [{}, {"Records": [{"EventSource": "aws:sns", "Sns": {
    "TopicArn": "wrong-topic"}}]}, {"Records": [{"EventSource": "other"}]}])
def test_untrusted_events_cannot_stop_resources(monkeypatch, event):
    monkeypatch.setenv("SHUTDOWN_TOPIC_ARN", "expected-topic")
    client = Mock(side_effect=AssertionError("AWS must not be called"))
    monkeypatch.setattr(shutdown.boto3, "client", client)
    with pytest.raises(ValueError, match="configured SNS topic"):
        shutdown.handler(event, None)
    client.assert_not_called()


def test_trusted_handler_uses_only_configured_targets(monkeypatch):
    monkeypatch.setenv("SHUTDOWN_TOPIC_ARN", "expected-topic")
    monkeypatch.setenv("TARGET_FUNCTIONS", '["api", "news", "videos"]')
    monkeypatch.setenv("TARGET_SCHEDULES", '[]')
    monkeypatch.setenv("TARGET_DISTRIBUTION", "frontend")
    clients = {name: Mock() for name in ["lambda", "scheduler", "cloudfront"]}
    clients["cloudfront"].get_distribution_config.return_value = {
        "ETag": "v1", "DistributionConfig": {"Enabled": False}}
    monkeypatch.setattr(shutdown.boto3, "client", lambda name, **kwargs: clients[name])
    event = {"Records": [{"EventSource": "aws:sns", "Sns": {
        "TopicArn": "expected-topic", "Message": "not interpreted as instructions"}}]}
    assert shutdown.handler(event, None)["status"] == "shutdown_requested"
    assert clients["lambda"].put_function_concurrency.call_count == 3
