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
"""AgentCore client for workflow operations."""

import json
import logging
import re
import uuid

from boto3 import Session
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from nova_act.cli.core.clients.agentcore.constants import (
    AGENT_NAME_PREFIX,
    ALREADY_EXISTS_ERROR,
    BEDROCK_AGENT_CONTROL_SERVICE,
    BEDROCK_AGENT_DATA_SERVICE,
    CONFLICT_ERROR,
    DEFAULT_ENDPOINT_NAME,
    DEFAULT_READ_TIMEOUT,
    LOG_GROUP_PREFIX,
    MAX_AGENT_NAME_LENGTH,
    OTEL_LOG_SUFFIX,
    PUBLIC_NETWORK_MODE,
)
from nova_act.cli.core.clients.agentcore.response_parser import (
    parse_invoke_response,
)
from nova_act.cli.core.clients.agentcore.types import (
    AgentRuntimeArtifact,
    AgentRuntimeConfig,
    AgentRuntimeSummary,
    ContainerConfiguration,
    CreateAgentRuntimeRequest,
    CreateAgentRuntimeResponse,
    GetAgentRuntimeResponse,
    InvokeAgentRuntimeRequest,
    InvokeAgentRuntimeResponse,
    ListAgentRuntimesRequest,
    ListAgentRuntimesResponse,
    UpdateAgentRuntimeRequest,
    UpdateAgentRuntimeResponse,
)
from nova_act.cli.core.exceptions import (
    DeploymentError,
    ValidationError,
)
from nova_act.cli.workflow.utils.arn import extract_agent_id_from_arn

logger = logging.getLogger(__name__)


class AgentCoreClient:
    """Client for AgentCore service operations."""

    def __init__(self, session: Session | None, region: str, timeout: int = DEFAULT_READ_TIMEOUT):
        self.region = region
        self.session = session or Session()
        config = Config(read_timeout=timeout, retries={"max_attempts": 1})
        self.control_client = self.session.client(BEDROCK_AGENT_CONTROL_SERVICE, region_name=region, config=config)  # type: ignore[call-overload]
        self.data_client = self.session.client(BEDROCK_AGENT_DATA_SERVICE, region_name=region, config=config)  # type: ignore[call-overload]

    def invoke_agent_runtime(self, agent_arn: str, payload: str) -> str:
        """Execute workflow on AgentCore Runtime."""
        self._validate_json_payload(payload)
        session_id = str(uuid.uuid4())
        logger.info(f"Invoking {agent_arn}...")

        response = self._invoke_agent_runtime(agent_arn=agent_arn, session_id=session_id, payload=payload)
        # Parse the boto response itself (contentType + streaming body), not the wrapper model around it, so
        # the workflow's return value is printed instead of the whole response.
        parsed_response = parse_invoke_response(response.response)
        return parsed_response["response"]

    def _invoke_agent_runtime(self, agent_arn: str, session_id: str, payload: str) -> InvokeAgentRuntimeResponse:
        """Invoke agent runtime with given parameters."""
        request = InvokeAgentRuntimeRequest(agentRuntimeArn=agent_arn, runtimeSessionId=session_id, payload=payload)
        response = self.data_client.invoke_agent_runtime(**request.model_dump())
        return InvokeAgentRuntimeResponse(response=response)

    def update_agent_runtime(self, agent_id: str, config: AgentRuntimeConfig) -> str:
        """Update existing AgentCore Runtime."""
        request = self._build_update_request(agent_id=agent_id, config=config)
        response = self.control_client.update_agent_runtime(**request.model_dump())
        typed_response = UpdateAgentRuntimeResponse(**response)
        return typed_response.agentRuntimeArn

    def _build_update_request(self, agent_id: str, config: AgentRuntimeConfig) -> UpdateAgentRuntimeRequest:
        """Build request parameters for update operation."""
        artifact = AgentRuntimeArtifact(
            containerConfiguration=ContainerConfiguration(containerUri=config.container_uri)
        )
        return UpdateAgentRuntimeRequest(
            agentRuntimeId=agent_id,
            agentRuntimeArtifact=artifact,
            roleArn=config.role_arn,
            networkConfiguration=config.network_configuration or {"networkMode": PUBLIC_NETWORK_MODE},
            environmentVariables=config.environment_variables or {},
        )

    def _sanitize_name(self, name: str) -> str:
        """Sanitize name to match AWS AgentCore requirements: [a-zA-Z][a-zA-Z0-9_]{0,47}."""
        original_name = name

        # Ensure starts with letter
        if not name[0].isalpha():
            name = AGENT_NAME_PREFIX + name

        # Replace invalid characters with underscores
        sanitized = re.sub(pattern=r"[^a-zA-Z0-9_]", repl="_", string=name)

        # Truncate to maximum length
        if len(sanitized) > MAX_AGENT_NAME_LENGTH:
            sanitized = sanitized[:MAX_AGENT_NAME_LENGTH]

        if sanitized != original_name:
            logger.warning(f"Agent name sanitized for AgentCore: '{original_name}' -> '{sanitized}'")

        return sanitized

    def _create_new_agent_runtime(self, sanitized_name: str, config: AgentRuntimeConfig) -> str:
        """Create new agent runtime."""
        request = self._build_create_request(sanitized_name=sanitized_name, config=config)
        response = self.control_client.create_agent_runtime(**request.model_dump())
        typed_response = CreateAgentRuntimeResponse(**response)
        return typed_response.agentRuntimeArn

    def _build_create_request(self, sanitized_name: str, config: AgentRuntimeConfig) -> CreateAgentRuntimeRequest:
        """Build request parameters for create operation."""
        artifact = AgentRuntimeArtifact(
            containerConfiguration=ContainerConfiguration(containerUri=config.container_uri)
        )
        return CreateAgentRuntimeRequest(
            agentRuntimeName=sanitized_name,
            agentRuntimeArtifact=artifact,
            roleArn=config.role_arn,
            networkConfiguration=config.network_configuration or {"networkMode": PUBLIC_NETWORK_MODE},
            environmentVariables=config.environment_variables or {},
            tags=config.tags,
        )

    def create_agent_runtime(self, name: str, config: AgentRuntimeConfig) -> str:
        """Create or update AgentCore Runtime."""
        self._validate_runtime_config(config)
        sanitized_name = self._sanitize_name(name)

        try:
            logger.info(f"Creating agent runtime: {sanitized_name}")
            return self._create_new_agent_runtime(sanitized_name=sanitized_name, config=config)
        except ClientError as e:
            return self._handle_create_conflict(error=e, sanitized_name=sanitized_name, config=config)

    def _validate_runtime_config(self, config: AgentRuntimeConfig) -> None:
        """Validate runtime configuration before creation."""
        if not config.role_arn:
            raise DeploymentError(f"No role ARN provided for region {self.region}")

    def _handle_create_conflict(self, error: ClientError, sanitized_name: str, config: AgentRuntimeConfig) -> str:
        """Handle conflict when creating agent runtime."""
        if self._is_already_exists_error(error):
            return self._update_existing_runtime(sanitized_name=sanitized_name, config=config)
        raise DeploymentError(f"Failed to create agent runtime: {str(error)}") from error

    def _is_already_exists_error(self, error: ClientError) -> bool:
        """Check if error indicates resource already exists."""
        error_code = error.response.get("Error", {}).get("Code", "")
        return ALREADY_EXISTS_ERROR in error_code or CONFLICT_ERROR in error_code

    def _update_existing_runtime(self, sanitized_name: str, config: AgentRuntimeConfig) -> str:
        """Update existing runtime and return its ARN."""
        logger.info(f"Agent runtime exists, updating: {sanitized_name}")
        existing_runtime = self._find_existing_runtime(agent_name=sanitized_name)
        effective_config = self._preserve_existing_config_on_update(
            agent_id=existing_runtime.agentRuntimeId, config=config
        )
        self.update_agent_runtime(agent_id=existing_runtime.agentRuntimeId, config=effective_config)
        return existing_runtime.agentRuntimeArn

    def preflight_redeploy(
        self,
        name: str,
        network_configuration: dict[str, object] | None,
        environment_variables: dict[str, str] | None,
    ) -> None:
        """Before the image build, check that a redeploy can read the existing runtime it must preserve.

        A redeploy that omits --network-mode or --env keeps the runtime's current network configuration and
        environment variables, which needs bedrock-agentcore:GetAgentRuntime. Checking here fails a missing
        permission in seconds instead of after the full image build and push. A first deploy (no runtime
        with this name yet), or a redeploy that passes both, needs no read.
        """
        if network_configuration is not None and environment_variables is not None:
            return
        existing_runtime = self._find_runtime_or_none(agent_name=self._sanitize_name(name))
        if existing_runtime is None:
            return
        self._read_existing_runtime(agent_id=existing_runtime.agentRuntimeId)

    def _preserve_existing_config_on_update(self, agent_id: str, config: AgentRuntimeConfig) -> AgentRuntimeConfig:
        """Keep the runtime's current network configuration and environment variables on redeploy when the
        caller did not pass them. UpdateAgentRuntime replaces the whole config, so without this a redeploy
        that omits --network-mode would move a VPC runtime back to PUBLIC, and one that omits --env would
        clear its environment variables. A value the caller passed always wins.
        """
        if config.network_configuration is not None and config.environment_variables is not None:
            return config
        existing = self._read_existing_runtime(agent_id=agent_id)
        update: dict[str, object] = {}
        if config.network_configuration is None and existing.networkConfiguration is not None:
            logger.info("No network mode passed on redeploy; preserving the runtime's existing network configuration.")
            update["network_configuration"] = self._updatable_network_configuration(existing.networkConfiguration)
        if config.environment_variables is None:
            logger.info("No --env passed on redeploy; preserving the runtime's existing environment variables.")
            update["environment_variables"] = existing.environmentVariables or {}
        return config.model_copy(update=update)

    @staticmethod
    def _updatable_network_configuration(network: dict[str, object]) -> dict[str, object]:
        """Keep only the fields a caller sets: networkMode plus, for VPC, subnets and securityGroups.

        GetAgentRuntime also returns service-managed fields (for example requireServiceS3Endpoint), which
        UpdateAgentRuntime rejects with a ValidationException ("Agents created after 2026-06-11T00:00:00Z
        cannot modify requireServiceS3Endpoint"), so they must not be sent back.
        """
        updatable: dict[str, object] = {"networkMode": network.get("networkMode")}
        mode_config = network.get("networkModeConfig")
        if isinstance(mode_config, dict):
            updatable["networkModeConfig"] = {
                key: mode_config[key] for key in ("subnets", "securityGroups") if key in mode_config
            }
        return updatable

    def _read_existing_runtime(self, agent_id: str) -> GetAgentRuntimeResponse:
        """Read the runtime's current configuration so a redeploy can keep what the caller did not pass. Fails
        closed: rather than silently falling back to PUBLIC networking or an empty environment, it raises so
        the caller can grant the permission or pass --network-mode and --env explicitly.
        """
        try:
            response = self.control_client.get_agent_runtime(agentRuntimeId=agent_id)
        except (ClientError, BotoCoreError) as error:
            raise DeploymentError(
                f"Could not read the existing runtime's configuration ({error}). Grant "
                "bedrock-agentcore:GetAgentRuntime, or pass --network-mode and --env explicitly to set them."
            ) from error
        return GetAgentRuntimeResponse(**response)

    def _find_runtime_or_none(self, agent_name: str) -> AgentRuntimeSummary | None:
        """Find an existing runtime by name; None when there is none."""
        next_token = None
        while True:
            response = self._list_agent_runtimes_page(next_token=next_token)
            runtime_match = self._search_runtime_in_page(response=response, agent_name=agent_name)
            if runtime_match:
                return runtime_match
            next_token = response.nextToken
            if not next_token:
                return None

    def _find_existing_runtime(self, agent_name: str) -> AgentRuntimeSummary:
        """Find existing runtime by name with pagination support."""
        runtime_match = self._find_runtime_or_none(agent_name=agent_name)
        if runtime_match is None:
            raise DeploymentError(f"Could not find existing runtime: {agent_name}")
        return runtime_match

    def _list_agent_runtimes_page(self, next_token: str | None) -> ListAgentRuntimesResponse:
        """List agent runtimes for a single page."""
        request = ListAgentRuntimesRequest(nextToken=next_token)
        response = self.control_client.list_agent_runtimes(**request.model_dump(exclude_none=True))
        return ListAgentRuntimesResponse(**response)

    def _search_runtime_in_page(
        self, response: ListAgentRuntimesResponse, agent_name: str
    ) -> AgentRuntimeSummary | None:
        """Search for runtime in a single page response."""
        for runtime in response.agentRuntimes:
            if runtime.agentRuntimeName == agent_name:
                return runtime
        return None

    def _validate_json_payload(self, payload: str) -> None:
        """Validate JSON payload format."""
        try:
            json.loads(payload)
        except json.JSONDecodeError as e:
            raise ValidationError(f"Invalid JSON payload: {e}") from e

    def delete_agent_runtime(self, agent_runtime_arn: str) -> None:
        """Delete an AgentCore Runtime by ARN."""
        agent_id = extract_agent_id_from_arn(agent_runtime_arn)
        try:
            self.control_client.delete_agent_runtime(agentRuntimeId=agent_id)
            logger.info(f"Deleted agent runtime: {agent_id}")
        except ClientError as e:
            raise DeploymentError(f"Failed to delete agent runtime: {str(e)}") from e

    def get_runtime_log_group(self, agent_arn: str) -> str:
        """Get CloudWatch runtime log group path for an agent."""
        agent_id = extract_agent_id_from_arn(agent_arn)
        return f"{LOG_GROUP_PREFIX}{agent_id}-{DEFAULT_ENDPOINT_NAME}"

    def get_otel_log_group(self, agent_arn: str) -> str:
        """Get CloudWatch OTEL log group path for an agent."""
        agent_id = extract_agent_id_from_arn(agent_arn)
        return f"{LOG_GROUP_PREFIX}{agent_id}-{DEFAULT_ENDPOINT_NAME}{OTEL_LOG_SUFFIX}"

    def get_agent_log_groups(self, agent_arn: str) -> tuple[str, str]:
        """Get CloudWatch log group paths for an agent."""
        return self.get_runtime_log_group(agent_arn), self.get_otel_log_group(agent_arn)
