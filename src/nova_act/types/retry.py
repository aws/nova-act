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
"""Configuration for SDK-level retry behavior."""

import dataclasses


@dataclasses.dataclass(frozen=True)
class RetryConfig:
    """Controls how a failed attempt is retried.

    The defaults retry a failed step 3 times (4 attempts in all) with floored jitter: the first retry
    waits a random 6-12s, the second 12-24s, the third 24-48s. A server-requested ``Retry-After`` wait
    is honored instead, up to ``max_retry_after_seconds``. The waits are about one step long (call plus
    browser time, ~5.4s) or more, so a retry lands after the burst of traffic that caused the error rather
    than in the middle of it. Worst case, one step waits 84s in total.

    Attributes:
        attempts: Total attempts including the initial one. ``1`` disables retry.
        initial_backoff_seconds: Base wait before the first retry.
        backoff_multiplier: Factor the backoff grows by after each attempt.
        backoff_ceiling_seconds: Upper bound on any single wait.
        jitter: When ``True``, wait a random time between this retry's backoff and the next one's
            (floored jitter: never less than the backoff). When ``False``, wait exactly the backoff.
        honor_retry_after: Honor a server-provided ``Retry-After`` value.
        max_retry_after_seconds: Longest server-requested ``Retry-After`` wait to honor;
            if the server asks for more, the step gives up instead of waiting.
    """

    attempts: int = 4
    initial_backoff_seconds: float = 6.0
    backoff_multiplier: float = 2.0
    backoff_ceiling_seconds: float = 48.0
    jitter: bool = True
    honor_retry_after: bool = True
    max_retry_after_seconds: float = 60.0

    def __post_init__(self) -> None:
        if self.attempts < 1:
            raise ValueError(f"attempts must be >= 1, got {self.attempts}")
        if self.initial_backoff_seconds < 0:
            raise ValueError(f"initial_backoff_seconds must be >= 0, got {self.initial_backoff_seconds}")
        if self.backoff_multiplier < 1:
            raise ValueError(f"backoff_multiplier must be >= 1, got {self.backoff_multiplier}")
        if self.backoff_ceiling_seconds < 0:
            raise ValueError(f"backoff_ceiling_seconds must be >= 0, got {self.backoff_ceiling_seconds}")
        if self.max_retry_after_seconds < 0:
            raise ValueError(f"max_retry_after_seconds must be >= 0, got {self.max_retry_after_seconds}")
