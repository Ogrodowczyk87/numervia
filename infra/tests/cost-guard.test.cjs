const { test } = require('node:test');
const assert = require('node:assert/strict');
const { App } = require('aws-cdk-lib');
const { Template } = require('aws-cdk-lib/assertions');
const { NumerviaStack } = require('../dist/lib/numervia-stack');

test('cost guard targets only this stack and never shuts itself down', () => {
  const template = Template.fromStack(new NumerviaStack(new App(), 'CostGuardTest', {
    frontendDomain: {
      certificateArn: 'arn:aws:acm:us-east-1:111111111111:certificate/00000000-0000-0000-0000-000000000000',
      hostedZoneId: 'ZEXAMPLE'
    }
  })).toJSON();
  const entries = Object.entries(template.Resources);
  const [guardId, guard] = entries.find(([, r]) => r.Type === 'AWS::Lambda::Function'
    && r.Properties.Handler === 'index.handler');
  const env = guard.Properties.Environment.Variables;
  const targets = entries.filter(([id, r]) => r.Type === 'AWS::Lambda::Function' && id !== guardId);
  assert.equal(targets.length, 3);
  assert.ok(!JSON.stringify(env.TARGET_FUNCTIONS).includes(guardId));
  const policies = entries.filter(([, r]) => r.Type === 'AWS::IAM::Policy'
    && r.Properties.Roles.some(role => role.Ref === guard.Properties.Role['Fn::GetAtt'][0]));
  const statements = policies.flatMap(([, r]) => r.Properties.PolicyDocument.Statement);
  const find = action => statements.find(s => [].concat(s.Action).includes(action));
  assert.deepEqual(find('lambda:PutFunctionConcurrency').Resource,
    targets.map(([id]) => ({ 'Fn::GetAtt': [id, 'Arn'] })));
  const schedules = entries.filter(([, r]) => r.Type === 'AWS::Scheduler::Schedule');
  assert.deepEqual(find('scheduler:UpdateSchedule').Resource,
    schedules.map(([id]) => ({ 'Fn::GetAtt': [id, 'Arn'] })));
  assert.equal(find('iam:PassRole').Condition.StringEquals['iam:PassedToService'], 'scheduler.amazonaws.com');
  assert.equal(find('iam:PassRole').Resource.length, 2);
  assert.ok(JSON.stringify(find('cloudfront:UpdateDistribution').Resource).includes('FrontendDistribution'));
  assert.ok(statements.every(s => s.Resource !== '*'));
  assert.ok(!JSON.stringify(statements).includes('rds:'));
  assert.ok(!JSON.stringify(statements).includes('s3:Delete'));
  assert.equal(template.Parameters.BudgetAlertEmail.NoEcho, true);

  const budget = entries.find(([, r]) => r.Type === 'AWS::Budgets::Budget')[1].Properties;
  assert.deepEqual(budget.Budget.CostFilters, { TagKeyValue: ['user:Project$Numervia'] });
  assert.deepEqual(budget.Budget.BudgetLimit, { Amount: 10, Unit: 'USD' });
  assert.equal(budget.Budget.TimeUnit, 'MONTHLY');
  assert.equal(budget.Budget.CostTypes.IncludeCredit, false);
  assert.deepEqual(budget.NotificationsWithSubscribers.map(n => n.Notification.Threshold), [5, 10]);
  for (const n of budget.NotificationsWithSubscribers) {
    assert.equal(n.Notification.ThresholdType, 'ABSOLUTE_VALUE');
    assert.equal(n.Notification.NotificationType, 'ACTUAL');
  }
  for (const [, r] of targets) {
    assert.ok(r.Properties.Tags.some(t => t.Key === 'Project' && t.Value === 'Numervia'));
    const role = template.Resources[r.Properties.Role['Fn::GetAtt'][0]];
    assert.equal(role.Properties.ManagedPolicyArns, undefined);
  }
  const permission = entries.find(([, r]) => r.Type === 'AWS::Lambda::Permission'
    && r.Properties.Principal === 'sns.amazonaws.com')[1].Properties;
  assert.equal(permission.FunctionName['Fn::GetAtt'][0], guardId);
  assert.ok(permission.SourceArn);
  const snsPolicies = entries.filter(([, r]) => r.Type === 'AWS::SNS::TopicPolicy');
  assert.equal(snsPolicies.length, 2);
  for (const [, policy] of snsPolicies) {
    const publish = policy.Properties.PolicyDocument.Statement.find(s => s.Principal.Service === 'budgets.amazonaws.com');
    assert.ok(publish.Condition.StringEquals['aws:SourceAccount']);
    assert.ok(publish.Condition.ArnEquals['aws:SourceArn']);
  }
  const config = entries.find(([, r]) => r.Type === 'AWS::Lambda::EventInvokeConfig'
    && r.Properties.FunctionName.Ref === guardId)[1].Properties;
  assert.equal(config.MaximumRetryAttempts, 2);
  assert.ok(config.DestinationConfig.OnFailure.Destination);
});
