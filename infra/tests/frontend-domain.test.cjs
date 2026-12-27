const { test } = require('node:test');
const assert = require('node:assert/strict');
const { App, Stack } = require('aws-cdk-lib');
const { Template } = require('aws-cdk-lib/assertions');
const { getFrontendDomainConfig } = require('../dist/lib/frontend-domain-config');
const { importFrontendDomain } = require('../dist/lib/frontend-domain');
const { NumerviaStack } = require('../dist/lib/numervia-stack');

// Fictional identifiers; these tests never load .env.local or contact AWS.
const certificateArn = 'arn:aws:acm:us-east-1:111111111111:certificate/00000000-0000-0000-0000-000000000000';
const hostedZoneId = 'ZEXAMPLE';

function setEnvironment(t, name, value) {
  const previous = process.env[name];
  t.after(() => {
    if (previous === undefined) delete process.env[name];
    else process.env[name] = previous;
  });
  if (value === undefined) delete process.env[name];
  else process.env[name] = value;
}

for (const name of ['FRONTEND_CERTIFICATE_ARN', 'FRONTEND_HOSTED_ZONE_ID']) {
  for (const value of [undefined, '   ']) {
    test(`configuration rejects ${name} when ${value === undefined ? 'missing' : 'blank'}`, (t) => {
      setEnvironment(t, 'FRONTEND_CERTIFICATE_ARN', certificateArn);
      setEnvironment(t, 'FRONTEND_HOSTED_ZONE_ID', hostedZoneId);
      setEnvironment(t, name, value);

      assert.throws(getFrontendDomainConfig, {
        message: `${name} is required`
      });
    });
  }
}

test('configuration trims surrounding whitespace', (t) => {
  setEnvironment(t, 'FRONTEND_CERTIFICATE_ARN', `  ${certificateArn}\n`);
  setEnvironment(t, 'FRONTEND_HOSTED_ZONE_ID', `\t${hostedZoneId}  `);

  assert.deepEqual(getFrontendDomainConfig(), { certificateArn, hostedZoneId });
});

test('domain import rejects a certificate outside us-east-1', () => {
  const scope = new Stack(new App(), 'WrongRegion');

  assert.throws(
    () => importFrontendDomain(scope, certificateArn.replace('us-east-1', 'eu-west-1'), hostedZoneId),
    { message: 'CloudFront requires a certificate ARN from us-east-1' }
  );
});

test('domain import rejects an empty hosted zone ID', () => {
  const scope = new Stack(new App(), 'MissingZone');

  assert.throws(
    () => importFrontendDomain(scope, certificateArn, '  '),
    { message: 'The existing hosted zone ID is required' }
  );
});

test('stack connects the domain, certificate and DNS aliases without recreating existing resources', () => {
  const stack = new NumerviaStack(new App(), 'DomainStack', {
    frontendDomain: { certificateArn, hostedZoneId }
  });
  const template = Template.fromStack(stack);
  const json = template.toJSON();
  const distributions = Object.entries(json.Resources)
    .filter(([, resource]) => resource.Type === 'AWS::CloudFront::Distribution');
  assert.equal(distributions.length, 1);
  const [distributionId, distribution] = distributions[0];
  const config = distribution.Properties.DistributionConfig;

  assert.deepEqual(config.Aliases, ['numervia.net']);
  assert.equal(config.ViewerCertificate.AcmCertificateArn, certificateArn);
  assert.equal(config.DefaultCacheBehavior.ViewerProtocolPolicy, 'redirect-to-https');
  assert.equal(config.IPV6Enabled, true);

  assert.equal(json.Mappings.AWSCloudFrontPartitionHostedZoneIdMap.aws.zoneId, 'Z2FDTNDATAQYW2');
  template.resourceCountIs('AWS::CertificateManager::Certificate', 0);
  template.resourceCountIs('AWS::Route53::HostedZone', 0);
  template.resourceCountIs('AWS::Route53::RecordSet', 2);
  for (const type of ['A', 'AAAA']) {
    template.hasResourceProperties('AWS::Route53::RecordSet', {
      Name: 'numervia.net.',
      Type: type,
      HostedZoneId: hostedZoneId,
      AliasTarget: {
        DNSName: { 'Fn::GetAtt': [distributionId, 'DomainName'] },
        HostedZoneId: {
          'Fn::FindInMap': [
            'AWSCloudFrontPartitionHostedZoneIdMap',
            { Ref: 'AWS::Partition' },
            'zoneId'
          ]
        }
      }
    });
  }

  template.hasResourceProperties('AWS::Lambda::Function', {
    Handler: 'app.handler.handler',
    Environment: {
      Variables: { ALLOWED_ORIGINS: 'https://numervia.net' }
    }
  });
  assert.equal(json.Outputs.FrontendUrl.Value, 'https://numervia.net');
});
