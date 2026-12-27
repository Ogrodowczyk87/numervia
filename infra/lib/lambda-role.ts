import * as iam from "aws-cdk-lib/aws-iam";
import type * as logs from "aws-cdk-lib/aws-logs";
import type { Construct } from "constructs";

export function createLambdaRole(
  scope: Construct,
  id: string,
  logGroup: logs.ILogGroup
): iam.Role {
  const role = new iam.Role(scope, id, {
    assumedBy: new iam.ServicePrincipal("lambda.amazonaws.com")
  });

  role.addToPolicy(
    new iam.PolicyStatement({
      actions: [
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      resources: [
        `${logGroup.logGroupArn}:*`
      ]
    })
  );

  return role;
}