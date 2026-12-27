import * as acm from "aws-cdk-lib/aws-certificatemanager";
import * as route53 from "aws-cdk-lib/aws-route53";
import type { Construct } from "constructs";

export const FRONTEND_DOMAIN_NAME = "numervia.net";

export function importFrontendDomain(
  scope: Construct,
  certificateArn: string,
  hostedZoneId: string
) {
  const arn = certificateArn.trim();
  const zoneId = hostedZoneId.trim();

  if (!arn.startsWith("arn:aws:acm:us-east-1:")) {
    throw new Error(
      "CloudFront requires a certificate ARN from us-east-1"
    );
  }

  if (!zoneId) {
    throw new Error("The existing hosted zone ID is required");
  }

  const certificate = acm.Certificate.fromCertificateArn(
    scope,
    "FrontendCertificate",
    arn
  );

  const zone = route53.HostedZone.fromHostedZoneAttributes(
    scope,
    "FrontendHostedZone",
    {
      hostedZoneId: zoneId,
      zoneName: FRONTEND_DOMAIN_NAME
    }
  );

  return {
    domainName: FRONTEND_DOMAIN_NAME,
    certificate,
    zone
  };
}