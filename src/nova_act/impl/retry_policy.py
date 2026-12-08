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
"""How long to wait before re-sending a failed step (per-step retry timing).

Private to the SDK. Pairs with ``classify_step_error`` in ``step_retry.py`` (which decides *whether* to
retry): this module decides *how long* to wait, from the ``RetryConfig`` policy. It is pure and has no
clock or I/O, so the dispatcher owns the actual sleeping.
"""

import random

from nova_act.types.retry import RetryConfig


def compute_retry_delay(config: RetryConfig, attempt: int, retry_after_seconds: float | None) -> float | None:
    """Return how long to wait before re-sending a step, or None to give up.

    Honors the server-requested Retry-After wait when enabled, giving up if it exceeds the configured maximum.
    Otherwise, uses exponential backoff capped by the ceiling, with floored jitter when enabled.

    Args:
        config: The active retry policy.
        attempt: The attempt that just failed, counting from 1.
        retry_after_seconds: The server-requested Retry-After wait from the verdict, if any.

    Returns:
        The delay in seconds, or None when the server-requested wait is longer than the policy will honor.
    """
    # The server-requested Retry-After wait is authoritative, so it takes precedence over our own backoff. But
    # we only honor it up to max_retry_after_seconds; a longer wait means "come back much later", so we give up
    # (None) rather than block the act.
    if config.honor_retry_after and retry_after_seconds is not None:
        if retry_after_seconds > config.max_retry_after_seconds:
            return None
        return retry_after_seconds

    # No server-requested wait: exponential backoff. It grows as initial * multiplier^(attempt-1) (from 1),
    # and min() clamps that geometric growth to the ceiling so it cannot run away as attempts increase.
    backoff = min(
        config.backoff_ceiling_seconds,
        config.initial_backoff_seconds * config.backoff_multiplier ** (attempt - 1),
    )
    # Floored jitter: pick a random point between this backoff and the next one (capped by the ceiling), so the
    # defaults give 6-12s, 12-24s, 24-48s. The floor keeps a retry out of the same crowded seconds that caused
    # the error; the random part keeps many throttled clients from retrying in lockstep.
    if config.jitter:
        return random.uniform(backoff, min(config.backoff_ceiling_seconds, backoff * config.backoff_multiplier))
    return backoff
