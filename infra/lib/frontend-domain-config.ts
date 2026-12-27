export function getFrontendDomainConfig() {
  const certificateArn =
    process.env.FRONTEND_CERTIFICATE_ARN?.trim();

  const hostedZoneId =
    process.env.FRONTEND_HOSTED_ZONE_ID?.trim();

  if (!certificateArn) {
    throw new Error("FRONTEND_CERTIFICATE_ARN is required");
  }

  if (!hostedZoneId) {
    throw new Error("FRONTEND_HOSTED_ZONE_ID is required");
  }

  return {
    certificateArn,
    hostedZoneId
  };
}