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
"""Decide whether a failed InvokeActStep may be re-sent (per-step retry).

Private to the SDK. Each backend classifies its own step errors (``Backend.classify_step_error``); the rules here
are the ones shared by every backend that supports step retry.
"""

import dataclasses
import json
import math
from http import HTTPStatus

from nova_act.types.act_errors import (
    ActAPIError,
    ActClientError,
    ActDailyQuotaExceededError,
    ActInternalServerError,
    ActInvalidModelGenerationError,
    ActRateLimitExceededError,
    ActRequestThrottledError,
    ActServerError,
    ActServiceUnavailableError,
)

_UNAVAILABLE_STATUS_CODES = frozenset(
    {HTTPStatus.BAD_GATEWAY, HTTPStatus.SERVICE_UNAVAILABLE, HTTPStatus.GATEWAY_TIMEOUT}
)


@dataclasses.dataclass(frozen=True)
class StepRetryVerdict:
    """Outcome of classifying a step error.

    Attributes:
        retryable: Whether the step may be re-sent.
        reason: Telemetry label, e.g. "throttled" or "never:daily_quota".
        retry_after_seconds: Server Retry-After hint, only set on retryable verdicts. Finite and
            non-negative but not capped: the caller applies its own maximum.
    """

    retryable: bool
    reason: str
    retry_after_seconds: float | None = None


def classify_step_error(error: Exception) -> StepRetryVerdict:
    """Classify a step error with the rules shared by every backend that supports step retry.

    NEVER rules match by isinstance and run first, so every subclass is covered. RETRY rules match
    the exact class, so a future subclass defaults to never.

    Args:
        error: The exception raised by the step call.

    Returns:
        The verdict. It is pure: no config, no clock.
    """
    # Daily quota IS-A ActRateLimitExceededError, so it must be excluded before the RETRY list.
    if isinstance(error, ActDailyQuotaExceededError):
        return StepRetryVerdict(retryable=False, reason="never:daily_quota")
    # Includes token limit, invalid tool (schema), max step model calls and missing human input tool.
    if isinstance(error, ActInvalidModelGenerationError):
        return StepRetryVerdict(retryable=False, reason="never:invalid_model_generation")
    if not isinstance(error, ActAPIError):
        return StepRetryVerdict(retryable=False, reason="never:not_api_error")

    error_class = type(error)
    reason: str | None = None
    if error_class in (ActRequestThrottledError, ActRateLimitExceededError):
        reason = "throttled"
    elif error_class is ActServiceUnavailableError:
        reason = "service_unavailable"
    elif error_class is ActInternalServerError:
        reason = "internal_server_error"
    elif error_class is ActServerError and error.status_code in _UNAVAILABLE_STATUS_CODES:
        reason = "server_unavailable_status"
    elif error_class is ActClientError and error.status_code == HTTPStatus.TOO_MANY_REQUESTS:
        reason = "throttled_untyped"

    if reason is None:
        return StepRetryVerdict(retryable=False, reason=f"never:{error_class.__name__}")
    return StepRetryVerdict(retryable=True, reason=reason, retry_after_seconds=_retry_after_seconds(error))


def response_body_reason(error: ActAPIError) -> str | None:
    """Return the ``reason`` string from the error's JSON response body, if it has one.

    Args:
        error: An API error whose ``raw_response`` may hold the JSON error body.

    Returns:
        The body's ``reason`` string, or None when the body is missing, not a JSON object, or has no string reason.
    """
    if not error.raw_response:
        return None
    try:
        body = json.loads(error.raw_response)
    except json.JSONDecodeError:
        return None
    if not isinstance(body, dict):
        return None
    reason = body.get("reason")
    return reason if isinstance(reason, str) else None


def _retry_after_seconds(error: ActAPIError) -> float | None:
    # getattr: ActAPIError only gains retry_after_seconds with the Retry-After change, so this works with or without it.
    value = getattr(error, "retry_after_seconds", None)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)
