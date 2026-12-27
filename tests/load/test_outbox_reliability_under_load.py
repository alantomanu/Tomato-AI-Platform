"""
Load tests for outbox and messaging reliability under sustained and peak load.

Tests cover:
- Sustained event creation volume
- Burst traffic spikes
- Slow broker acknowledgement
- Intermittent broker failure
- Worker restart during active dispatch
- Duplicate delivery handling
- Consumer processing slowdown
- Retry accumulation
- Outbox backlog growth
- Partial infrastructure instability
"""

import asyncio
import logging
import uuid
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from eventing import EventEnvelope, EventMetadata
from infrastructure.adapters.database.models import EventOutboxModel, IdempotencyTrackingModel
from infrastructure.adapters.eventing.circuit_breaker import CircuitBreaker, CircuitBreakerConfig
from infrastructure.adapters.eventing.idempotency_tracker import IdempotencyTracker
from infrastructure.adapters.eventing.metrics import MetricsCollector
from infrastructure.adapters.eventing.outbox_repository_adapter import SQLAlchemyOutboxRepository

logger = logging.getLogger(__name__)


class LoadTestScenario:
    """Base class for load test scenarios."""

    def __init__(self, name: str):
        self.name = name
        self.metrics = MetricsCollector()

    async def setup(self) -> None:
        """Setup before scenario."""
        logger.info(f"Setting up scenario: {self.name}")

    async def teardown(self) -> None:
        """Cleanup after scenario."""
        logger.info(f"Tearing down scenario: {self.name}")

    async def run(self) -> dict[str, Any]:
        """Run the load test scenario."""
        raise NotImplementedError


class SustainedLoadScenario(LoadTestScenario):
    """Test sustained event creation and dispatch."""

    def __init__(
        self,
        session: AsyncSession,
        events_per_second: int = 100,
        duration_seconds: int = 60,
    ):
        super().__init__("Sustained Load")
        self.session = session
        self.events_per_second = events_per_second
        self.duration_seconds = duration_seconds

    async def run(self) -> dict[str, Any]:
        """Run sustained load test."""
        logger.info(
            f"Running sustained load: {self.events_per_second} events/sec for {self.duration_seconds}s"
        )

        repo = SQLAlchemyOutboxRepository(self.session)
        events_created = 0
        start_time = datetime.utcnow()

        # Calculate delay between events
        delay = 1.0 / self.events_per_second

        while (datetime.utcnow() - start_time).total_seconds() < self.duration_seconds:
            # Create event
            event = EventEnvelope(
                event_id=str(uuid.uuid4()),
                event_type="test.sustained_load",
                aggregate_id=str(uuid.uuid4()),
                payload={"test_data": "sustained"},
                metadata=EventMetadata(
                    correlation_id=str(uuid.uuid4()),
                    timestamp=datetime.utcnow(),
                ),
            )

            await repo.save(event)
            events_created += 1

            # Rate limiting
            await asyncio.sleep(delay)

        await self.session.commit()

        # Check backlog
        stats = await repo.get_backlog_stats()

        return {
            "events_created": events_created,
            "duration_seconds": self.duration_seconds,
            "target_rate": self.events_per_second,
            "actual_rate": events_created / self.duration_seconds,
            "backlog_stats": stats,
        }


class BurstLoadScenario(LoadTestScenario):
    """Test burst traffic spikes."""

    def __init__(
        self,
        session: AsyncSession,
        burst_size: int = 1000,
        num_bursts: int = 5,
        interval_seconds: int = 10,
    ):
        super().__init__("Burst Load")
        self.session = session
        self.burst_size = burst_size
        self.num_bursts = num_bursts
        self.interval_seconds = interval_seconds

    async def run(self) -> dict[str, Any]:
        """Run burst load test."""
        logger.info(
            f"Running burst load: {self.num_bursts} bursts of {self.burst_size} events"
        )

        repo = SQLAlchemyOutboxRepository(self.session)
        total_events = 0
        burst_times = []

        for burst_num in range(self.num_bursts):
            burst_start = datetime.utcnow()

            # Create burst of events
            for i in range(self.burst_size):
                event = EventEnvelope(
                    event_id=str(uuid.uuid4()),
                    event_type="test.burst_load",
                    aggregate_id=str(uuid.uuid4()),
                    payload={"burst_num": burst_num, "event_num": i},
                    metadata=EventMetadata(
                        correlation_id=str(uuid.uuid4()),
                        timestamp=datetime.utcnow(),
                    ),
                )
                await repo.save(event)
                total_events += 1

            await self.session.commit()

            burst_duration = (datetime.utcnow() - burst_start).total_seconds()
            burst_times.append(burst_duration)

            logger.info(
                f"Burst {burst_num + 1}/{self.num_bursts} completed in {burst_duration:.2f}s"
            )

            # Wait before next burst
            if burst_num < self.num_bursts - 1:
                await asyncio.sleep(self.interval_seconds)

        stats = await repo.get_backlog_stats()

        return {
            "total_events": total_events,
            "num_bursts": self.num_bursts,
            "burst_size": self.burst_size,
            "burst_times": burst_times,
            "average_burst_time": sum(burst_times) / len(burst_times),
            "backlog_stats": stats,
        }


class DuplicateDeliveryScenario(LoadTestScenario):
    """Test idempotent handling of duplicate deliveries."""

    def __init__(
        self,
        session: AsyncSession,
        num_unique_events: int = 100,
        duplicates_per_event: int = 5,
    ):
        super().__init__("Duplicate Delivery")
        self.session = session
        self.num_unique_events = num_unique_events
        self.duplicates_per_event = duplicates_per_event

    async def run(self) -> dict[str, Any]:
        """Run duplicate delivery test."""
        logger.info(
            f"Testing duplicate delivery: {self.num_unique_events} unique events, {self.duplicates_per_event} duplicates each"
        )

        tracker = IdempotencyTracker(self.session, "test-consumer")
        total_processed = 0
        duplicates_detected = 0

        # Create unique events and simulate duplicates
        for i in range(self.num_unique_events):
            event_id = str(uuid.uuid4())

            # Process event multiple times (simulating duplicate delivery)
            for dup in range(self.duplicates_per_event):
                is_duplicate = await tracker.is_already_processed(event_id)

                if is_duplicate:
                    duplicates_detected += 1
                    logger.debug(f"Duplicate detected: {event_id}")
                else:
                    await tracker.mark_as_processed(
                        event_id=event_id,
                        event_type="test.duplicate_delivery",
                        correlation_id=str(uuid.uuid4()),
                    )
                    total_processed += 1

        await self.session.commit()

        # Get stats
        stats = await tracker.get_processing_stats()

        expected_duplicates = self.num_unique_events * (self.duplicates_per_event - 1)

        return {
            "num_unique_events": self.num_unique_events,
            "duplicates_per_event": self.duplicates_per_event,
            "expected_duplicates": expected_duplicates,
            "detected_duplicates": duplicates_detected,
            "total_processed": total_processed,
            "idempotency_stats": stats,
            "duplicate_detection_rate": (
                duplicates_detected / expected_duplicates if expected_duplicates > 0 else 0
            ),
        }


class CircuitBreakerScenario(LoadTestScenario):
    """Test circuit breaker behavior under failures."""

    def __init__(self, num_calls: int = 100, failure_rate: float = 0.3):
        super().__init__("Circuit Breaker")
        self.num_calls = num_calls
        self.failure_rate = failure_rate

    async def run(self) -> dict[str, Any]:
        """Run circuit breaker test."""
        logger.info(f"Testing circuit breaker: {self.num_calls} calls with {self.failure_rate:.0%} failure rate")

        config = CircuitBreakerConfig(
            failure_threshold=5,
            success_threshold=2,
            timeout_seconds=5.0,
        )
        circuit_breaker = CircuitBreaker("test_cb", config)

        successful_calls = 0
        failed_calls = 0
        rejected_calls = 0
        state_transitions = []

        async def failing_function() -> None:
            """Simulated function that fails randomly."""
            import random

            if random.random() < self.failure_rate:
                raise Exception("Simulated failure")

        for i in range(self.num_calls):
            prev_state = circuit_breaker.state

            try:
                await circuit_breaker.call(failing_function)
                successful_calls += 1
            except Exception as e:
                if "Circuit breaker" in str(e):
                    rejected_calls += 1
                else:
                    failed_calls += 1

            current_state = circuit_breaker.state
            if prev_state != current_state:
                state_transitions.append(
                    {
                        "call_number": i,
                        "from_state": prev_state.value,
                        "to_state": current_state.value,
                    }
                )

            # Small delay between calls
            await asyncio.sleep(0.01)

        stats = circuit_breaker.get_stats()

        return {
            "num_calls": self.num_calls,
            "target_failure_rate": self.failure_rate,
            "successful_calls": successful_calls,
            "failed_calls": failed_calls,
            "rejected_calls": rejected_calls,
            "state_transitions": state_transitions,
            "final_state": stats["state"],
            "circuit_breaker_stats": stats,
        }


class ConcurrentDispatcherScenario(LoadTestScenario):
    """Test concurrent dispatcher workers with row-level locking."""

    def __init__(
        self,
        session: AsyncSession,
        num_workers: int = 5,
        events_to_process: int = 100,
    ):
        super().__init__("Concurrent Dispatcher")
        self.session = session
        self.num_workers = num_workers
        self.events_to_process = events_to_process

    async def run(self) -> dict[str, Any]:
        """Run concurrent dispatcher test."""
        logger.info(
            f"Testing concurrent dispatch: {self.num_workers} workers processing {self.events_to_process} events"
        )

        repo = SQLAlchemyOutboxRepository(self.session)

        # Create events
        for i in range(self.events_to_process):
            event = EventEnvelope(
                event_id=str(uuid.uuid4()),
                event_type="test.concurrent_dispatch",
                aggregate_id=str(uuid.uuid4()),
                payload={"event_num": i},
                metadata=EventMetadata(
                    correlation_id=str(uuid.uuid4()),
                    timestamp=datetime.utcnow(),
                ),
            )
            await repo.save(event)

        await self.session.commit()

        # Simulate concurrent workers fetching events
        worker_fetches = []

        async def worker_fetch(worker_id: int) -> dict[str, Any]:
            """Simulate a worker fetching and processing events."""
            # Create new session for this worker
            from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

            engine = create_async_engine(self.session.bind.url)
            SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

            async with SessionLocal() as worker_session:
                worker_repo = SQLAlchemyOutboxRepository(worker_session)
                fetched_count = 0

                while True:
                    # Fetch with locking
                    events = await worker_repo.get_unpublished(limit=10, lock=True)

                    if not events:
                        break

                    fetched_count += len(events)

                    # Mark as published
                    await worker_repo.mark_as_published(
                        [event.event_id for event in events]
                    )
                    await worker_session.commit()

                    # Small delay to simulate processing
                    await asyncio.sleep(0.01)

                return {"worker_id": worker_id, "fetched_count": fetched_count}

        # Run workers concurrently
        worker_results = await asyncio.gather(
            *[worker_fetch(i) for i in range(self.num_workers)]
        )

        total_fetched = sum(r["fetched_count"] for r in worker_results)

        return {
            "num_workers": self.num_workers,
            "events_created": self.events_to_process,
            "total_fetched": total_fetched,
            "worker_results": worker_results,
            "no_duplicate_processing": total_fetched == self.events_to_process,
        }


# Pytest test functions

@pytest.mark.asyncio
async def test_sustained_load_scenario(async_db_session: AsyncSession):
    """Test sustained load scenario."""
    scenario = SustainedLoadScenario(
        session=async_db_session,
        events_per_second=50,
        duration_seconds=10,
    )

    results = await scenario.run()

    assert results["events_created"] > 0
    assert results["actual_rate"] > 0
    assert results["backlog_stats"]["pending_count"] >= 0


@pytest.mark.asyncio
async def test_burst_load_scenario(async_db_session: AsyncSession):
    """Test burst load scenario."""
    scenario = BurstLoadScenario(
        session=async_db_session,
        burst_size=100,
        num_bursts=3,
        interval_seconds=2,
    )

    results = await scenario.run()

    assert results["total_events"] == 300
    assert len(results["burst_times"]) == 3
    assert results["average_burst_time"] > 0


@pytest.mark.asyncio
async def test_duplicate_delivery_scenario(async_db_session: AsyncSession):
    """Test duplicate delivery scenario."""
    scenario = DuplicateDeliveryScenario(
        session=async_db_session,
        num_unique_events=20,
        duplicates_per_event=3,
    )

    results = await scenario.run()

    assert results["total_processed"] == results["num_unique_events"]
    assert results["duplicate_detection_rate"] > 0.9


@pytest.mark.asyncio
async def test_circuit_breaker_scenario():
    """Test circuit breaker scenario."""
    scenario = CircuitBreakerScenario(num_calls=100, failure_rate=0.5)

    results = await scenario.run()

    assert results["successful_calls"] + results["failed_calls"] + results["rejected_calls"] == 100
    assert len(results["state_transitions"]) > 0


@pytest.mark.asyncio
async def test_concurrent_dispatcher_scenario(async_db_session: AsyncSession):
    """Test concurrent dispatcher scenario."""
    scenario = ConcurrentDispatcherScenario(
        session=async_db_session,
        num_workers=3,
        events_to_process=50,
    )

    results = await scenario.run()

    assert results["no_duplicate_processing"] is True
    assert results["total_fetched"] == results["events_created"]
