import { ArnFormat, CfnOutput, CfnParameter, Duration, RemovalPolicy, Stack } from "aws-cdk-lib";
import * as budgets from "aws-cdk-lib/aws-budgets";
import type * as cloudfront from "aws-cdk-lib/aws-cloudfront";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import * as sns from "aws-cdk-lib/aws-sns";
import * as subscriptions from "aws-cdk-lib/aws-sns-subscriptions";
import * as sqs from "aws-cdk-lib/aws-sqs";
import * as destinations from "aws-cdk-lib/aws-lambda-destinations";
import type { Construct } from "constructs";
import * as path from "node:path";
import { createLambdaRole } from "./lambda-role";
import type { RefreshSchedule } from "./refresh-schedules";

export function createCostGuard(
  scope: Construct,
  functions: lambda.IFunction[],
  schedules: RefreshSchedule[],
  distribution: cloudfront.IDistribution
): sns.ITopic {
  const stack = Stack.of(scope);
  const email = new CfnParameter(scope, "BudgetAlertEmail", {
    type: "String",
    noEcho: true,
    allowedPattern: "[^\\s@]+@[^\\s@]+\\.[^\\s@]+",
    description: "Private email for budget alerts. Confirm both SNS subscriptions."
  });
  const budgetName = `${stack.stackName}-operating-cost`;
  const budgetArn = stack.formatArn({
    service: "budgets", region: "", resource: "budget",
    resourceName: budgetName, arnFormat: ArnFormat.SLASH_RESOURCE_NAME
  });
  const warning = new sns.Topic(scope, "CostWarningTopic");
  const shutdown = new sns.Topic(scope, "CostShutdownTopic");
  for (const topic of [warning, shutdown]) {
    topic.addToResourcePolicy(new iam.PolicyStatement({
      principals: [new iam.ServicePrincipal("budgets.amazonaws.com")],
      actions: ["sns:Publish"],
      resources: [topic.topicArn],
      conditions: {
        StringEquals: { "aws:SourceAccount": stack.account },
        ArnEquals: { "aws:SourceArn": budgetArn }
      }
    }));
    topic.addSubscription(new subscriptions.EmailSubscription(email.valueAsString));
  }
  const logGroup = new logs.LogGroup(scope, "CostShutdownLogs", {
    retention: logs.RetentionDays.ONE_WEEK,
    removalPolicy: RemovalPolicy.RETAIN
  });
  const role = createLambdaRole(scope, "CostShutdownRole", logGroup);
  role.addToPolicy(new iam.PolicyStatement({
    actions: ["lambda:PutFunctionConcurrency"],
    resources: functions.map(fn => fn.functionArn)
  }));
  role.addToPolicy(new iam.PolicyStatement({
    actions: ["scheduler:GetSchedule", "scheduler:UpdateSchedule"],
    resources: schedules.map(schedule => schedule.arn)
  }));
  role.addToPolicy(new iam.PolicyStatement({
    actions: ["iam:PassRole"], resources: schedules.map(schedule => schedule.roleArn),
    conditions: { StringEquals: { "iam:PassedToService": "scheduler.amazonaws.com" } }
  }));
  role.addToPolicy(new iam.PolicyStatement({
    actions: ["cloudfront:GetDistributionConfig", "cloudfront:UpdateDistribution"],
    resources: [stack.formatArn({
      service: "cloudfront", region: "", resource: "distribution",
      resourceName: distribution.distributionId, arnFormat: ArnFormat.SLASH_RESOURCE_NAME
    })]
  }));
  const failures = new sqs.Queue(scope, "CostShutdownFailures", {
    retentionPeriod: Duration.days(14),
    enforceSSL: true
  });
  const handler = new lambda.Function(scope, "CostShutdown", {
    runtime: lambda.Runtime.PYTHON_3_14,
    architecture: lambda.Architecture.X86_64,
    handler: "index.handler",
    code: lambda.Code.fromAsset(path.join(__dirname, "../../functions/cost-shutdown"), {
      exclude: ["__pycache__", "*.pyc"]
    }),
    memorySize: 128,
    timeout: Duration.seconds(120),
    reservedConcurrentExecutions: 1,
    logGroup, role,
    environment: {
      SHUTDOWN_TOPIC_ARN: shutdown.topicArn,
      TARGET_FUNCTIONS: JSON.stringify(functions.map(fn => fn.functionName)),
      TARGET_SCHEDULES: JSON.stringify(schedules.map(({ name, groupName }) => ({ name, groupName }))),
      TARGET_DISTRIBUTION: distribution.distributionId
    },
    retryAttempts: 2,
    maxEventAge: Duration.hours(1),
    onFailure: new destinations.SqsDestination(failures)
  });
  shutdown.addSubscription(new subscriptions.LambdaSubscription(handler));

  const budget = new budgets.CfnBudget(scope, "OperatingCostBudget", {
    budget: {
      budgetName, budgetType: "COST", timeUnit: "MONTHLY",
      budgetLimit: { amount: 10, unit: "USD" },
      costFilters: { TagKeyValue: ["user:Project$Numervia"] },
      costTypes: { includeCredit: false, includeRefund: false, includeTax: false }
    },
    notificationsWithSubscribers: [
      { notification: { notificationType: "ACTUAL", comparisonOperator: "GREATER_THAN",
        threshold: 5, thresholdType: "ABSOLUTE_VALUE" },
        subscribers: [{ subscriptionType: "SNS", address: warning.topicArn }] },
      { notification: { notificationType: "ACTUAL", comparisonOperator: "GREATER_THAN",
        threshold: 10, thresholdType: "ABSOLUTE_VALUE" },
        subscribers: [{ subscriptionType: "SNS", address: shutdown.topicArn }] }
    ]
  });
  for (const topic of [warning, shutdown]) {
    budget.node.addDependency(topic);
    const policy = topic.node.tryFindChild("Policy");
    if (policy) budget.node.addDependency(policy);
  }
  new CfnOutput(scope, "CostShutdownFailureQueueUrl", { value: failures.queueUrl });
  return shutdown;
}
