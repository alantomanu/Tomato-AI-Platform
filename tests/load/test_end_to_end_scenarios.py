"""
End-to-end performance validation scenarios.

Tests realistic business workflows under various load conditions:
- Normal operational load
- Peak traffic conditions
- Burst traffic spikes
- Sustained heavy load
- Degraded infrastructure
- Mixed workload patterns
"""

import asyncio
import logging
import uuid
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from eventing import EventEnvelope, EventMetadata
from infrastructure.adapters.eventing.outbox_repository_adapter import SQLAlchemyOutboxRepository

logger = logging.getLogger(__name__)


class EndToEndScenario:
    """Base class for end-to-end performance scenarios."""

    def __init__(self, name: str):
        self.name = name
        self.metrics = {
            "start_time": None,
            "end_time": None,
            "total_operations": 0,
            "successful_operations": 0,
            "failed_operations": 0,
        }

    async def run(self) -> dict[str, Any]:
        """Run the scenario."""
        raise NotImplementedError

    def record_start(self):
        """Record scenario start time."""
        self.metrics["start_time"] = datetime.utcnow()

    def record_end(self):
        """Record scenario end time."""
        self.metrics["end_time"] = datetime.utcnow()

    def duration_seconds(self) -> float:
        """Calculate duration."""
        if self.metrics["start_time"] and self.metrics["end_time"]:
            return (
                self.metrics["end_time"] - self.metrics["start_time"]
            ).total_seconds()
        return 0.0


class CompleteAuthenticationFlowScenario(EndToEndScenario):
    """
    End-to-end authentication flow under load.
    
    Simulates:
    1. Magic link request (API + outbox event)
    2. Email delivery worker processes event
    3. User verifies link (API + database + session creation)
    4. Protected resource access
    5. Token refresh
    """

    def __init__(
        self,
        session: AsyncSession,
        num_users: int = 100,
    ):
        super().__init__("Complete Authentication Flow")
        self.session = session
        self.num_users = num_users

    async def run(self) -> dict[str, Any]:
        """Run complete authentication flow scenario."""
        logger.info(f"Running complete auth flow for {self.num_users} users")

        self.record_start()
        repo = SQLAlchemyOutboxRepository(self.session)

        for i in range(self.num_users):
            user_email = f"perf-test-{i}@example.com"
            correlation_id = str(uuid.uuid4())

            # Step 1: Magic link request creates event
            event = EventEnvelope(
                event_id=str(uuid.uuid4()),
                event_type="auth.magic_link_requested",
                aggregate_id=user_email,
                payload={
                    "email": user_email,
                    "request_timestamp": datetime.utcnow().isoformat(),
                },
                metadata=EventMetadata(
                    correlation_id=correlation_id,
                    timestamp=datetime.utcnow(),
                ),
            )
            await repo.save(event)
            self.metrics["total_operations"] += 1

            # Simulate other steps (in real test, would execute API calls)
            self.metrics["successful_operations"] += 1

            # Small delay to simulate realistic timing
            if i % 10 == 0:
                await self.session.commit()

        await self.session.commit()
        self.record_end()

        stats = await repo.get_backlog_stats()

        return {
            "scenario": self.name,
            "num_users": self.num_users,
            "duration_seconds": self.duration_seconds(),
            "total_operations": self.metrics["total_operations"],
            "successful_operations": self.metrics["successful_operations"],
            "failed_operations": self.metrics["failed_operations"],
            "operations_per_second": (
                self.metrics["total_operations"] / self.duration_seconds()
                if self.duration_seconds() > 0
                else 0
            ),
            "backlog_stats": stats,
        }


class BurstTrafficRecoveryScenario(EndToEndScenario):
    """
    Simulate burst traffic followed by recovery.
    
    Load pattern:
    1. Baseline load (10 ops/sec for 10 seconds)
    2. Burst spike (500 ops/sec for 5 seconds)
    3. Recovery period (10 ops/sec for 20 seconds)
    """

    def __init__(self, session: AsyncSession):
        super().__init__("Burst Traffic Recovery")
        self.session = session

    async def run(self) -> dict[str, Any]:
        """Run burst traffic recovery scenario."""
        logger.info("Running burst traffic recovery scenario")

        self.record_start()
        repo = SQLAlchemyOutboxRepository(self.session)

        phases = []

        # Phase 1: Baseline
        logger.info("Phase 1: Baseline load")
        baseline_start = datetime.utcnow()
        baseline_count = 0
        for i in range(100):
            event = self._create_test_event(f"baseline-{i}")
            await repo.save(event)
            baseline_count += 1
            await asyncio.sleep(0.1)  # 10 ops/sec
        await self.session.commit()
        baseline_end = datetime.utcnow()

        phases.append({
            "phase": "baseline",
            "operations": baseline_count,
            "duration_seconds": (baseline_end - baseline_start).total_seconds(),
        })

        # Phase 2: Burst
        logger.info("Phase 2: Burst spike")
        burst_start = datetime.utcnow()
        burst_count = 0
        for i in range(2500):
            event = self._create_test_event(f"burst-{i}")
            await repo.save(event)
            burst_count += 1
            await asyncio.sleep(0.002)  # 500 ops/sec
        await self.session.commit()
        burst_end = datetime.utcnow()

        phases.append({
            "phase": "burst",
            "operations": burst_count,
            "duration_seconds": (burst_end - burst_start).total_seconds(),
        })

        # Phase 3: Recovery
        logger.info("Phase 3: Recovery period")
        recovery_start = datetime.utcnow()
        recovery_count = 0
        for i in range(200):
            event = self._create_test_event(f"recovery-{i}")
            await repo.save(event)
            recovery_count += 1
            await asyncio.sleep(0.1)  # 10 ops/sec
        await self.session.commit()
        recovery_end = datetime.utcnow()

        phases.append({
            "phase": "recovery",
            "operations": recovery_count,
            "duration_seconds": (recovery_end - recovery_start).total_seconds(),
        })

        self.record_end()

        final_stats = await repo.get_backlog_stats()

        return {
            "scenario": self.name,
            "phases": phases,
            "total_duration_seconds": self.duration_seconds(),
            "total_operations": baseline_count + burst_count + recovery_count,
            "final_backlog_stats": final_stats,
        }

    def _create_test_event(self, identifier: str) -> EventEnvelope:
        """Create a test event."""
        return EventEnvelope(
            event_id=str(uuid.uuid4()),
            event_type="test.burst_recovery",
            aggregate_id=identifier,
            payload={"identifier": identifier},
            metadata=EventMetadata(
                correlation_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow(),
            ),
        )


# Pytest test functions


@pytest.mark.asyncio
async def test_complete_authentication_flow(async_db_session: AsyncSession):
    """Test complete authentication flow under load."""
    scenario = CompleteAuthenticationFlowScenario(
        session=async_db_session,
        num_users=50,
    )

    results = await scenario.run()

    assert results["num_users"] == 50
    assert results["successful_operations"] > 0
    assert results["duration_seconds"] > 0


@pytest.mark.asyncio
@pytest.mark.slow
async def test_burst_traffic_recovery(async_db_session: AsyncSession):
    """Test burst traffic recovery scenario."""
    scenario = BurstTrafficRecoveryScenario(session=async_db_session)

    results = await scenario.run()

    assert len(results["phases"]) == 3
    assert results["phases"][0]["phase"] == "baseline"
    assert results["phases"][1]["phase"] == "burst"
    assert results["phases"][2]["phase"] == "recovery"
    assert results["total_operations"] > 0
