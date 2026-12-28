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
"""
AgentCore handler for Nova Act workflows.

This handler expects the following to be present in the deployment:
- A main workflow file specified by the entry_point parameter
- All required dependencies installed via requirements.txt
- Proper AWS credentials and permissions for the agent runtime
- The workflow function should accept a payload parameter and return results
"""

import importlib.util
import logging
import os
import threading
from typing import Any

from bedrock_agentcore import BedrockAgentCoreApp


_LOGGER = logging.getLogger(__name__)

app = BedrockAgentCoreApp()

# Environment variable that tells @workflow to resume an existing run instead of creating a new one.
_WORKFLOW_RUN_ID_ENV_VAR = "NOVA_ACT_WORKFLOW_RUN_ID"

# Payload-supplied environment (AC_HANDLER_ENV) may carry custom settings and secrets such as NOVA_ACT_API_KEY, but it
# must not choose what code runs or where credentials and traffic go. These keys are dropped (compared upper-cased).
_BLOCKED_ENV_KEYS = frozenset(
    {
        "ENTRY_POINT",  # which file the handler executes
        "NOVA_ACT_WORKFLOW_RUN_ID",  # owned by the handler: binds a resumed run
        "NOVA_ACT_BROWSER_ARGS",  # Chrome flags (proxy, extensions, debugging port)
        "NOVA_ACT_CHROME_CHANNEL",
        "CHROME_PATH",
        "PATH",
        "HOME",
        "TMPDIR",
        "BASH_ENV",
        "ENV",
        "PROMPT_COMMAND",  # shell startup/evaluation hooks inherited by subprocesses
        "IFS",
        "SHELLOPTS",
        "BASHOPTS",
        "BROWSER",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
        "GLIBC_TUNABLES",
        "LOCPATH",
        "NLSPATH",
        "GCONV_PATH",
        "HOSTALIASES",
        "RES_OPTIONS",
        "LOCALDOMAIN",
    }
)
_BLOCKED_ENV_PREFIXES = (
    "AWS_",
    "PYTHON",
    "LD_",
    "DYLD_",
    "NODE_",
    "PLAYWRIGHT_",
    "OPENSSL_",
    "MALLOC_",
    "BOTO_",
    "GRPC_",
    "XDG_",
)
_BLOCKED_ENV_SUFFIXES = ("_PROXY",)  # HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY, FTP_PROXY, ...
_BLOCKED_ENV_SUBSTRINGS = ("_ENDPOINT_URL",)


def _is_blocked_env_key(key: str) -> bool:
    upper_key = key.upper()
    return (
        upper_key in _BLOCKED_ENV_KEYS
        or upper_key.startswith(_BLOCKED_ENV_PREFIXES)
        or upper_key.endswith(_BLOCKED_ENV_SUFFIXES)
        or any(substring in upper_key for substring in _BLOCKED_ENV_SUBSTRINGS)
    )


def _apply_payload_env(env_vars: object) -> None:
    """Apply AC_HANDLER_ENV to os.environ, dropping blocked keys and malformed entries.

    Only key names are logged (escaped and truncated), never values.
    """
    if not isinstance(env_vars, dict):
        return
    dropped: list[str] = []
    for key, env_value in env_vars.items():
        if (
            not isinstance(key, str)
            or not isinstance(env_value, str)
            or not key
            or "=" in key
            or "\0" in key
            or "\0" in env_value
            or _is_blocked_env_key(key)
        ):
            dropped.append(repr(key)[:64])
            continue
        try:
            os.environ[key] = env_value
        except (ValueError, UnicodeEncodeError):  # e.g. lone surrogates cannot be encoded for the OS
            dropped.append(repr(key)[:64])
    if dropped:
        _LOGGER.warning("Ignored AC_HANDLER_ENV entries that are blocked or malformed: %s", ", ".join(dropped))


def _load_main(entry_point: str) -> Any:  # type: ignore
    """Load the workflow entry module and return its main() callable."""
    module_name = entry_point.replace(".py", "")

    spec = importlib.util.spec_from_file_location(module_name, entry_point)
    if spec is None:
        raise ImportError(f"Could not load spec for {entry_point}")

    module = importlib.util.module_from_spec(spec)
    if spec.loader is None:
        raise ImportError(f"No loader available for {entry_point}")

    spec.loader.exec_module(module)
    return module.main


def _run_async(payload: dict[str, Any], task_id: int) -> None:  # type: ignore
    """Run the workflow on a background thread and mark the async task complete.

    Used when the service starts a workflow run that already exists. AgentCore caps a
    synchronous invoke at 15 minutes, so a long run cannot execute inline; the entrypoint
    starts this thread and returns at once. While the thread runs, the runtime reports
    itself busy (ping status HealthyBusy); an async task can run for up to 8 hours on
    microVMs, or longer on Instances (up to the runtime's maxLifetime). These limits are
    not adjustable; see the AgentCore Runtime invocation limits:
    https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html
    """
    entry_point = os.environ.get("ENTRY_POINT", "main.py")
    workflow_run_id = str(payload["workflowRunId"])
    try:
        # Export the run id so @workflow resumes this existing run instead of creating a new one;
        # your entry point does not change.
        os.environ[_WORKFLOW_RUN_ID_ENV_VAR] = workflow_run_id
        _load_main(entry_point)(payload)
    finally:
        # A warm runtime process can serve later invokes in the same session; clear the run id so a
        # later synchronous invoke creates its own run instead of binding to this finished one.
        os.environ.pop(_WORKFLOW_RUN_ID_ENV_VAR, None)
        app.complete_async_task(task_id)




@app.entrypoint
def handler(payload: dict[str, Any]) -> Any:  # type: ignore
    """Main entrypoint for AgentCore Runtime."""
    # Extract and set environment variables from payload
    if "AC_HANDLER_ENV" in payload:
        _apply_payload_env(payload.pop("AC_HANDLER_ENV"))

    # A workflowRunId in the payload means the service is starting a workflow run that already
    # exists. Start the run on a background thread and return at once, so the
    # invoke stays under the 15 minute limit for synchronous calls. The run's final status is
    # recorded by the service, not returned by this call.
    if payload.get("workflowRunId"):
        task_id = app.add_async_task("nova_act_workflow")
        threading.Thread(target=_run_async, args=(payload, task_id), daemon=True).start()
        return {"status": "started", "asyncTaskId": task_id}

    # Default synchronous path (`act workflow run`): run to completion and return
    # main()'s result as the invoke response.
    entry_point = os.environ.get("ENTRY_POINT", "main.py")
    return _load_main(entry_point)(payload)


if __name__ == "__main__":
    app.run()
