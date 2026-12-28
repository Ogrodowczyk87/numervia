const { test } = require('node:test');
const assert = require('node:assert/strict');
const { App } = require('aws-cdk-lib');
const { Template } = require('aws-cdk-lib/assertions');
const { NumerviaStack } = require('../dist/lib/numervia-stack');

test('API traffic alarms stop only this project through the existing shutdown topic', () => {
  const t = Template.fromStack(new NumerviaStack(new App(), 'TrafficGuardTest', {
    frontendDomain: {
      certificateArn: 'arn:aws:acm:us-east-1:111111111111:certificate/00000000-0000-0000-0000-000000000000',
      hostedZoneId: 'ZEXAMPLE'
    }
  })).toJSON();
  const entries = Object.entries(t.Resources);
  const [apiId] = entries.find(([, r]) => r.Type === 'AWS::Lambda::Function'
    && r.Properties.Handler === 'app.handler.handler');
  const [guardId, guard] = entries.find(([, r]) => r.Type === 'AWS::Lambda::Function'
    && r.Properties.Handler === 'index.handler');
  const topicId = guard.Properties.Environment.Variables.SHUTDOWN_TOPIC_ARN.Ref;
  const alarms = entries.filter(([, r]) => r.Type === 'AWS::CloudWatch::Alarm');
  assert.equal(alarms.length, 3);
  assert.deepEqual(alarms.map(([, r]) => [r.Properties.Period, r.Properties.Threshold]),
    [[60, 120], [3600, 1000], [86400, 5000]]);
  const topicPolicy = entries.find(([, r]) => r.Type === 'AWS::SNS::TopicPolicy'
    && r.Properties.Topics.some(topic => topic.Ref === topicId))[1];
  const publishers = topicPolicy.Properties.PolicyDocument.Statement.filter(s =>
    s.Principal?.Service === 'cloudwatch.amazonaws.com');
  assert.equal(publishers.length, 3);
  for (const [id, alarm] of alarms) {
    const p = alarm.Properties;
    assert.equal(p.Namespace, 'AWS/Lambda');
    assert.equal(p.MetricName, 'UrlRequestCount');
    assert.deepEqual(p.Dimensions, [{ Name: 'FunctionName', Value: { Ref: apiId } }]);
    assert.equal(p.Statistic, 'Sum');
    assert.equal(p.Unit, 'Count');
    assert.equal(p.ComparisonOperator, 'GreaterThanOrEqualToThreshold');
    assert.equal(p.EvaluationPeriods, 1);
    assert.equal(p.DatapointsToAlarm, 1);
    assert.equal(p.TreatMissingData, 'notBreaching');
    assert.equal(p.ActionsEnabled, true);
    assert.deepEqual(p.AlarmActions, [{ Ref: topicId }]);
    assert.equal(p.OKActions, undefined);
    assert.equal(p.InsufficientDataActions, undefined);
    assert.ok(publishers.some(s => s.Action === 'sns:Publish'
      && s.Resource.Ref === topicId
      && s.Condition.StringEquals['aws:SourceAccount']
      && JSON.stringify(s.Condition.ArnEquals['aws:SourceArn']).includes(p.AlarmName)));
    assert.ok(t.Resources[id].DependsOn?.some(name => t.Resources[name]?.Type === 'AWS::SNS::TopicPolicy'));
  }
  assert.ok(entries.some(([, r]) => r.Type === 'AWS::SNS::Subscription'
    && r.Properties.Protocol === 'lambda'
    && r.Properties.TopicArn.Ref === topicId
    && r.Properties.Endpoint['Fn::GetAtt'][0] === guardId));
  assert.equal(entries.filter(([, r]) => r.Type === 'AWS::Lambda::Function').length, 4);
  assert.equal(entries.filter(([, r]) => r.Type === 'AWS::SNS::Topic').length, 2);
  assert.equal(t.Parameters.EnableContentRefresh.Default, 'false');
});
