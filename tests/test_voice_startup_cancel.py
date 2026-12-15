"""Cancellation while the worker is still waiting for its first customer."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.services.dashboard_voice import wait_for_customer


def test_cancelled_call_does_not_wait_for_participant():
    async def run():
        ctx = SimpleNamespace(wait_for_participant=AsyncMock(side_effect=lambda **kw: None))
        store = SimpleNamespace(detail=lambda _: {'lifecycle': 'ended'})
        assert await wait_for_customer(ctx, store, 'call', 'customer') is None
    asyncio.run(run())


def test_cancellation_stops_pending_participant_wait():
    async def run():
        stopped = asyncio.Event()
        async def pending(**kwargs):
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()
        state = {'lifecycle': 'bot'}
        ctx = SimpleNamespace(wait_for_participant=pending)
        store = SimpleNamespace(detail=lambda _: state.copy())
        task = asyncio.create_task(wait_for_customer(ctx, store, 'call', 'customer'))
        await asyncio.sleep(.01)
        state['lifecycle'] = 'ended'
        assert await asyncio.wait_for(task, 1) is None
        assert stopped.is_set()
    asyncio.run(run())


def test_join_racing_cancellation_does_not_start_conversation():
    async def run():
        state = {'lifecycle': 'bot'}
        async def join(**kwargs):
            state['lifecycle'] = 'ended'
            return SimpleNamespace(identity='customer')
        ctx = SimpleNamespace(wait_for_participant=join)
        store = SimpleNamespace(detail=lambda _: state.copy())
        assert await wait_for_customer(ctx, store, 'call', 'customer') is None
    asyncio.run(run())


def test_active_customer_can_join():
    async def run():
        customer = SimpleNamespace(identity='customer')
        ctx = SimpleNamespace(wait_for_participant=AsyncMock(return_value=customer))
        store = SimpleNamespace(detail=lambda _: {'lifecycle': 'bot'})
        assert await wait_for_customer(ctx, store, 'call', 'customer') is customer
        ctx.wait_for_participant.assert_awaited_once_with(identity='customer')
    asyncio.run(run())
