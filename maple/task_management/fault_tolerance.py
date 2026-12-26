# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
# MAPLE - Multi Agent Protocol Language Engine

import heapq
import logging
import math
import random
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from ..core.result import Result
from ..discovery.registry import AgentInfo
from ..error.circuit_breaker import CircuitBreaker, CircuitState
from .scheduler import TaskScheduler
from .task_queue import Task, TaskQueue, TaskStatus

_MAX_PENDING_RETRIES = 1024
_BREAKER_POLL_SECONDS = 10.0
_logger = logging.getLogger(__name__)


class RetryStrategy(Enum):
    """Retry strategies for failed tasks."""

    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    FIXED_INTERVAL = "fixed_interval"
    IMMEDIATE = "immediate"
    ADAPTIVE = "adaptive"


class FailureType(Enum):
    """Types of failures that can occur during task execution."""

    AGENT_FAILURE = "agent_failure"
    TIMEOUT = "timeout"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    VALIDATION_ERROR = "validation_error"
    NETWORK_ERROR = "network_error"
    DEPENDENCY_FAILURE = "dependency_failure"
    UNKNOWN_ERROR = "unknown_error"


@dataclass
class FaultTolerancePolicy:
    """Configuration for fault tolerance behavior."""

    max_retries: int = 3
    retry_strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    base_delay: float = 1.0  # seconds
    max_delay: float = 300.0  # 5 minutes max delay
    jitter: bool = True  # Add random jitter to delays
    failover_enabled: bool = True
    circuit_breaker_enabled: bool = True
    circuit_breaker_threshold: int = 5  # failures before opening
    circuit_breaker_timeout: float = 60.0  # seconds


@dataclass
class FailureRecord:
    """Record of a task failure."""

    task_id: str
    agent_id: str
    failure_type: FailureType
    error_message: str
    timestamp: float = field(default_factory=time.time)
    retry_attempt: int = 0
    recovery_action: Optional[str] = None


class CircuitBreakerState:
    """Wrapper around shared CircuitBreaker for backwards compatibility."""

    def __init__(
        self, agent_id: str, threshold: int = 5, timeout: float = 60.0
    ) -> None:
        self.agent_id = agent_id
        self._cb: CircuitBreaker[Any, Any] = CircuitBreaker(
            failure_threshold=threshold, reset_timeout=timeout
        )

    @property
    def failure_count(self) -> int:
        return self._cb.failure_count

    @property
    def last_failure_time(self) -> float:
        return self._cb.last_failure_time

    @property
    def state(self) -> str:
        return self._cb.state.value.lower()

    @state.setter
    def state(self, value: str) -> None:
        try:
            self._cb.state = CircuitState[value.upper()]
        except KeyError as exc:
            raise ValueError(f"Unknown circuit breaker state: {value}") from exc

    @property
    def next_attempt_time(self) -> float:
        """Wall-clock instant the window is expected to end.

        A readable record only. Comparing it against ``time.time()`` reproduces
        the NTP sensitivity the breaker no longer has, so decisions use
        ``reset_window_elapsed`` instead (ADR-163).
        """
        return self._cb.last_failure_time + self._cb.reset_timeout

    @property
    def reset_window_elapsed(self) -> bool:
        """Whether the reset window has passed, measured monotonically."""
        return self._cb.reset_window_elapsed()


class FaultTolerantExecutor:
    """Thread-safe failure admission with one lazy retry worker.

    At most 1024 retries may be pending, including an active requeue.
    Stop cancels waiting retries. Already running external calls must
    cooperate with shutdown. Configure the policy before concurrent use.
    """

    def __init__(
        self,
        task_queue: TaskQueue,
        scheduler: TaskScheduler,
        policy: Optional[FaultTolerancePolicy] = None,
    ) -> None:
        self.task_queue = task_queue
        self.scheduler = scheduler
        self.policy = policy or FaultTolerancePolicy()

        # Failure tracking
        self.failure_history: Dict[str, List[FailureRecord]] = {}
        self.agent_circuit_breakers: Dict[str, CircuitBreakerState] = {}
        self.task_retry_counts: Dict[str, int] = {}

        # Recovery strategies
        self.recovery_handlers: Dict[
            FailureType, Callable[[Task, FailureRecord], bool]
        ] = {}
        self.failure_callbacks: List[Callable[[FailureRecord], None]] = []

        # Threading
        self._lock = threading.RLock()
        self._executor_thread: Optional[threading.Thread] = None
        self._running = False
        # The condition shares the lock guarding admission and lifecycle.
        self._changed = threading.Condition(self._lock)
        self._stopped = threading.Event()
        self._handling: Dict[str, threading.Event] = {}
        self._pending: Set[str] = set()
        self._delays: List[Tuple[float, int, str]] = []

        # Statistics
        self._total_failures = 0
        self._successful_recoveries = 0
        self._failed_recoveries = 0

        # Initialize default recovery handlers
        self._initialize_default_handlers()

    def start_executor(self) -> None:
        """Start the fault-tolerant executor."""
        with self._changed:
            self._ensure_worker()
            if self._stopped.is_set():
                self._stopped = threading.Event()
            self._running = True
            self._changed.notify()

    def _ensure_worker(self) -> None:
        """Called under the condition, including for use before explicit start."""
        if self._executor_thread is None:
            worker = threading.Thread(target=self._executor_loop, daemon=True)
            worker.start()
            self._executor_thread = worker

    def stop_executor(self) -> None:
        """Cancel pending retries and wait up to five seconds for active work."""
        with self._changed:
            self._running = False
            self._stopped.set()
            for _, _, key in self._delays:
                self._pending.remove(key)
            self._delays.clear()
            worker = self._executor_thread
            self._changed.notify()

        if worker and worker is not threading.current_thread():
            worker.join(timeout=5.0)

    def handle_task_failure(
        self, task_id: str, agent_id: str, failure_type: FailureType, error_message: str
    ) -> Result[str, str]:
        """Handle a task failure with appropriate recovery strategy."""

        if (
            type(self.policy.max_retries) is not int
            or self.policy.max_retries < 0
            or any(
                type(value) not in (int, float)
                or not 0 <= value <= threading.TIMEOUT_MAX
                for value in (self.policy.base_delay, self.policy.max_delay)
            )
        ):
            return Result.err("Invalid retry policy")
        with self._lock:
            if self._stopped.is_set():
                return Result.err("Executor stopped")
            if task_id in self._handling or task_id in self._pending:
                return Result.err("Task recovery already pending")
            stopped = self._stopped
            self._handling[task_id] = stopped
        try:
            return self._recover(
                task_id, agent_id, failure_type, error_message, stopped
            )
        finally:
            with self._lock:
                del self._handling[task_id]

    def _recover(
        self,
        task_id: str,
        agent_id: str,
        failure_type: FailureType,
        error_message: str,
        stopped: threading.Event,
    ) -> Result[str, str]:
        # Get task details
        task_result = self.task_queue.get_task(task_id)
        if task_result.is_err():
            return Result.err(task_result.unwrap_err())

        task = task_result.unwrap()

        # Create failure record
        failure_record = FailureRecord(
            task_id=task_id,
            agent_id=agent_id,
            failure_type=failure_type,
            error_message=error_message,
        )

        # Record the failure
        if stopped.is_set():
            return Result.err("Executor stopped")
        self._record_failure(failure_record)
        if stopped.is_set():
            return Result.err("Executor stopped")

        # Update circuit breaker state
        if self.policy.circuit_breaker_enabled:
            self._update_circuit_breaker(agent_id)

        # Determine recovery strategy
        recovery_result = self._attempt_recovery(task, failure_record)

        if stopped.is_set():
            return Result.err("Executor stopped")

        # Update task status based on recovery result
        if recovery_result.is_ok():
            recovery_action = recovery_result.unwrap()
            failure_record.recovery_action = recovery_action

            if recovery_action in ["retry", "failover"]:
                return Result.ok(recovery_action)
            elif recovery_action == "abandon":
                self.task_queue.update_task_status(
                    task_id, TaskStatus.FAILED, error=error_message
                )
                return Result.ok("abandoned")
        else:
            self.task_queue.update_task_status(
                task_id, TaskStatus.FAILED, error=error_message
            )
            return Result.err(f"Recovery failed: {recovery_result.unwrap_err()}")

        return Result.ok("handled")

    def _record_failure(self, failure_record: FailureRecord) -> None:
        """Record a failure for analysis and tracking."""

        with self._lock:
            # Add to failure history
            if failure_record.task_id not in self.failure_history:
                self.failure_history[failure_record.task_id] = []

            self.failure_history[failure_record.task_id].append(failure_record)

            failure_record.retry_attempt = self.task_retry_counts.get(
                failure_record.task_id, 0
            )
            # Update retry count
            self.task_retry_counts[failure_record.task_id] = (
                failure_record.retry_attempt + 1
            )

            # Update statistics
            self._total_failures += 1

            callbacks = tuple(self.failure_callbacks)

        for callback in callbacks:
            try:
                callback(failure_record)
            except Exception:
                _logger.warning("Task failure callback raised")

    def _attempt_recovery(
        self, task: Task, failure_record: FailureRecord
    ) -> Result[str, str]:
        """Attempt to recover from a task failure."""
        with self._lock:
            if not self._should_retry(task, failure_record):
                return Result.ok("abandon")
            handler = self.recovery_handlers.get(failure_record.failure_type)
            stopped = self._handling[task.task_id]

        if handler is not None:
            try:
                recovered = handler(task, failure_record)
            except Exception:
                return Result.err("Recovery handler failed")
            with self._lock:
                if stopped.is_set():
                    return Result.err("Executor stopped")
                if recovered:
                    self._successful_recoveries += 1
                    return Result.ok("custom_recovery")
                self._failed_recoveries += 1

        # Default recovery strategies
        if failure_record.failure_type == FailureType.AGENT_FAILURE:
            return self._handle_agent_failure(task, failure_record)
        elif failure_record.failure_type == FailureType.TIMEOUT:
            return self._handle_timeout(task, failure_record)
        elif failure_record.failure_type == FailureType.RESOURCE_EXHAUSTION:
            return self._handle_resource_exhaustion(task, failure_record)
        elif failure_record.failure_type == FailureType.NETWORK_ERROR:
            return self._handle_network_error(task, failure_record)
        else:
            return self._handle_generic_failure(task, failure_record)

    def _should_retry(self, task: Task, failure_record: FailureRecord) -> bool:
        """Determine if a task should be retried."""

        # Check maximum retries
        current_retries = self.task_retry_counts.get(task.task_id, 0)
        if current_retries >= min(task.max_retries, self.policy.max_retries):
            return False

        # Check circuit breaker
        if self.policy.circuit_breaker_enabled:
            cb_state = self.agent_circuit_breakers.get(failure_record.agent_id)
            if cb_state and cb_state.state == "open":
                return False

        # Some failures shouldn't be retried
        if failure_record.failure_type in [FailureType.VALIDATION_ERROR]:
            return False

        return True

    def _handle_agent_failure(
        self, task: Task, failure_record: FailureRecord
    ) -> Result[str, str]:
        """Handle agent failure with failover."""

        if self.policy.failover_enabled:
            # Try to failover to another agent
            failover_result = self._failover_task(task, failure_record.agent_id)
            if failover_result.is_ok():
                return Result.ok("failover")

        # Fallback to retry with delay
        return self._schedule_retry(task, failure_record)

    def _handle_timeout(
        self, task: Task, failure_record: FailureRecord
    ) -> Result[str, str]:
        """Handle timeout by extending deadline or retrying."""

        # For timeouts, we might want to extend the timeout or retry immediately
        if failure_record.retry_attempt < 2:  # First couple of retries
            # Extend timeout by 50%
            task.timeout_seconds = int(task.timeout_seconds * 1.5)
            return self._schedule_retry(task, failure_record)
        else:
            # Try failover after multiple timeouts
            if self.policy.failover_enabled:
                failover_result = self._failover_task(task, failure_record.agent_id)
                if failover_result.is_ok():
                    return Result.ok("failover")

            return self._schedule_retry(task, failure_record)

    def _handle_resource_exhaustion(
        self, task: Task, failure_record: FailureRecord
    ) -> Result[str, str]:
        """Handle resource exhaustion by waiting or failing over."""

        # Wait longer for resource exhaustion
        delay = self._calculate_retry_delay(failure_record.retry_attempt) * 2

        return self._schedule_retry(task, failure_record, delay)

    def _handle_network_error(
        self, task: Task, failure_record: FailureRecord
    ) -> Result[str, str]:
        """Handle network errors with immediate or short delay retry."""

        if failure_record.retry_attempt < 3:
            # Quick retry for network errors
            delay = min(self._calculate_retry_delay(failure_record.retry_attempt), 30)
            return self._schedule_retry(task, failure_record, delay)
        else:
            # Try failover after multiple network errors
            if self.policy.failover_enabled:
                failover_result = self._failover_task(task, failure_record.agent_id)
                if failover_result.is_ok():
                    return Result.ok("failover")

        return Result.ok("abandon")

    def _handle_generic_failure(
        self, task: Task, failure_record: FailureRecord
    ) -> Result[str, str]:
        """Handle generic failures with standard retry logic."""

        return self._schedule_retry(task, failure_record)

    def _schedule_retry(
        self,
        task: Task,
        failure_record: FailureRecord,
        delay_override: Optional[float] = None,
    ) -> Result[str, str]:
        """Schedule a task for retry with appropriate delay."""

        if delay_override is not None:
            delay = delay_override
        else:
            delay = self._calculate_retry_delay(failure_record.retry_attempt)

        if not math.isfinite(delay) or delay < 0:
            return Result.err("Invalid retry delay")
        with self._changed:
            if self._handling.get(task.task_id, self._stopped).is_set():
                return Result.err("Executor stopped")
            if task.task_id in self._pending:
                return Result.err("Task recovery already pending")
            if len(self._pending) >= _MAX_PENDING_RETRIES:
                return Result.err("Retry queue full")
            try:
                self._ensure_worker()
            except RuntimeError:
                return Result.err("Retry worker unavailable")
            self._pending.add(task.task_id)
            due = time.perf_counter() + min(delay, self.policy.max_delay)
            heapq.heappush(self._delays, (due, self._total_failures, task.task_id))
            self._changed.notify()
        return Result.ok("retry")

    def _calculate_retry_delay(self, attempt: int) -> float:
        """Calculate delay for retry based on strategy."""

        if self.policy.retry_strategy == RetryStrategy.IMMEDIATE:
            base_delay = 0.0
        elif self.policy.retry_strategy == RetryStrategy.FIXED_INTERVAL:
            base_delay = self.policy.base_delay
        elif self.policy.retry_strategy == RetryStrategy.LINEAR_BACKOFF:
            base_delay = self.policy.base_delay * (attempt + 1)
        elif self.policy.retry_strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            base_delay = self._exponential_delay(attempt)
        elif self.policy.retry_strategy == RetryStrategy.ADAPTIVE:
            # Adaptive strategy considers recent failure rates
            base_delay = self._calculate_adaptive_delay(attempt)
        else:
            base_delay = self.policy.base_delay

        # Apply maximum delay limit
        delay = min(base_delay, self.policy.max_delay)

        # Add jitter if enabled
        if self.policy.jitter and delay > 0:
            jitter_amount = delay * 0.1  # 10% jitter
            jitter = random.uniform(-jitter_amount, jitter_amount)
            delay = max(0, delay + jitter)

        return min(delay, self.policy.max_delay)

    def _exponential_delay(self, attempt: int) -> float:
        # Avoid constructing an unbounded integer power before applying the cap.
        try:
            return math.ldexp(self.policy.base_delay, attempt)
        except OverflowError:
            return math.inf

    def _calculate_adaptive_delay(self, attempt: int) -> float:
        """Calculate adaptive delay based on system load and failure patterns."""

        # Base exponential backoff
        base_delay = self._exponential_delay(attempt)

        # Adjust based on current system load
        with self._lock:
            total_active_tasks = len(self.scheduler.agent_assignments)
            if total_active_tasks > 50:  # High load
                base_delay *= 1.5
            elif total_active_tasks < 10:  # Low load
                base_delay *= 0.5

        # Adjust based on recent failure rate
        recent_failures = self._get_recent_failure_rate()
        if recent_failures > 0.3:  # High failure rate
            base_delay *= 2.0
        elif recent_failures < 0.1:  # Low failure rate
            base_delay *= 0.8

        return float(base_delay)

    def _get_recent_failure_rate(self) -> float:
        """Calculate recent failure rate for adaptive strategies."""

        with self._lock:
            if self._total_failures == 0:
                return 0.0

            total_attempts = self._successful_recoveries + self._failed_recoveries
            if total_attempts == 0:
                return 0.0

            return self._failed_recoveries / total_attempts

    def _failover_task(self, task: Task, failed_agent_id: str) -> Result[str, str]:
        """Attempt to failover a task to another agent."""

        # Find alternative agents that can handle this task
        agents = self.scheduler.agent_registry.list_agents(status="online")
        alternative_agents = [
            agent
            for agent in agents
            if agent.agent_id != failed_agent_id
            and self._can_agent_handle_task(agent, task)
        ]

        if not alternative_agents:
            return Result.err("No alternative agents available")

        # Check circuit breakers for alternative agents
        if self.policy.circuit_breaker_enabled:
            available_agents = []
            for agent in alternative_agents:
                cb_state = self.agent_circuit_breakers.get(agent.agent_id)
                if not cb_state or cb_state.state != "open":
                    available_agents.append(agent)

            if not available_agents:
                return Result.err("All alternative agents have open circuit breakers")

            alternative_agents = available_agents

        # Select best alternative (least loaded)
        best_agent = min(
            alternative_agents, key=lambda a: self.scheduler.get_agent_load(a.agent_id)
        )

        # Agent discovery and load checks may outlive stop and restart.
        with self._lock:
            if self._handling.get(task.task_id, self._stopped).is_set():
                return Result.err("Executor stopped")

        assign_result = self.scheduler._assign_task_to_agent(task, best_agent.agent_id)

        if assign_result.is_ok():
            return Result.ok(best_agent.agent_id)
        else:
            return Result.err(
                "Failed to assign task to alternative agent: "
                f"{assign_result.unwrap_err()}"
            )

    def _can_agent_handle_task(self, agent: AgentInfo, task: Task) -> bool:
        """Check if an agent can handle a specific task."""

        if not task.requirements:
            return True

        for requirement in task.requirements:
            if requirement not in agent.capabilities:
                return False

        return True

    def _update_circuit_breaker(self, agent_id: str) -> None:
        """Update circuit breaker state for an agent."""

        with self._lock:
            if agent_id not in self.agent_circuit_breakers:
                self.agent_circuit_breakers[agent_id] = CircuitBreakerState(
                    agent_id=agent_id,
                    threshold=self.policy.circuit_breaker_threshold,
                    timeout=self.policy.circuit_breaker_timeout,
                )

            self.agent_circuit_breakers[agent_id]._cb.record_failure()

    def reset_circuit_breaker(self, agent_id: str) -> Result[None, str]:
        """Manually reset a circuit breaker for an agent."""

        with self._lock:
            if agent_id in self.agent_circuit_breakers:
                self.agent_circuit_breakers[agent_id]._cb.reset()
                return Result.ok(None)
            else:
                return Result.err(f"No circuit breaker found for agent {agent_id}")

    def get_circuit_breaker_status(
        self, agent_id: str
    ) -> Result[CircuitBreakerState, str]:
        """Get the current status of a circuit breaker."""

        with self._lock:
            if agent_id in self.agent_circuit_breakers:
                return Result.ok(self.agent_circuit_breakers[agent_id])
            else:
                return Result.err(f"No circuit breaker found for agent {agent_id}")

    def register_recovery_handler(
        self, failure_type: FailureType, handler: Callable[[Task, FailureRecord], bool]
    ) -> None:
        """Register a custom recovery handler for a failure type."""
        with self._lock:
            self.recovery_handlers[failure_type] = handler

    def add_failure_callback(self, callback: Callable[[FailureRecord], None]) -> None:
        """Add callback for failure events."""
        with self._lock:
            self.failure_callbacks.append(callback)

    def get_fault_tolerance_stats(self) -> Dict[str, Any]:
        """Get fault tolerance statistics."""

        with self._lock:
            return {
                "total_failures": self._total_failures,
                "successful_recoveries": self._successful_recoveries,
                "failed_recoveries": self._failed_recoveries,
                "recovery_rate": self._successful_recoveries
                / max(1, self._total_failures),
                "circuit_breakers": {
                    agent_id: {
                        "state": cb.state,
                        "failure_count": cb.failure_count,
                        "last_failure_time": cb.last_failure_time,
                    }
                    for agent_id, cb in self.agent_circuit_breakers.items()
                },
                "active_tasks_with_failures": len(self.failure_history),
            }

    def _initialize_default_handlers(self) -> None:
        """Initialize default recovery handlers."""

        def handle_validation_error(task: Task, failure_record: FailureRecord) -> bool:
            # Validation errors usually shouldn't be retried
            return False

        def handle_dependency_failure(
            task: Task, failure_record: FailureRecord
        ) -> bool:
            # Wait a bit longer for dependencies to recover
            with self._lock:
                stopped = self._handling[task.task_id]
            return not stopped.wait(30)

        self.recovery_handlers[FailureType.VALIDATION_ERROR] = handle_validation_error
        self.recovery_handlers[FailureType.DEPENDENCY_FAILURE] = (
            handle_dependency_failure
        )

    def _executor_loop(self) -> None:
        """Own the timer heap. Only explicit start enables breaker polling."""
        next_poll = 0.0
        while True:
            with self._changed:
                if not self._running and not self._delays:
                    self._executor_thread = None
                    return

                now = time.perf_counter()
                if self._running and now >= next_poll:
                    for cb_state in self.agent_circuit_breakers.values():
                        if cb_state.state == "open" and cb_state.reset_window_elapsed:
                            cb_state.state = "half_open"
                    next_poll = now + _BREAKER_POLL_SECONDS

                wait = next_poll - now if self._running else _BREAKER_POLL_SECONDS
                if self._delays:
                    wait = min(wait, self._delays[0][0] - now)
                if wait > 0:
                    self._changed.wait(wait)
                    continue
                _, _, key = heapq.heappop(self._delays)

            try:
                recovered = self.task_queue.requeue_task(key).is_ok()
            except Exception:
                recovered = False
                _logger.error("Retry requeue raised")
            with self._lock:
                self._pending.remove(key)
                if recovered:
                    self._successful_recoveries += 1
                else:
                    self._failed_recoveries += 1
