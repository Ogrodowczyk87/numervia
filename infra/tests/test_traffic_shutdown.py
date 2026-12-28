"""An alarm notification uses the same scoped emergency stop as the budget."""

import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location(
    'traffic_shutdown', Path(__file__).parents[1] / 'functions/cost-shutdown/index.py',
)
shutdown = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shutdown)


def test_trusted_traffic_alarm_stops_configured_resources_without_using_message_targets(monkeypatch):
    monkeypatch.setenv('SHUTDOWN_TOPIC_ARN', 'expected-topic')
    monkeypatch.setenv('TARGET_FUNCTIONS', '["api", "news", "videos"]')
    monkeypatch.setenv('TARGET_SCHEDULES', '[]')
    monkeypatch.setenv('TARGET_DISTRIBUTION', 'frontend')
    clients = {service: Mock() for service in ('lambda', 'scheduler', 'cloudfront')}
    clients['cloudfront'].get_distribution_config.return_value = {
        'ETag': 'version', 'DistributionConfig': {'Enabled': True},
    }
    monkeypatch.setattr(shutdown.boto3, 'client', lambda service, **kwargs: clients[service])
    event = {'Records': [{'EventSource': 'aws:sns', 'Sns': {
        'TopicArn': 'expected-topic', 'Message': json.dumps({
            'AlarmName': 'NumerviaStack-api-requests-minute', 'NewStateValue': 'ALARM',
            'TARGET_FUNCTIONS': ['unrelated-project'],
        }),
    }}]}
    assert shutdown.handler(event, None) == {'status': 'shutdown_requested'}
    calls = clients['lambda'].put_function_concurrency.call_args_list
    assert [call.kwargs['FunctionName'] for call in calls] == ['api', 'news', 'videos']
    assert all(call.kwargs['ReservedConcurrentExecutions'] == 0 for call in calls)
    assert clients['cloudfront'].update_distribution.call_args.kwargs['Id'] == 'frontend'
    assert clients['cloudfront'].update_distribution.call_args.kwargs['DistributionConfig']['Enabled'] is False
