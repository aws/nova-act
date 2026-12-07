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
import os
import threading
from typing import Any

from bedrock_agentcore import BedrockAgentCoreApp


app = BedrockAgentCoreApp()

# Keep in sync with WORKFLOW_RUN_ID_ENV_VAR in nova_act.types.workflow.
_WORKFLOW_RUN_ID_ENV_VAR = "NOVA_ACT_WORKFLOW_RUN_ID"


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

    Used when the service starts a FLEX run. AgentCore caps a synchronous invoke at
    15 minutes, so a FLEX run cannot execute inline; the entrypoint starts this thread
    and returns at once. While the thread runs, the runtime reports itself busy (ping
    status HealthyBusy); an async task can run for up to 8 hours.
    """
    entry_point = os.environ.get("ENTRY_POINT", "main.py")
    workflow_run_id = str(payload["workflowRunId"])
    try:
        # Export the run id so @workflow resumes this run (created earlier with submit()) instead of creating
        # a new one; your entry point does not change.
        os.environ[_WORKFLOW_RUN_ID_ENV_VAR] = workflow_run_id
        _load_main(entry_point)(payload)
    finally:
        # A warm runtime process can serve later invokes in the same session; clear the run id so a
        # later ON_DEMAND invoke creates its own run instead of binding to this finished one.
        os.environ.pop(_WORKFLOW_RUN_ID_ENV_VAR, None)
        app.complete_async_task(task_id)




@app.entrypoint
def handler(payload: dict[str, Any]) -> Any:  # type: ignore
    """Main entrypoint for AgentCore Runtime."""
    # Extract and set environment variables from payload
    if "AC_HANDLER_ENV" in payload:
        env_vars = payload.pop("AC_HANDLER_ENV")
        if isinstance(env_vars, dict):
            os.environ.update(env_vars)

    # A workflowRunId in the payload means the service is starting a FLEX run that was created
    # earlier with submit(). Start the run on a background thread and return at once, so the
    # invoke stays under the 15 minute limit for synchronous calls. The run's final status is
    # recorded by the service, not returned by this call.
    if payload.get("workflowRunId"):
        task_id = app.add_async_task("nova_act_workflow")
        threading.Thread(target=_run_async, args=(payload, task_id), daemon=True).start()
        return {"status": "started", "asyncTaskId": task_id}

    # Default synchronous path (ON_DEMAND `act workflow run`): run to completion and return
    # main()'s result as the invoke response (for example, a submitted run's id).
    entry_point = os.environ.get("ENTRY_POINT", "main.py")
    return _load_main(entry_point)(payload)


if __name__ == "__main__":
    app.run()
