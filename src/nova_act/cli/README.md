# Nova Act

Amazon Nova Act is available as an AWS service to build and manage fleets of reliable AI agents for automating production UI workflows at scale. Nova Act completes repetitive UI workflows in the browser and escalates to a human supervisor when appropriate. You can define workflows by combining the flexibility of natural language with Python code. Start by exploring in the web playground at nova.amazon.com/act, develop and debug in your IDE, deploy to AWS, and monitor your workflows in the AWS Console, all in just a few steps.

(Preview) Nova Act also integrates with external tools through API calls, remote MCP, or agentic frameworks, such as Strands Agents.

# Nova Act CLI

Deploy Nova Act workflows to AWS AgentCore Runtime with minimal setup!

## Overview

The Nova Act CLI provides a streamlined process for deploying workflows to AWS AgentCore Runtime. It handles containerization, ECR management, IAM roles, S3 bucket creation and AgentCore Runtime deployments automatically with account-based configuration management.

IMPORTANT: The Nova Act CLI is a convenience utility to quickstart the creation and deployment of remote Nova Act workflows. It **SHOULD NOT** be used as a dependency in production code!

## Installation

```bash
pip install "nova-act[cli]"
```

## Browser Commands

> **🤖 Coding Agents**: Run `act browser --help` for complete command usage, flags, and examples directly in your terminal.

Interactive browser automation commands for quick testing and development. Commands manage browser sessions locally and support custom NovaAct configuration. See `src/nova_act/cli/browser/README.md` for full architecture details.

### Available Commands

| Category | Command | Description |
|----------|---------|-------------|
| **Browsing** | `ask` | Ask a read-only question about the current page |
| | `back` | Go back in browser history |
| | `click` | Click an element described in natural language |
| | `console-log` | Capture and display browser console output |
| | `execute` | Execute browser actions using natural language (primary agent command) |
| | `fill-form` | Fill out a form using natural language field descriptions |
| | `forward` | Go forward in browser history |
| | `goto` | Navigate to a URL (raw Playwright go_to_url) |
| | `network-log` | Capture and display network requests/responses |
| | `page` | Get current page info (URL, title) |
| | `refresh` | Refresh the current page |
| | `scroll-to` | Scroll to an element or position on the page |
| | `tab-close` | Close a browser tab |
| | `tab-list` | List all open browser tabs |
| | `tab-new` | Open a new browser tab |
| | `tab-select` | Switch to a specific browser tab |
| | `type` | Type text into the currently focused element |
| | `verify` | Visually assert a condition is true on the current page |
| | `wait-for` | Poll until a condition is met on the current page |
| **Extraction** | `diff` | Observe page state before and after an action |
| | `evaluate` | Evaluate a JavaScript expression in the page context |
| | `extract` | Extract structured data from the current page |
| | `get-content` | Get page text content in text, HTML, or markdown format |
| | `pdf` | Save the current page as a PDF file |
| | `perf` | Collect page performance metrics |
| | `query` | Query page elements matching a CSS selector |
| | `screenshot` | Capture a screenshot of the current page |
| | `snapshot` | Capture accessibility tree snapshot |
| | `style` | Get computed CSS styles for elements matching a selector |
| **Session** | `session list` | List all active browser sessions |
| | `session close` | Close a specific browser session |
| | `session close-all` | Close all active browser sessions |
| | `session create` | Create a new browser session |
| | `session prune` | Remove stale sessions (24h+ inactive by default, or `--all`) |
| | `session export` | Export session history and artifacts |
| | `session record-show` | Show session recording |
| | `session trace-start` | Start CDP tracing |
| | `session trace-stop` | Stop CDP tracing and save trace file |
| **Setup** | `doctor` | Run diagnostic checks on the browser CLI environment |
| | `setup` | Store API key in local config for persistent authentication |
| | `qa-plan` | Generate QA test plan from Gherkin feature files |

### Basic Usage

```bash
act browser execute "Go to amazon.com and search for laptops"
act browser goto https://example.com
act browser ask "What is the main heading?"
act browser extract "Get all product prices"
act browser screenshot --output page.png
act browser query "a.nav-link" --properties "text,href"
act browser doctor
```

### Common Flags

All browsing and extraction commands share these flags:

| Flag | Description |
|------|-------------|
| `--session-id` | Session ID (default: `default`) |
| `--json` | Output results as structured JSON |
| `--quiet` / `-q` | Suppress SDK output for token efficiency |
| `--verbose` / `-v` | Show decorated output with full SDK trace |
| `--headless` / `--headed` | Control browser visibility (default: headless) |
| `--executable-path` | Path to custom Chromium-based browser executable |
| `--cdp` | Connect to existing browser via CDP WebSocket endpoint |
| `--auth-mode` | Authentication mode: `api-key` or `aws` (auto-detected) |
| `--profile` | AWS profile name for AWS auth |
| `--nova-arg KEY=VALUE` | Pass additional NovaAct parameters (repeatable) |

### Custom NovaAct Arguments

All browser commands support `--nova-arg key=value` (repeatable) to pass arguments to the NovaAct constructor.

```bash
act browser execute "test" --nova-arg headless=false --nova-arg screen_width=1920
```

Supported types: boolean (`true`/`false`/`1`/`0`/`yes`/`no`), integer, float, string. The CLI validates arguments against the NovaAct constructor signature.

### Session Management

Sessions persist across CLI invocations using Chrome DevTools Protocol (CDP):

```bash
# Default session (reused across commands)
act browser goto https://example.com
act browser execute "Click the login button"

# Named sessions for parallel workflows
act browser goto https://site1.com --session-id session1
act browser goto https://site2.com --session-id session2

# Session lifecycle management
act browser session create --session-id work --starting-page https://example.com
act browser session list
act browser session close --session-id work
act browser session prune --all
```

## Quick Start

### Option 1: Named Workflow Management (Recommended)
Create and manage named AWS Nova Act workflows for repeated deployments and console visibility:

```bash
# 1. Create workflow configuration
act workflow create --name my-workflow

# 2. Deploy the workflow
act workflow deploy --name my-workflow --source-dir /path/to/project

# 3. Run the deployed workflow
act workflow run --name my-workflow --payload '{"input": "data"}'
```

### Option 2: Quick Deploy
Deploy any Python script directly without pre-creating a named workflow:

```bash
# Deploy a single script file
act workflow deploy --entry-point /path/to/your/script.py

# Deploy a directory with auto-detected entry point
act workflow deploy --source-dir /path/to/your/project

# Deploy with specific entry point
act workflow deploy --source-dir /path/to/project --entry-point my_script.py

# Run the deployed workflow
# The above commands auto-create a workflow name like: workflow-20251130-120945
act workflow run --name <auto-created-workflow-name> --payload '{"input": "test data"}'
```

**Note:** Quick deploy creates a persistent workflow with auto-generated name. The workflow remains in your configuration and can be managed with standard workflow commands (`list`, `show`, `delete`, etc.).

## Creating A WorkflowDefinition

### Using Nova Act CLI

The `act workflow create --name <workflow-name>` command automatically creates a workflow definition with the provided name and the default Nova Act CLI S3 bucket (`nova-act-{account-id}-{region}`).

### Using AWS CLI

**Note:** You may need to update your AWS CLI to the latest version to access the `nova-act` service commands.

```bash
# Create workflow definition with S3 export configuration
aws nova-act create-workflow-definition \
  --name my-workflow \
  --export-config '{
    "s3BucketName": "my-bucket",
    "s3KeyPrefix": "nova-act-workflows"
  }' \
  --region us-east-1
```

### Using AWS SDK (boto3)

**Note:** This code sets up an AWS resource (WorkflowDefinition) that will later be used with the AWS Nova Act service in your actual workflow code that uses the Nova Act SDK. There is no need to recreate a workflow definition at runtime.

```python
import boto3

# Create boto3 client for Nova Act workflow management
client = boto3.client('nova-act')

# Create workflow definition with S3 export configuration
response = client.create_workflow_definition(
    name='my-workflow',  # Replace with your workflow name
    exportConfig={
        's3BucketName': 'my-bucket',  # Replace with your S3 bucket
        's3KeyPrefix': 'nova-act-workflows'
    }
)

print(f"Created workflow: {response['name']}")
```

## Commands

### Core Workflow Commands

- **`create`** - Register a new workflow in configuration
- **`deploy`** - Build and deploy workflow to AWS AgentCore
- **`run`** - Execute deployed workflow with payload
- **`list`** - Show all configured workflows
- **`show`** - Display detailed workflow information
- **`update`** - Modify workflow configuration (source directory, entry point)
- **`delete`** - Remove workflow from configuration


**Note**: Use `deploy` command to rebuild and redeploy with updated code.



### Deployment Modes

**Quick Deploy**: Automatically creates workflow for immediate deployment
```bash
act workflow deploy --source-dir /path/to/code
# Generates name like: workflow-20251130-120945
```

**Note:** Workflows created via quick deploy are persistent, not temporary.

**Named Workflow**: Uses pre-configured workflow settings
```bash
act workflow deploy --name my-workflow --source-dir /path/to/code
```

## Configuration

Workflows are stored in separate state files per AWS account and region in `~/.act_cli/state/{account_id}/{region}/workflows.json` with file locking for concurrent access protection. Workflow user preferences are stored in `~/.act_cli/config.yml`. Browser CLI configuration (API key) is stored separately in `~/.act_cli/browser/config.yaml`.

**State File Structure** (`~/.act_cli/state/123456789012/us-east-1/workflows.json`):
```json
{
  "workflows": {
    "my-workflow": {
      "name": "my-workflow",
      "directory_path": "/path/to/build/dir/",
      "created_at": "2024-10-30T12:51:39.000Z",
      "workflow_definition_arn": "arn:aws:nova-act:us-east-1:123456789012:workflow-definition/my-workflow",
      "deployments": {
        "agentcore": {
          "deployment_arn": "arn:aws:bedrock-agentcore:us-east-1:123456789012:runtime/my_workflow_abc123",
          "image_uri": "123456789012.dkr.ecr.us-east-1.amazonaws.com/nova-act-cli-default:my-workflow-20241030-125139",
          "image_tag": "my-workflow-20241030-125139"
        }
      },
      "metadata": null,
      "last_image_tag": "my-workflow-20241030-125139"
    }
  },
  "last_updated": "2024-10-30T12:51:39.000Z",
  "version": "1.0"
}
```

**Note:** Region and account_id are encoded in the file path hierarchy, not stored in the workflow object.

### State Management

**File Locking**: Concurrent CLI operations are protected with file locks (30s timeout)

**State Isolation**: Each AWS account + region combination has separate state:
```
~/.act_cli/state/
├── 123456789012/
│   ├── us-east-1/
│   │   └── workflows.json
│   └── us-west-2/
│       └── workflows.json
└── 987654321098/
    └── us-east-1/
        └── workflows.json
```

### State Schema Fields

**WorkflowInfo Fields:**
- `name` - Workflow identifier
- `directory_path` - Path to source/build directory (updated on each deployment)
- `created_at` - Workflow creation timestamp
- `workflow_definition_arn` - ARN of associated WorkflowDefinition (optional)
- `deployments.agentcore` - AgentCore deployment information (if deployed)
  - `deployment_arn` - ARN of AgentCore runtime
  - `image_uri` - Full ECR image URI
  - `image_tag` - Image tag used for deployment
- `metadata` - Custom metadata dictionary (optional)
- `last_image_tag` - Most recent image tag used

**RegionState Fields:**
- `workflows` - Dictionary of workflow name to WorkflowInfo
- `last_updated` - Timestamp of last state update
- `version` - State schema version

**Note:** Region and account ID are not stored in the workflow object; they are encoded in the file path hierarchy.

## Entry Point Detection

The CLI uses the following entry point resolution:

1. **Explicit specification** - Use `--entry-point filename.py` to specify entry point
2. **Default fallback** - If not specified, defaults to `main.py`

**Entry Point Requirements:**
- Must be a `.py` file
- Must contain `def main(payload):` function with at least one parameter
- Use `--skip-entrypoint-validation` to bypass validation

**Note:** The CLI does not automatically detect single `.py` files. You must either:
- Name your entry point `main.py` (default)
- Explicitly specify with `--entry-point your_script.py`

**Skipping Validation**:

Bypass entry point validation for non-standard workflows:

```bash
act workflow deploy --source-dir /path/to/code --skip-entrypoint-validation
```

**When to Use**:
- Entry point uses dynamic function loading
- Custom parameter signatures beyond `def main(payload):`
- Testing experimental workflow patterns

**Risks**:
- Runtime errors if entry point doesn't match AgentCore expectations
- Harder to debug deployment issues

## IAM Role Management

**Auto-Creation (Default):**
```bash
act workflow deploy --source-dir /path/to/code
# Creates: nova-act-{workflow-name}-role
```

**Use Existing Role:**
```bash
act workflow deploy ... --execution-role-arn "arn:aws:iam::123456789012:role/MyRole"
```

**Auto-created roles include permissions for:**
- Bedrock AgentCore operations
- ECR image access
- CloudWatch Logs
- X-Ray tracing
- S3 access (nova-act-* buckets)

## Region Support

Deploy to different regions with account-based tracking:

```bash
act workflow deploy --name my-workflow --region us-west-2
act workflow run --name my-workflow --region us-west-2
```

Important Note: The AWS Nova Act service is only in us-east-1 as of now!


## AWS Profile Support

Use different AWS profiles from `~/.aws/credentials`:

```bash
# Deploy with specific profile
act workflow --profile <aws_profile_name> deploy --name my-workflow --source-dir /path/to/code

# Run with specific profile
act workflow --profile <aws_profile_name> run --name my-workflow --payload '{}'
```

**Note**: The `--profile` option must come before the subcommand (deploy, run, etc.)

## Environment Variables

Pass environment variables to your workflow at runtime using the `AC_HANDLER_ENV` payload field:

```bash
# Pass NOVA_ACT_API_KEY to workflow
act workflow run --name my-workflow --payload '{
  "AC_HANDLER_ENV": {
    "NOVA_ACT_API_KEY": "your-api-key-here"
  },
  "input": "data"
}'
```

**How It Works**:
1. Include `AC_HANDLER_ENV` dictionary in your payload
2. The AgentCore handler extracts these variables before running your workflow
3. Variables are set in `os.environ` and available to your code

**Blocked keys**: for safety the handler ignores payload entries that choose what code runs or where credentials
and traffic go (compared case-insensitively): `ENTRY_POINT`, `NOVA_ACT_WORKFLOW_RUN_ID`, `NOVA_ACT_BROWSER_ARGS`,
`NOVA_ACT_CHROME_CHANNEL`, `CHROME_PATH`, `PATH`, `HOME`, `TMPDIR`, `BASH_ENV`, `ENV`, `PROMPT_COMMAND`, `IFS`, `SHELLOPTS`, `BASHOPTS`, `BROWSER`, the CA bundle keys
(`SSL_CERT_FILE`, `SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`), libc and resolver keys (`GLIBC_TUNABLES`,
`LOCPATH`, `NLSPATH`, `GCONV_PATH`, `HOSTALIASES`, `RES_OPTIONS`, `LOCALDOMAIN`), any key starting with `AWS_`, `PYTHON`,
`LD_`, `DYLD_`, `NODE_`, `PLAYWRIGHT_`, `OPENSSL_`, `MALLOC_`, `BOTO_`, `GRPC_` or `XDG_`, any key ending in `_PROXY`, and any
key containing `_ENDPOINT_URL`. Set these at deploy time with `--env` instead. Other keys, including
`NOVA_ACT_API_KEY`, are applied as before. Entries whose key or value is not a valid string are ignored too. Dropped key
names (not values) are logged as a warning.

**Benefits**:
- Change configuration without redeploying your AgentCore Runtime
- Pass different credentials per execution
- Test with different settings instantly

**Common Use Cases**:
- `NOVA_ACT_API_KEY` - Nova Act API key for browser automation
- Custom API keys and credentials
- Feature flags and configuration values

**Example Workflow**:
```python
import os

def main(payload):
    api_key = os.environ.get("NOVA_ACT_API_KEY")
    # Use api_key in your workflow
```

## CLI Themes

Customize CLI output styling for different environments.

**Available Themes**:
- `default` - Full color output (default)
- `minimal` - Reduced colors for readability
- `none` - No styling (ideal for CI/CD and automation)

**Set Theme via Environment Variable**:
```bash
export ACT_CLI_THEME=none
act workflow deploy --source-dir /path/to/code
```

**Set Theme in User Config** (`~/.act_cli/config.yml`):
```yaml
theme:
  name: minimal
  enabled: true
```

**Use Cases**:
- `none` theme for CI/CD pipelines and log parsing
- `minimal` theme for terminals with limited color support
- `default` theme for interactive development

## AWS Resources Created

- **ECR Repository**: `nova-act-cli-default` (auto-created, shared across workflows)
- **IAM Role**: `nova-act-{workflow-name}-role` (auto-created unless `--execution-role-arn` provided)
- **S3 Bucket**: `nova-act-{account-id}-{region}` (auto-created unless `--skip-s3-creation` or custom bucket specified)
- **AgentCore Runtime**: Container-based runtime for execution (one per workflow)
- **WorkflowDefinition**: Nova Act Workflow Definition (auto-created via nova-act service)
- **CloudWatch Log Groups**: 
  - `/aws/bedrock-agentcore/runtimes/{agent-id}-default` (runtime logs)
  - `/aws/bedrock-agentcore/runtimes/{agent-id}-default/runtime-logs` (OpenTelemetry logs)

**AWS Console Access**:

After deployment, the CLI provides direct AWS Console links:

```
✓ Workflow deployed successfully
  View in AWS Console: https://console.aws.amazon.com/bedrock/agentcore/...
```

Console links provide access to:
- Bedrock AgentCore Runtime details
- CloudWatch Logs for workflow execution
- ECR repository for container images

## Advanced Options

### Build Configuration
```bash
# Build the image in AWS CodeBuild instead of local Docker
act workflow deploy --name my-workflow --source-dir ./src --remote-build

# Custom build directory
act workflow deploy --build-dir /tmp/my-build

# Custom ECR repository
act workflow deploy --ecr-repo 123456789012.dkr.ecr.us-east-1.amazonaws.com/my-repo

# Install the project's wheels/*.whl into the image
act workflow deploy --name my-workflow --source-dir ./src --bundle-wheels
```

**Bundled wheels** (`--bundle-wheels`): installs every `wheels/*.whl` in the project into the image, after
`requirements.txt`. The bundled build replaces any installed build of that package (even at the same version),
then pip adds the wheel's dependencies that are still missing. A package already installed from
`requirements.txt` stays at its pinned version when that version satisfies the wheel; if it does not, pip
replaces it with one that does and prints a warning. It is off by default: without the flag, `wheels/*.whl`
files are not installed (the CLI logs a warning). Each wheel must install on the runtime image (linux/arm64,
Python 3.12): ship a pure-Python wheel (`py3-none-any`) or one built for manylinux aarch64 and `cp312`. The
build stops with an error naming `wheels/` when a wheel does not fit the image or a dependency cannot be found.

**Remote Build** (`--remote-build`): AgentCore runs arm64 images. Without this flag the CLI runs
`docker build --platform linux/arm64` locally, which needs Docker and, on an x86 machine, arm64 emulation.
With it, the CLI uploads the build context to its default S3 bucket (`codebuild-sources/`), creates or
updates a CodeBuild project `nova-act-build-{workflow-slug}-{hash}-{region}` (an ARM container), and builds and
pushes the image there. Each workflow gets its own project per region, so workflows in one account do not change
each other's build role, and every redeploy of a workflow reuses its project. Earlier CLI versions used one
shared project, `nova-act-build-{region}`; it is no longer used, and you can delete it. The uploaded zip stays
in the bucket under `codebuild-sources/`. The project's service role is the workflow's execution role, so the
caller needs `iam:PassRole` on it. No local Docker is needed.

**Build Artifact Preservation**:

Build directories preserve artifacts for debugging or reuse:

```bash
# Use custom build directory
act workflow deploy --source-dir /path/to/code --build-dir /tmp/my-build

# Overwrite existing build directory without prompting
act workflow deploy --source-dir /path/to/code --build-dir /tmp/my-build --overwrite-build-dir
```

`--overwrite-build-dir` deletes everything in the build directory before copying the new build context, so
files from an earlier deploy cannot end up in the image. The CLI refuses to empty `/`, your home directory, or
a directory that is or contains the project.

**Default Behavior**: 
- Builds are stored in `~/.act_cli/builds/{workflow-name}/`
- Build artifacts are **persistent** and not automatically cleaned up
- Default builds always overwrite previous builds for the same workflow
- Custom build directories require `--overwrite-build-dir` flag to overwrite

### Build Artifact Management

**Default Build Location:**
```bash
~/.act_cli/builds/{workflow-name}/
```

**Cleanup:**
Build artifacts are persistent and not automatically removed. To clean up:

```bash
# Remove specific workflow build
rm -rf ~/.act_cli/builds/my-workflow

# Remove all builds
rm -rf ~/.act_cli/builds/
```

### VPC Network Mode

By default the AgentCore runtime uses the PUBLIC network mode, which needs no VPC setup. To run the
runtime in your own VPC, pass `--network-mode VPC` with at least one private `--subnet` and your own
`--security-group`:

```bash
act workflow deploy --name my-workflow --source-dir ./src --network-mode VPC \
  --subnet subnet-aaa --subnet subnet-bbb --security-group sg-123
```

The runtime's ENIs land in the given subnets behind the given security group. The CLI does not create or
change any network resources: you bring the subnets, the security group, and the endpoints the runtime
needs. Set them up once per VPC (CDK, CloudFormation, Terraform, or the console) and keep them long-lived,
not tied to a per-deploy stack. AgentCore can keep a runtime's ENIs for some time after the runtime is
deleted (see the AWS guide below), which blocks tearing down a security group or endpoint along with it.

**Network mode on redeploy:** `--network-mode` is optional. Omit it and a new runtime defaults to PUBLIC,
while a redeploy of an existing runtime keeps whatever network configuration it already has (a VPC runtime
stays in its VPC with the same subnets and security group). To change the mode, pass it explicitly:
`--network-mode PUBLIC` moves a VPC runtime back to PUBLIC, and `--network-mode VPC` (with `--subnet` and
`--security-group`) moves it into a VPC. To preserve an existing runtime's network configuration the CLI
reads it with `bedrock-agentcore:GetAgentRuntime`; if that read is denied or fails, the redeploy stops with
an error rather than silently changing the network, so grant that permission or pass `--network-mode`
explicitly. The CLI makes this read before it builds the image, so a missing permission fails in seconds.

**What the runtime needs in the VPC:**

- A **runtime security group**: no inbound rules; outbound HTTPS (443) so the runtime can reach the Nova
  Act service and the endpoints below. This is what you pass to `--security-group`.
- **Internet egress through a NAT gateway (required).** There is no VPC endpoint service for Nova Act, so the
  runtime reaches `nova-act.<region>.amazonaws.com` (and any website the workflow opens) over the internet.
  The runtime subnets must route `0.0.0.0/0` to a NAT gateway. Without it the runtime pulls its image but
  times out calling Nova Act. The NAT gateway also gives the runtime S3 (for ECR image layers) and the AWS
  service endpoints.
- **Optional VPC endpoints**, to keep AWS traffic inside the VPC instead of going through NAT: an S3 gateway
  endpoint, and interface endpoints with private DNS for `com.amazonaws.<region>.bedrock-agentcore`,
  `...bedrock-agentcore-control`, `...ecr.api`, `...ecr.dkr` and `...logs`. Their endpoint security group must
  allow HTTPS from the runtime security group. Private DNS applies VPC-wide, so other workloads in the VPC
  resolve to these endpoints too.
- The VPC must have **DNS resolution** and **DNS hostnames** turned on.

AWS guide for running AgentCore in a VPC:
https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-vpc.html

**Reference CDK** (adapt the VPC lookup and names to your account):

```typescript
import { Stack } from 'aws-cdk-lib';
import * as ec2 from 'aws-cdk-lib/aws-ec2';

const vpc = ec2.Vpc.fromLookup(this, 'Vpc', { vpcId: 'vpc-xxxxxxxx' });
const region = Stack.of(this).region;

// Runtime security group: no inbound, outbound HTTPS only. Pass this to --security-group.
const runtimeSg = new ec2.SecurityGroup(this, 'NovaActRuntimeSg', {
  vpc,
  allowAllOutbound: false,
  description: 'Nova Act AgentCore runtime',
});
runtimeSg.addEgressRule(ec2.Peer.anyIpv4(), ec2.Port.tcp(443), 'HTTPS to endpoints and the Nova Act service');

// Optional (with the endpoints below): endpoint security group, HTTPS from the runtime.
const endpointSg = new ec2.SecurityGroup(this, 'NovaActEndpointSg', { vpc, allowAllOutbound: false });
endpointSg.addIngressRule(runtimeSg, ec2.Port.tcp(443), 'HTTPS from the runtime');

// Optional: interface endpoints (private DNS on), so this AWS traffic does not go through NAT.
for (const name of ['bedrock-agentcore', 'bedrock-agentcore-control', 'ecr.api', 'ecr.dkr', 'logs']) {
  new ec2.InterfaceVpcEndpoint(this, `Vpce-${name}`, {
    vpc,
    service: new ec2.InterfaceVpcEndpointService(`com.amazonaws.${region}.${name}`, 443),
    privateDnsEnabled: true,
    securityGroups: [endpointSg],
    subnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
  });
}

// The runtime subnets (PRIVATE_WITH_EGRESS) must route 0.0.0.0/0 to a NAT gateway: the Nova Act service
// has no VPC endpoint, so it is reached over the internet.

// Optional: S3 gateway endpoint, so ECR image layers do not go through NAT.
new ec2.GatewayVpcEndpoint(this, 'S3Gateway', { vpc, service: ec2.GatewayVpcEndpointAwsService.S3 });
```

CloudFormation (`AWS::EC2::SecurityGroup`, `AWS::EC2::VPCEndpoint`) or Terraform (`aws_security_group`,
`aws_vpc_endpoint`) express the same resources.

**Deploy-time environment variables (`--env`):** set on the runtime itself, for every invoke. This differs
from `AC_HANDLER_ENV` (see [Environment Variables](#environment-variables)), which one invoke payload sets for
that invoke only. Pass them with `--env KEY=VALUE` (repeatable). On redeploy, omit `--env` to keep
the runtime's current variables (the CLI reads them with `bedrock-agentcore:GetAgentRuntime`, as for the
network). Passing any `--env` replaces the whole set: a variable you do not pass again is removed.

Do not put secrets in runtime environment variables. They are stored in plain text, and anyone allowed
`bedrock-agentcore:GetAgentRuntime` on the runtime can read them. Keep secrets (such as the Nova Act API key)
in AWS Secrets Manager and read them at run time; grant the execution role `secretsmanager:GetSecretValue` on
that secret (the CLI-created role does not include it).

### Execution Options
```bash
# Run with log tailing
act workflow run --name my-workflow --payload '{}' --tail-logs

# Run with payload file
act workflow run --name my-workflow --payload-file payload.json
```

**Log Streaming Details**:

The `--tail-logs` flag streams real-time logs during workflow execution:

**Log Sources**:
- Application logs (stdout/stderr from your workflow)
- OpenTelemetry logs (tracing and instrumentation)

**Log Groups**:
- `/aws/bedrock/agentcore/{agent-id}` - Application logs
- `/aws/bedrock/agentcore/{agent-id}/otel` - OTEL logs

**Behavior**:
- Streams logs in real-time until workflow completes
- Automatically handles log delays and pagination
- Ctrl+C stops tailing but doesn't terminate workflow

### S3 Bucket Configuration

Nova Act workflows may configure S3 buckets for artifact storage. The CLI manages this automatically.

**Default Behavior** (auto-creates bucket):
```bash
act workflow deploy --source-dir /path/to/code
# Creates: nova-act-{account-id}-{region}
```

**Custom Bucket**:
```bash
act workflow deploy --source-dir /path/to/code --s3-bucket-name my-custom-bucket
```

**Skip S3 Creation**:
```bash
act workflow deploy --source-dir /path/to/code --skip-s3-creation
```

**Bucket Requirements**:
- Must be in the same region as the workflow
- Used for workflow definition exports and artifacts

### Workflow Definition Management

Each workflow is backed by a Nova Act WorkflowDefinition resource.

**Automatic Creation** (default):
```bash
act workflow deploy --name my-workflow --source-dir /path/to/code
# Creates WorkflowDefinition automatically
```

**Use Existing WorkflowDefinition**:

To associate an existing WorkflowDefinition with a workflow, use the `create` or `update` commands:

```bash
# During workflow creation
act workflow create --name my-workflow \
  --workflow-definition-arn arn:aws:nova-act:us-east-1:123456789012:workflow-definition/my-workflow

# Or update existing workflow
act workflow update --name my-workflow \
  --workflow-definition-arn arn:aws:nova-act:us-east-1:123456789012:workflow-definition/my-workflow
```

**ARN Format**:
```
arn:aws:nova-act:{region}:{account-id}:workflow-definition/{workflow-name}
```

**Important**: Workflow name must match the name in the ARN. The CLI validates this automatically.

## File Locations

### Workflow Data
- State files: `~/.act_cli/state/{account_id}/{region}/workflows.json` (per region/account)
- Workflow user config: `~/.act_cli/config.yml`
- Build artifacts: `~/.act_cli/builds/{workflow-name}/` (persistent)

### Browser Data
- Browser config: `~/.act_cli/browser/config.yaml` (API key, `0o600` permissions)
- Session metadata: `~/.act_cli/browser/sessions/` (per-session JSON files)
- Command logs: `~/.act_cli/browser/session_logs/`

### Lock Files
- State locks: `~/.act_cli/state/{account_id}-{region}.lock` (temporary, for concurrent access)

## Requirements

- **AWS CLI**: Configured with appropriate permissions
- **Docker**: For building containers  
- **Python 3.10+**: For running the CLI
- **AWS Permissions**: IAM, ECR, AgentCore, STS access

## Troubleshooting

### Docker Build Issues
Ensure Docker is running and accessible:
```bash
docker --version
```

### AWS Authentication
Verify AWS credentials and account access:
```bash
aws sts get-caller-identity
```

### ECR Login Issues
The CLI handles ECR authentication automatically, but you can manually refresh:
```bash
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin {account-id}.dkr.ecr.us-east-1.amazonaws.com
```

### Entry Point Validation
If your entry point doesn't follow the expected pattern:
```bash
act workflow deploy --skip-entrypoint-validation --source-dir /path/to/code
```

### Common Error Scenarios

The CLI detects common issues and provides actionable guidance:

**Credential Errors**:
```
Error: AWS credentials not configured
→ Run: aws configure
→ Or set: AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY
```

**Permission Errors**:
```
Error: Missing IAM permission: ecr:CreateRepository
→ Required for: Creating ECR repository for workflow images
→ Add policy: AmazonEC2ContainerRegistryFullAccess
→ Or create repository manually with --ecr-repo
```

**Docker Not Running**:
```
Error: Docker daemon not accessible
→ Start Docker Desktop or Docker service
→ Verify: docker ps
```

**Entry Point Validation Errors**:
```
Error: Entry point missing main() function
→ Add: def main(payload): ...
→ Or use: --skip-entrypoint-validation
```

## AWS Permissions

The CLI requires permissions across multiple AWS services. Choose the appropriate policy based on your use case.

### Complete Policy (All Features)

For full CLI functionality including deployment and execution:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "STSIdentityVerification",
      "Effect": "Allow",
      "Action": ["sts:GetCallerIdentity"],
      "Resource": "*"
    },
    {
      "Sid": "IAMRoleManagement",
      "Effect": "Allow",
      "Action": [
        "iam:CreateRole",
        "iam:GetRole",
        "iam:PutRolePolicy",
        "iam:DeleteRolePolicy",
        "iam:AttachRolePolicy",
        "iam:UpdateAssumeRolePolicy"
      ],
      "Resource": "arn:aws:iam::*:role/nova-act-*"
    },
    {
      "Sid": "PassExecutionRole",
      "Effect": "Allow",
      "Action": ["iam:PassRole"],
      "Resource": "arn:aws:iam::*:role/nova-act-*",
      "Condition": {
        "StringEquals": {
          "iam:PassedToService": ["bedrock-agentcore.amazonaws.com", "codebuild.amazonaws.com"]
        }
      }
    },
    {
      "Sid": "CodeBuildRemoteBuild",
      "Effect": "Allow",
      "Action": [
        "codebuild:CreateProject",
        "codebuild:UpdateProject",
        "codebuild:BatchGetProjects",
        "codebuild:StartBuild",
        "codebuild:BatchGetBuilds"
      ],
      "Resource": "arn:aws:codebuild:*:*:project/nova-act-build-*"
    },
    {
      "Sid": "ECRRepositoryManagement",
      "Effect": "Allow",
      "Action": [
        "ecr:GetAuthorizationToken",
        "ecr:DescribeRepositories",
        "ecr:CreateRepository"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ECRImageOperations",
      "Effect": "Allow",
      "Action": [
        "ecr:BatchGetImage",
        "ecr:GetDownloadUrlForLayer",
        "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload",
        "ecr:PutImage"
      ],
      "Resource": "arn:aws:ecr:*:*:repository/*"
    },
    {
      "Sid": "S3BucketManagement",
      "Effect": "Allow",
      "Action": [
        "s3:CreateBucket",
        "s3:HeadBucket",
        "s3:GetBucketLocation",
        "s3:ListBucket",
        "s3:PutBucketPublicAccessBlock",
        "s3:GetBucketPublicAccessBlock",
        "s3:PutBucketEncryption",
        "s3:GetBucketEncryption",
        "s3:PutBucketVersioning",
        "s3:GetBucketVersioning",
        "s3:ListAllMyBuckets"
      ],
      "Resource": "arn:aws:s3:::nova-act-*"
    },
    {
      "Sid": "S3ObjectOperations",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::nova-act-*/*"
    },
    {
      "Sid": "BedrockAgentCoreCreateAndList",
      "Effect": "Allow",
      "Action": [
        "bedrock-agentcore:CreateAgentRuntime",
        "bedrock-agentcore:ListAgentRuntimes"
      ],
      "Resource": "*"
    },
    {
      "Sid": "BedrockAgentCoreWorkflowRuntimes",
      "Effect": "Allow",
      "Action": [
        "bedrock-agentcore:UpdateAgentRuntime",
        "bedrock-agentcore:GetAgentRuntime"
      ],
      "Resource": "arn:aws:bedrock-agentcore:*:*:runtime/*",
      "Condition": {
        "Null": { "aws:ResourceTag/nova-act-workflow-definition-v1": "false" }
      }
    },
    {
      "Sid": "BedrockAgentCoreData",
      "Effect": "Allow",
      "Action": ["bedrock-agentcore:InvokeAgentRuntime"],
      "Resource": "*"
    },
    {
      "Sid": "NovaActWorkflowDefinitions",
      "Effect": "Allow",
      "Action": [
        "nova-act:CreateWorkflowDefinition",
        "nova-act:GetWorkflowDefinition",
        "nova-act:DeleteWorkflowDefinition"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudWatchLogsStreaming",
      "Effect": "Allow",
      "Action": [
        "logs:StartLiveTail",
        "logs:DescribeLogGroups",
        "logs:DescribeLogStreams"
      ],
      "Resource": "*"
    }
  ]
}
```

### Minimal Policy (Run Workflows Only)

For users who only need to execute existing workflows:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "sts:GetCallerIdentity",
        "bedrock-agentcore:InvokeAgentRuntime",
        "logs:StartLiveTail",
        "logs:DescribeLogGroups",
        "logs:DescribeLogStreams"
      ],
      "Resource": "*"
    }
  ]
}
```

### Developer Policy (Deploy Without IAM Role Creation)

For developers who deploy workflows but use pre-created execution roles:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["sts:GetCallerIdentity"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": ["iam:GetRole"],
      "Resource": "arn:aws:iam::*:role/nova-act-*"
    },
    {
      "Effect": "Allow",
      "Action": ["iam:PassRole"],
      "Resource": "arn:aws:iam::*:role/nova-act-*",
      "Condition": {
        "StringEquals": {
          "iam:PassedToService": ["bedrock-agentcore.amazonaws.com", "codebuild.amazonaws.com"]
        }
      }
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecr:GetAuthorizationToken",
        "ecr:DescribeRepositories",
        "ecr:CreateRepository",
        "ecr:BatchGetImage",
        "ecr:GetDownloadUrlForLayer",
        "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload",
        "ecr:PutImage"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:CreateBucket",
        "s3:HeadBucket",
        "s3:GetBucketLocation",
        "s3:ListBucket",
        "s3:PutBucketPublicAccessBlock",
        "s3:GetBucketPublicAccessBlock",
        "s3:PutBucketEncryption",
        "s3:GetBucketEncryption",
        "s3:PutBucketVersioning",
        "s3:GetBucketVersioning",
        "s3:ListAllMyBuckets",
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": ["arn:aws:s3:::nova-act-*", "arn:aws:s3:::nova-act-*/*"]
    },
    {
      "Effect": "Allow",
      "Action": [
        "codebuild:CreateProject",
        "codebuild:UpdateProject",
        "codebuild:BatchGetProjects",
        "codebuild:StartBuild",
        "codebuild:BatchGetBuilds"
      ],
      "Resource": "arn:aws:codebuild:*:*:project/nova-act-build-*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "bedrock-agentcore:CreateAgentRuntime",
        "bedrock-agentcore:ListAgentRuntimes",
        "bedrock-agentcore:InvokeAgentRuntime"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "bedrock-agentcore:UpdateAgentRuntime",
        "bedrock-agentcore:GetAgentRuntime"
      ],
      "Resource": "arn:aws:bedrock-agentcore:*:*:runtime/*",
      "Condition": {
        "Null": { "aws:ResourceTag/nova-act-workflow-definition-v1": "false" }
      }
    },
    {
      "Effect": "Allow",
      "Action": [
        "nova-act:CreateWorkflowDefinition",
        "nova-act:GetWorkflowDefinition",
        "nova-act:DeleteWorkflowDefinition"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:StartLiveTail",
        "logs:DescribeLogGroups",
        "logs:DescribeLogStreams"
      ],
      "Resource": "*"
    }
  ]
}
```

**Usage**: Provide existing role with `--execution-role-arn` flag:
```bash
act workflow deploy --source-dir /path/to/code \
  --execution-role-arn arn:aws:iam::123456789012:role/nova-act-my-execution-role
```

The `iam:PassRole` statement matches roles named `nova-act-*`. Name your execution role that way, or change
that statement's `Resource` to your role's ARN. The CodeBuild statement is needed only for `--remote-build`
(the build project runs as the execution role, so the role is also passed to `codebuild.amazonaws.com`).

`GetAgentRuntime` and `UpdateAgentRuntime` are limited to runtimes the CLI created (it tags each runtime
with `nova-act-workflow-definition-v1`). Do not widen them to every runtime: `GetAgentRuntime` returns a
runtime's environment variables in plain text.

### Permission Requirements by Command

| Command | Required Permissions |
|---------|---------------------|
| `create` | STS, Nova Act, S3 (unless `--skip-s3-creation`) |
| `deploy` | STS, IAM (unless `--execution-role-arn`), `iam:PassRole` on the execution role, ECR, S3, Bedrock AgentCore, Nova Act |
| `deploy --remote-build` | The `deploy` permissions plus CodeBuild (`nova-act-build-*` projects) |
| `run` | STS, Bedrock AgentCore |
| `run --tail-logs` | STS, Bedrock AgentCore, CloudWatch Logs |
| `list` | STS only |
| `show` | STS only |
| `update` | STS, Nova Act |
| `delete` | STS only |

### Resource Naming Patterns

The CLI creates AWS resources with predictable naming:

| Resource | Pattern | Example |
|----------|---------|---------|
| IAM Role | `nova-act-{workflow-name}-role` | `nova-act-my-workflow-role` |
| ECR Repository | `nova-act-cli-default` | `nova-act-cli-default` |
| S3 Bucket | `nova-act-{account-id}-{region}` | `nova-act-123456789012-us-east-1` |
| CloudWatch Log Group | `/aws/bedrock-agentcore/{agent-id}-{endpoint}` | `/aws/bedrock-agentcore/ABC123-default` |
| CloudWatch Runtime Logs | `/aws/bedrock-agentcore/runtimes/{agent-id}-default` | `/aws/bedrock-agentcore/runtimes/ABC123-default` |
| CloudWatch OTEL Logs | `/aws/bedrock-agentcore/runtimes/{agent-id}-default/runtime-logs` | `/aws/bedrock-agentcore/runtimes/ABC123-default/runtime-logs` |
