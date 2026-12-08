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
from typing_extensions import Final

from nova_act.impl.backends.burst.backend import BurstBackend
from nova_act.impl.backends.sunburst.client import SunburstClient
from nova_act.impl.step_retry import StepRetryVerdict, classify_step_error, response_body_reason
from nova_act.types.act_errors import ActInternalServerError

DEFAULT_WORKFLOW_DEFN_NAME: Final[str] = "default"

# The API reports a failure in one of its own upstream dependencies as a 500 with this reason. It can stand for a
# throttle, a quota or an outage upstream that a re-send cannot fix quickly, so it is not retried. The backend maps
# upstream access-denied, conflict, quota-exceeded, throttling, internal-server and transport failures to this body.
_DEPENDENCY_FAILURE_REASON: Final[str] = "DEPENDENCY_EXCEPTION"


def classify_sunburst_step_error(error: Exception) -> StepRetryVerdict:
    """Classify a step error raised through the Sunburst error translator.

    Args:
        error: The exception raised by the step call.

    Returns:
        Never retry for a 500 whose body reason is a dependency failure; otherwise the shared-rule verdict.
    """
    if isinstance(error, ActInternalServerError) and response_body_reason(error) == _DEPENDENCY_FAILURE_REASON:
        return StepRetryVerdict(retryable=False, reason="never:dependency_exception")
    return classify_step_error(error)


class SunburstBackend(BurstBackend[SunburstClient]):
    def __init__(
        self,
        api_key: str,
    ) -> None:
        self._api_key = api_key

        self._client = SunburstClient(
            api_key,
        )
        super().__init__()

    def classify_step_error(self, error: Exception) -> StepRetryVerdict:
        return classify_sunburst_step_error(error)

    def get_auth_warning_message_for_backend(self, message: str) -> str:
        return self._client.get_auth_warning_message(message)

    def validate_auth(self) -> None:
        self._client.validate_api_key(self._api_key)
