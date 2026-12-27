import { ArnFormat, Duration, RemovalPolicy, Stack } from "aws-cdk-lib";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import type * as s3 from "aws-cdk-lib/aws-s3";
import type { Construct } from "constructs";
import * as path from "node:path";
import { NEWS_STATE_KEY, VIDEOS_STATE_KEY } from "./content-state-access";
import { createRefreshSchedules, type RefreshSchedule } from "./refresh-schedules";
import { createLambdaRole } from "./lambda-role";

export function createContentRefresh(scope: Construct, bucket: s3.IBucket): {
  workers: lambda.Function[];
  schedules: RefreshSchedule[];
} {
  const workers: Record<string, lambda.Function> = {};
  const definitions: Array<{
    name: string;
    module: string;
    keyName: string;
    key: string;
    parameters: Record<string, string>;
  }> = [
    {
      name: "NewsRefresh",
      module: "news",
      keyName: "NEWS_STATE_KEY",
      key: NEWS_STATE_KEY,
      parameters: {
        MARKETAUX_PARAMETER: "/numervia/providers/marketaux",
        CURRENTS_PARAMETER: "/numervia/providers/currents"
      }
    },
    {
      name: "VideoRefresh",
      module: "videos",
      keyName: "VIDEOS_STATE_KEY",
      key: VIDEOS_STATE_KEY,
      parameters: {
        YOUTUBE_PARAMETER: "/numervia/providers/youtube"
      }
    }
  ];

  for (const definition of definitions) {
    const parameters = definition.parameters;
    const logGroup = new logs.LogGroup(scope, `${definition.name}Logs`, {
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy: RemovalPolicy.RETAIN
    });
    const role = createLambdaRole(scope, `${definition.name}Role`, logGroup);

    const worker = new lambda.Function(scope, definition.name, {
      runtime: lambda.Runtime.PYTHON_3_14,
      architecture: lambda.Architecture.X86_64,
      handler: `app.${definition.module}.refresh_handler.handler`,
      code: lambda.Code.fromAsset(
        path.join(__dirname, "../../../backend/build/lambda-next")
      ),
      memorySize: 512,
      timeout: Duration.seconds(150),
      reservedConcurrentExecutions: 1,
      logGroup,
      role,
      environment: {
        CONTENT_STATE_BACKEND: "s3",
        CONTENT_STATE_BUCKET: bucket.bucketName,
        [definition.keyName]: definition.key,
        ...parameters
      }
    });

    worker.addToRolePolicy(new iam.PolicyStatement({
      actions: ["s3:GetObject", "s3:PutObject"],
      resources: [bucket.arnForObjects(definition.key)]
    }));
    worker.addToRolePolicy(new iam.PolicyStatement({
      actions: ["ssm:GetParameter"],
      resources: Object.values(parameters).map(parameter =>
        Stack.of(scope).formatArn({
          service: "ssm",
          resource: "parameter",
          resourceName: parameter.slice(1),
          arnFormat: ArnFormat.SLASH_RESOURCE_NAME
        })
      )
    }));
    worker.configureAsyncInvoke({
      retryAttempts: 0,
      maxEventAge: Duration.minutes(5)
    });
    workers[definition.name] = worker;
  }

  const schedules = createRefreshSchedules(scope, workers);
  return { workers: Object.values(workers), schedules };
}
