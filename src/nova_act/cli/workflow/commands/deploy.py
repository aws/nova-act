# Copyright 2025 Amazon Inc

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Deploy command for Nova Act CLI."""

from __future__ import annotations

import tempfile
from typing import TYPE_CHECKING

import click

from nova_act.cli.core.clients.agentcore.constants import PUBLIC_NETWORK_MODE, VPC_NETWORK_MODE
from nova_act.cli.core.constants import BUILD_DIR_PREFIX, DEFAULT_ENTRY_POINT
from nova_act.cli.core.error_detection import (
    get_docker_build_failed_message,
    get_docker_not_running_message,
    is_docker_running,
)
from nova_act.cli.core.exceptions import CodeBuildError, ConfigurationError, DeploymentError, ValidationError
from nova_act.cli.core.styling import (
    command,
    header,
    secondary,
    styled_error_exception,
    success,
    value,
)
from nova_act.cli.workflow.commands.error_handlers import handle_client_error, handle_credential_error
from nova_act.cli.workflow.utils.arn import (
    extract_agent_id_from_arn,
    extract_workflow_definition_name_from_arn,
)
from nova_act.cli.workflow.utils.console import (
    build_bedrock_agentcore_console_url,
    build_nova_act_workflow_console_url,
)

if TYPE_CHECKING:
    from nova_act.cli.core.types import WorkflowInfo


def _handle_docker_error(build_dir: str | None) -> None:
    """Handle Docker build errors."""
    if not is_docker_running():
        raise styled_error_exception(get_docker_not_running_message())

    build_path = build_dir or f"{tempfile.gettempdir()}/{BUILD_DIR_PREFIX}*/"
    raise styled_error_exception(get_docker_build_failed_message(build_path=build_path))


def _build_network_configuration(
    network_mode: str | None, subnets: tuple[str, ...], security_groups: tuple[str, ...]
) -> dict[str, object] | None:
    """Build the AgentCore networkConfiguration.

    Returns None when --network-mode was omitted, meaning "unspecified": a new runtime defaults to PUBLIC
    and a redeploy keeps the runtime's current networking. An explicit --network-mode PUBLIC returns a
    PUBLIC config so an intentional switch (for example VPC back to PUBLIC on redeploy) is honored, which
    an omitted flag must not do.
    """
    if network_mode == VPC_NETWORK_MODE:
        if not subnets or not security_groups:
            raise styled_error_exception("VPC network mode requires at least one --subnet and one --security-group.")
        return {
            "networkMode": VPC_NETWORK_MODE,
            "networkModeConfig": {"subnets": list(subnets), "securityGroups": list(security_groups)},
        }
    # PUBLIC or omitted: VPC options are not valid here.
    if subnets or security_groups:
        raise styled_error_exception(
            "--subnet and --security-group need --network-mode VPC. Add it, or remove these options."
        )
    if network_mode == PUBLIC_NETWORK_MODE:
        return {"networkMode": PUBLIC_NETWORK_MODE}
    return None


def _parse_env(env: tuple[str, ...]) -> dict[str, str]:
    """Parse repeated KEY=VALUE --env options into a dict."""
    parsed: dict[str, str] = {}
    for item in env:
        key, separator, val = item.partition("=")
        if not separator or not key:
            raise styled_error_exception(f"Invalid --env '{item}'; expected KEY=VALUE.")
        parsed[key] = val
    return parsed


@click.command()
@click.option("--name", "-n", help="Name of the workflow (auto-generated if using --source-dir)")
@click.option("--source-dir", help="Path to source directory for quick-deploy")
@click.option("--entry-point", help="Entry point script file (e.g., 'my_script.py')")
@click.option("--region", help="AWS region for deployment")
@click.option("--execution-role-arn", help="Use existing IAM role ARN for workflow execution")
@click.option(
    "--ecr-repo", help="Custom ECR repository URI (e.g., 123456789012.dkr.ecr.us-east-1.amazonaws.com/my-repo)"
)
@click.option("--skip-entrypoint-validation", is_flag=True, help="Skip entry point validation (advanced users only)")
@click.option("--build-dir", help="Custom local directory in which deployment build files will be written")
@click.option("--overwrite-build-dir", is_flag=True, help="Overwrite existing build directory without prompting")
@click.option("--s3-bucket-name", help="Custom S3 bucket name for workflow exports")
@click.option("--s3-key-prefix", help="S3 key prefix for workflow export configuration")
@click.option("--skip-s3-creation", is_flag=True, help="Skip automatic S3 bucket creation")
@click.option(
    "--remote-build",
    is_flag=True,
    help="Build container image remotely using AWS CodeBuild (recommended for non-ARM64 machines)",
)
@click.option(
    "--network-mode",
    type=click.Choice([PUBLIC_NETWORK_MODE, VPC_NETWORK_MODE], case_sensitive=False),
    default=None,
    help="AgentCore runtime network mode. Omit to default a new runtime to PUBLIC and keep an existing "
    "runtime's current networking on redeploy; pass PUBLIC explicitly to force PUBLIC.",
)
@click.option("--subnet", "subnets", multiple=True, help="VPC subnet id (repeatable; required for VPC mode)")
@click.option(
    "--security-group",
    "security_groups",
    multiple=True,
    help="VPC security group id (repeatable; required for VPC mode)",
)
@click.option(
    "--env",
    "env",
    multiple=True,
    help="Runtime environment variable as KEY=VALUE (repeatable). Omit to keep an existing runtime's variables "
    "on redeploy; passing any --env replaces the whole set.",
)
@click.option(
    "--bundle-wheels",
    is_flag=True,
    help="Install the project's wheels/*.whl into the image (each must install on linux/arm64, Python 3.12)",
)
def deploy(
    name: str | None,
    source_dir: str | None,
    entry_point: str | None,
    region: str | None,
    execution_role_arn: str | None,
    ecr_repo: str | None,
    skip_entrypoint_validation: bool,
    build_dir: str | None,
    overwrite_build_dir: bool,
    s3_bucket_name: str | None,
    s3_key_prefix: str | None,
    skip_s3_creation: bool,
    remote_build: bool,
    network_mode: str | None,
    subnets: tuple[str, ...],
    security_groups: tuple[str, ...],
    env: tuple[str, ...],
    bundle_wheels: bool,
) -> None:
    """Deploy workflow to agentcore service."""
    # Initialize names the except ClientError handler reads, so a failure before they are
    # assigned (e.g. expired credentials raising from auto_detect_account_id) surfaces the
    # real error instead of UnboundLocalError.
    effective_region: str | None = None
    effective_account_id: str | None = None
    try:
        # Lazy-import heavy dependencies at call site
        import subprocess

        from boto3 import Session
        from botocore.exceptions import ClientError, NoCredentialsError

        from nova_act.cli.core.identity import auto_detect_account_id
        from nova_act.cli.core.region import get_default_region
        from nova_act.cli.workflow.workflow_deployer import WorkflowDeployer

        # Create session at command boundary
        session = Session()

        # Resolve region and account_id
        effective_region = region or get_default_region()
        effective_account_id = auto_detect_account_id(session=session, region=effective_region)

        # Use default entry_point if none provided
        effective_entry_point = entry_point or DEFAULT_ENTRY_POINT

        network_configuration = _build_network_configuration(
            network_mode=network_mode.upper() if network_mode else None,
            subnets=subnets,
            security_groups=security_groups,
        )
        environment_variables = _parse_env(env)

        # Deploy workflow using domain service
        deployer = WorkflowDeployer(
            session=session,
            execution_role_arn=execution_role_arn,
            region=effective_region,
            account_id=effective_account_id,
            workflow_name=name,
            source_dir=source_dir,
            entry_point=effective_entry_point,
            ecr_repo=ecr_repo,
            skip_entrypoint_validation=skip_entrypoint_validation,
            build_dir=build_dir,
            overwrite_build_dir=overwrite_build_dir,
            s3_bucket_name=s3_bucket_name,
            s3_key_prefix=s3_key_prefix,
            skip_s3_creation=skip_s3_creation,
            remote_build=remote_build,
            network_configuration=network_configuration,
            environment_variables=environment_variables or None,
            bundle_wheels=bundle_wheels,
        )
        workflow_info = deployer.deploy_workflow()

        # Display results
        _display_deployment_results(workflow_info=workflow_info, region=effective_region)

    except NoCredentialsError:
        handle_credential_error()

    except ClientError as e:
        handle_client_error(
            error=e,
            workflow_name=name or "unnamed",
            region=effective_region,
            account_id=effective_account_id,
            context="deployment",
        )

    except subprocess.CalledProcessError:
        _handle_docker_error(build_dir=build_dir)

    except (CodeBuildError, ConfigurationError, DeploymentError, ValidationError) as e:
        raise styled_error_exception(str(e))

    except (click.ClickException, click.Abort):
        # Usage errors and a declined prompt already carry their own message.
        raise

    except Exception as e:
        raise styled_error_exception(f"Unexpected error during deployment: {str(e)}") from e


def _display_deployment_results(workflow_info: WorkflowInfo, region: str) -> None:
    """Display deployment results with styling and next steps."""
    click.echo()
    click.echo()
    success("[OK] Deployment successful!")
    click.echo()
    click.echo(header("Deployment Details:"))
    click.echo(f"  {secondary('Name:')}       {value(workflow_info.name)}")

    agent_arn = workflow_info.deployments.agentcore.deployment_arn if workflow_info.deployments.agentcore else None
    click.echo(f"  {secondary('Agent ARN:')}  {value(agent_arn or 'Not available')}")
    click.echo(f"  {secondary('Region:')}     {value(region)}")

    if workflow_info.workflow_definition_arn:
        workflow_name = extract_workflow_definition_name_from_arn(workflow_info.workflow_definition_arn)
        workflow_console_url = build_nova_act_workflow_console_url(region, workflow_name)
        click.echo(f"  {secondary('Workflow Console:')} {value(workflow_console_url)}")

    if agent_arn:
        agent_id = extract_agent_id_from_arn(agent_arn=agent_arn)
        agent_console_url = build_bedrock_agentcore_console_url(region=region, agent_id=agent_id)
        click.echo(f"  {secondary('Agent Console:')}    {value(agent_console_url)}")

    click.echo()
    click.echo(header("Next Steps:"))
    empty_payload = '"{}"'
    click.echo(f"  {secondary('Run workflow:')}")
    click.echo(f"    {command(f'act workflow run --name {workflow_info.name} --payload {empty_payload}')}")
    click.echo(f"  {secondary('Run with logs:')}")
    click.echo(f"    {command(f'act workflow run --name {workflow_info.name} --payload {empty_payload} --tail-logs')}")
    click.echo()
