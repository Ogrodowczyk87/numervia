const { test } = require('node:test');
const assert = require('node:assert/strict');
const { App } = require('aws-cdk-lib');
const { Template } = require('aws-cdk-lib/assertions');
const { NumerviaStack } = require('../dist/lib/numervia-stack');

test('refresh infrastructure limits access and starts with disabled schedules', () => {
  const template = Template.fromStack(new NumerviaStack(new App(), 'TestStack', {
    frontendDomain: {
      certificateArn: 'arn:aws:acm:us-east-1:111111111111:certificate/00000000-0000-0000-0000-000000000000',
      hostedZoneId: 'ZEXAMPLE'
    }
  })).toJSON();
  const entries = Object.entries(template.Resources);
  const workers = entries.filter(([, r]) => r.Type === 'AWS::Lambda::Function' && r.Properties.Handler.includes('refresh_handler'));
  assert.equal(workers.length, 2);
  for (const [id, { Properties: p }] of workers) {
    assert.equal(p.Timeout, 150);
    assert.equal(p.ReservedConcurrentExecutions, 1);
    assert.equal(p.Environment.Variables.CONTENT_STATE_BACKEND, 's3');
    const news = p.Handler.includes('.news.');
    assert.equal(p.Environment.Variables[news ? 'NEWS_STATE_KEY' : 'VIDEOS_STATE_KEY'], news ? 'news/state.json' : 'videos/state.json');
    assert.equal(p.Environment.Variables[news ? 'VIDEOS_STATE_KEY' : 'NEWS_STATE_KEY'], undefined);
    const roleId = p.Role['Fn::GetAtt'][0];
    const policy = entries.find(([, r]) => r.Type === 'AWS::IAM::Policy' && r.Properties.Roles.some(role => role.Ref === roleId))[1];
    const statements = policy.Properties.PolicyDocument.Statement;
    const state = statements.find(s => Array.isArray(s.Action) && s.Action.includes('s3:PutObject'));
    assert.ok(state);
    const serialized = JSON.stringify(state.Resource);
    assert.ok(serialized.includes(news ? 'news/state.json' : 'videos/state.json'));
    assert.ok(!serialized.includes(news ? 'videos/state.json' : 'news/state.json'));
    const secret = statements.find(s => s.Action === 'ssm:GetParameter');
    if (news) {
      assert.equal(secret, undefined);
      assert.ok(!JSON.stringify(p.Environment).includes('_PARAMETER'));
    } else {
      assert.ok(secret);
      assert.ok(JSON.stringify(secret.Resource).includes('youtube'));
      assert.ok(!JSON.stringify(secret.Resource).includes('marketaux'));
    }
    assert.ok(!JSON.stringify(statements).includes('s3:DeleteObject'));
  }
  const schedules = entries.filter(([, r]) => r.Type === 'AWS::Scheduler::Schedule');
  assert.equal(schedules.length, 2);
  assert.equal(template.Parameters.EnableContentRefresh.Default, 'false');
  for (const [, { Properties: p }] of schedules) {
    assert.equal(p.ScheduleExpression, 'cron(0 0,6,12,18 * * ? *)');
    assert.equal(p.ScheduleExpressionTimezone, 'UTC');
    assert.deepEqual(p.Target.RetryPolicy, { MaximumEventAgeInSeconds: 300, MaximumRetryAttempts: 0 });
    assert.equal(JSON.parse(p.Target.Input).time, '<aws.scheduler.scheduled-time>');
    assert.equal(p.State['Fn::If'][2], 'DISABLED');
  }
  const configs = entries.filter(([, r]) => r.Type === 'AWS::Lambda::EventInvokeConfig'
    && workers.some(([id]) => r.Properties.FunctionName.Ref === id));
  assert.equal(configs.length, 2);
  for (const [, r] of configs) {
    assert.equal(r.Properties.MaximumRetryAttempts, 0);
    assert.equal(r.Properties.MaximumEventAgeInSeconds, 300);
  }
  const api = entries.find(([, r]) => r.Type === 'AWS::Lambda::Function' && r.Properties.Handler === 'app.handler.handler')[1];
  assert.equal(api.Properties.Environment.Variables.ALLOWED_ORIGINS, 'https://numervia.net');
  assert.equal(template.Outputs.FrontendUrl.Value, 'https://numervia.net');
  assert.ok(!JSON.stringify(api.Properties.Environment).includes('_PARAMETER'));
  const role = api.Properties.Role['Fn::GetAtt'][0];
  const apiPolicies = entries.filter(([, r]) => r.Type === 'AWS::IAM::Policy' && r.Properties.Roles.some(value => value.Ref === role));
  assert.ok(!JSON.stringify(apiPolicies).includes('ssm:'));
  assert.ok(!JSON.stringify(apiPolicies).includes('s3:PutObject'));
  assert.equal(entries.filter(([, r]) => r.Type === 'AWS::SSM::Parameter').length, 0);
});
