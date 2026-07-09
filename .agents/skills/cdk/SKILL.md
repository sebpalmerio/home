---
name: cdk
description: TypeScript AWS CDK hardening pass. Use after implementation and before review/finish when TypeScript CDK apps, stacks, constructs, IAM policies, AWS resources, cdk.json, package.json CDK dependencies, cdk-nag, or synthesized infrastructure behavior changed.
---

# CDK

Run this after a TypeScript AWS CDK change. Make the CDK code deterministic,
least-privilege, testable, and aligned with AWS best practices without turning
the task into a broad infrastructure redesign.

Do not deploy. Do not bootstrap. Do not mutate AWS accounts. Do not add new
security tools unless the repo already uses them or the user asks.

## Reference Baseline

Use local repo standards first. When local guidance is silent, apply these AWS
sources:

- AWS CDK best practices:
  https://docs.aws.amazon.com/cdk/v2/guide/best-practices.html
- AWS CDK security best practices:
  https://docs.aws.amazon.com/cdk/v2/guide/best-practices-security.html
- AWS Prescriptive Guidance for CDK TypeScript projects:
  https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-cdk-typescript-iac/
- CDK L2 permissions and grant methods:
  https://docs.aws.amazon.com/cdk/v2/guide/define-iam-l2.html
- CDK policy validation at synthesis:
  https://docs.aws.amazon.com/cdk/v2/guide/policy-validation-synthesis.html
- CDK testing:
  https://docs.aws.amazon.com/cdk/v2/guide/testing.html
- CDK permissions boundaries:
  https://docs.aws.amazon.com/cdk/v2/guide/customize-permissions-boundaries.html
- CDK bootstrapping:
  https://docs.aws.amazon.com/cdk/v2/guide/bootstrapping.html
- Practical CDK pattern examples:
  https://github.com/zxkane/aws-skills/blob/main/plugins/aws-iac/skills/aws-cdk-development/references/cdk-patterns.md

## Workflow

1. Scope the change.
   - Find touched `*.ts`, `cdk.json`, `cdk.context.json`, `package.json`,
     lockfiles, tests, and generated templates if present.
   - Stop if no TypeScript CDK code or CDK configuration changed.
   - Skip generated `cdk.out` unless the task explicitly concerns synthesized
     output.
2. Read the app shape.
   - Identify apps, stages, stacks, constructs, shared config, environment
     selection, IAM surfaces, and stateful resources.
   - Prefer L2/L3 constructs and repo-owned constructs over raw L1 resources
     unless the service feature requires an escape hatch.
3. Fix scoped issues in the changed CDK code.
4. Validate with repo commands when present. Otherwise prefer:
   - `npm test` or `npm run test`
   - `npm run build` or `npx tsc --noEmit`
   - `npm run lint` when configured
   - `npx cdk synth`
   - `npx cdk diff` only when credentials, context, and repo policy make it
     safe; otherwise explain why it was skipped.

## AWS CDK Best-Practice Passes

### Deterministic Synthesis

- Make decisions in TypeScript at synthesis time; avoid CloudFormation
  `Parameters`, `Conditions`, and `Fn::If` unless interoperability requires
  them.
- Synthesis must not modify AWS accounts or resources. Network and SDK lookups
  during synthesis need explicit justification.
- Commit `cdk.context.json` when context lookups are used. Refresh context
  deliberately, not as a hidden build side effect.
- Keep environment-specific values in code/config that synthesizes
  deterministically. Store sensitive values in Secrets Manager or SSM Parameter
  Store and reference names or ARNs, not secret material.

### Names, Stacks, And State

- Prefer generated physical names. Hardcode names only for external contracts,
  imports, or documented operational needs.
- Use stable construct IDs for stateful resources. Treat renames and moves as
  potential replacements.
- Split stacks by deployment lifecycle, not arbitrary code organization. Put
  stateful resources in stacks that can be protected independently when useful.
- Set explicit `removalPolicy`, log retention, backup, encryption, public access,
  and deletion-protection choices for production stateful resources.
- Use tags and naming conventions required by the repo or organization, but do
  not force predictable physical names just to make IAM easier.

### IAM And Security

- Prefer L2 grant methods such as `grantRead`, `grantWrite`, and
  service-specific grants over hand-written policies.
- Use the narrowest grant that satisfies the behavior; avoid broad
  `grantReadWrite` when read-only access is enough.
- Treat `Action: "*"`, `Resource: "*"`, wildcard `iam:PassRole`,
  `AdministratorAccess`, public or cross-account trust, and open security groups
  as findings unless tightly justified.
- Let CDK manage roles and security groups by default. Use permission
  boundaries, SCPs, or policy validation for guardrails instead of forcing every
  app to use precreated roles.
- For bootstrap or pipeline changes, inspect trusted accounts,
  `--cloudformation-execution-policies`, permissions boundaries, and asset
  bucket public-access settings. Do not normalize `AdministratorAccess` as the
  default for production.
- Do not commit AWS credentials, SSO cache, access keys, secrets, private keys,
  or generated files containing secret values.
- Public access, unencrypted storage, missing access logs, and over-permissive
  IAM are required findings.

### Constructs And TypeScript

- Organize by domain and reusable capability. Shared constructs should encode a
  real policy or repeated pattern, not wrap one L2 construct without adding
  value.
- Prefer composition for L3 patterns. Extend L2 constructs only when the
  relationship is truly "is a" and the props preserve the base construct's
  contract.
- Use escape hatches only for service features not exposed by higher-level
  constructs. Keep them small and documented.
- Custom resources must be idempotent across create, update, and delete; handle
  retries and failures without leaking resources.
- Avoid `any`, empty interfaces, and untyped config. Use props interfaces,
  `readonly` fields, union/enum-like types, and explicit environment config.
- Use `const`/`let`, never `var`. Match existing lint/format tooling.

### Validation And Tests

- Prefer fine-grained assertions on synthesized templates for important
  properties: IAM scope, encryption, logging, retention, public access, VPC
  exposure, alarms, and resource counts.
- Use snapshot tests mainly for refactor safety; do not rely on snapshots alone
  for correctness.
- If the repo uses `cdk-nag`, CloudFormation Guard, Checkov, or CDK policy
  validation plugins, run them and treat suppressions as findings unless each
  suppression has a narrow reason.
- Dependency updates to `aws-cdk-lib`, `constructs`, CDK CLI, or construct
  libraries require synth/tests and a diff review when safe.

### Service Patterns And Cost

- For TypeScript Lambda code, prefer `NodejsFunction` or the repo-standard
  bundling construct over manually zipped assets. Keep bundling deterministic
  and do not exclude runtime dependencies unless the runtime and repo policy
  explicitly support it.
- Lambda memory, timeout, reserved concurrency, retries, and DLQs/destinations
  should match workload and environment. Treat unlimited concurrency on
  expensive or externally triggered paths as a cost and blast-radius risk.
- Pass resource identifiers such as table names, bucket names, queue URLs, and
  secret ARNs from constructs to runtime configuration. Do not hardcode
  generated names in application code.
- VPC design should match the environment: isolated subnets for private data
  planes, private-with-egress where outbound access is required, and NAT gateway
  count chosen deliberately for cost versus availability.
- DynamoDB billing mode should fit traffic: on-demand for unpredictable or low
  traffic, provisioned with autoscaling only when usage is predictable enough to
  justify it.
- S3 buckets that retain data should have lifecycle rules, version cleanup,
  encryption, public access blocking, and access logging decisions made
  explicitly.
- Important cross-stack or external integration values should be exposed through
  construct properties, outputs, SSM parameters, or documented imports. Do not
  leave consumers to rediscover deployed resource names manually.

## Handoff

End with:

- CDK apps/stacks/constructs reviewed
- AWS best-practice issues fixed
- security or deployment risks surfaced but not fixed
- commands run
- skipped validation with blocker and residual risk
- whether the change is ready for `review` from a CDK-quality standpoint
