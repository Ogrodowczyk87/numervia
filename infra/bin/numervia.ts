import { App } from "aws-cdk-lib";

import { getFrontendDomainConfig } from "../lib/frontend-domain-config";
import { NumerviaStack } from "../lib/numervia-stack";

const app = new App();

new NumerviaStack(app, "NumerviaStack", {
  env: {
    region: "eu-west-1"
  },
  frontendDomain: getFrontendDomainConfig()
});