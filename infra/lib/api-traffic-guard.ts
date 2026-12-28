import { ArnFormat, Duration, Stack } from "aws-cdk-lib";
import * as cloudwatch from "aws-cdk-lib/aws-cloudwatch";
import * as iam from "aws-cdk-lib/aws-iam";
import type * as lambda from "aws-cdk-lib/aws-lambda";
import type * as sns from "aws-cdk-lib/aws-sns";
import type { Construct } from "constructs";

/** Stop this project on excessive API traffic; never auto-resume it. */
export function createApiTrafficGuard(
  scope: Construct,
  api: lambda.IFunction,
  shutdownTopic: sns.ITopic
): void {
  const stack = Stack.of(scope);
  const limits = [
    { id: "Minute", period: Duration.minutes(1), requests: 120 },
    { id: "Hour", period: Duration.hours(1), requests: 1000 },
    { id: "Day", period: Duration.days(1), requests: 5000 }
  ];

  for (const limit of limits) {
    const alarmName = `${stack.stackName}-api-requests-${limit.id.toLowerCase()}`;
    const alarmArn = stack.formatArn({
      service: "cloudwatch", resource: "alarm", resourceName: alarmName,
      arnFormat: ArnFormat.COLON_RESOURCE_NAME
    });

    shutdownTopic.addToResourcePolicy(new iam.PolicyStatement({
      principals: [new iam.ServicePrincipal("cloudwatch.amazonaws.com")],
      actions: ["sns:Publish"],
      resources: [shutdownTopic.topicArn],
      conditions: {
        StringEquals: { "aws:SourceAccount": stack.account },
        ArnEquals: { "aws:SourceArn": alarmArn }
      }
    }));

    const alarm = new cloudwatch.CfnAlarm(scope, `ApiRequest${limit.id}Alarm`, {
      alarmName,
      alarmDescription: "Emergency stop for Numervia API traffic. Manual recovery required; not a billing cap.",
      namespace: "AWS/Lambda",
      metricName: "UrlRequestCount",
      dimensions: [{ name: "FunctionName", value: api.functionName }],
      statistic: "Sum",
      unit: "Count",
      period: limit.period.toSeconds(),
      evaluationPeriods: 1,
      datapointsToAlarm: 1,
      threshold: limit.requests,
      comparisonOperator: "GreaterThanOrEqualToThreshold",
      treatMissingData: "notBreaching",
      actionsEnabled: true,
      alarmActions: [shutdownTopic.topicArn]
    });
    // The service must be allowed to publish before the alarm is enabled.
    const policy = shutdownTopic.node.tryFindChild("Policy");
    if (policy) alarm.node.addDependency(policy);
  }
}
