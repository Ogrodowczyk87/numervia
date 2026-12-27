import * as cloudfront from "aws-cdk-lib/aws-cloudfront";
import * as route53 from "aws-cdk-lib/aws-route53";
import * as targets from "aws-cdk-lib/aws-route53-targets";
import type { Construct } from "constructs";

export function createFrontendDns(
  scope: Construct,
  zone: route53.IHostedZone,
  distribution: cloudfront.IDistribution
): void {
  const target = route53.RecordTarget.fromAlias(
    new targets.CloudFrontTarget(distribution)
  );

  new route53.ARecord(scope, "FrontendDnsA", {
    zone,
    target
  });

  new route53.AaaaRecord(scope, "FrontendDnsAAAA", {
    zone,
    target
  });
}
