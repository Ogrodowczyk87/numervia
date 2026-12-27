import { CfnCondition, CfnParameter, Fn, Stack } from "aws-cdk-lib";
import * as iam from "aws-cdk-lib/aws-iam";
import type * as lambda from "aws-cdk-lib/aws-lambda";
import * as scheduler from "aws-cdk-lib/aws-scheduler";
import type { Construct } from "constructs";

export interface RefreshSchedule {
  name: string;
  groupName: string;
  arn: string;
  roleArn: string;
}

export function createRefreshSchedules(
  scope: Construct,
  workers: Record<string, lambda.Function>
): RefreshSchedule[] {
  const schedules: RefreshSchedule[] = [];
  const enabled = new CfnParameter(scope, "EnableContentRefresh", {
    type: "String",
    default: "false",
    allowedValues: ["true", "false"],
    description: "Enable only after live state, quotas and provider permissions are verified."
  });
  const condition = new CfnCondition(scope, "ContentRefreshEnabled", {
    expression: Fn.conditionEquals(enabled.valueAsString, "true")
  });
  const group = new scheduler.CfnScheduleGroup(scope, "ContentRefreshSchedules");

  for (const [name, worker] of Object.entries(workers)) {
    const role = new iam.Role(scope, `${name}ScheduleRole`, {
      assumedBy: new iam.ServicePrincipal("scheduler.amazonaws.com", {
        conditions: {
          StringEquals: { "aws:SourceAccount": Stack.of(scope).account },
          ArnEquals: { "aws:SourceArn": group.attrArn }
        }
      }),
      inlinePolicies: {
        InvokeWorker: new iam.PolicyDocument({
          statements: [new iam.PolicyStatement({
            actions: ["lambda:InvokeFunction"],
            resources: [worker.functionArn]
          })]
        })
      }
    });

    const schedule = new scheduler.CfnSchedule(scope, `${name}Schedule`, {
      groupName: group.ref,
      flexibleTimeWindow: { mode: "OFF" },
      scheduleExpression: "cron(0 0,6,12,18 * * ? *)",
      scheduleExpressionTimezone: "UTC",
      state: Fn.conditionIf(condition.logicalId, "ENABLED", "DISABLED").toString(),
      target: {
        arn: worker.functionArn,
        roleArn: role.roleArn,
        input: JSON.stringify({ time: "<aws.scheduler.scheduled-time>" }),
        retryPolicy: {
          maximumEventAgeInSeconds: 300,
          maximumRetryAttempts: 0
        }
      }
    });
    schedules.push({
      name: schedule.ref,
      groupName: group.ref,
      arn: schedule.attrArn,
      roleArn: role.roleArn
    });
  }
  return schedules;
}
