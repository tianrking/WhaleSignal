import asyncio
import time
from typing import List, Optional
from web3 import AsyncWeb3, AsyncHTTPProvider
from loguru import logger


class RPCManager:
    """Manages RPC connections with automatic failover and rate-limit backoff."""

    def __init__(self, priority_url: str, public_pool: List[str]):
        self.urls = [priority_url] + [u for u in public_pool if u != priority_url]
        self.current_index = 0
        self.w3: Optional[AsyncWeb3] = None
        self._fail_count = 0
        self._max_fail = 3  # switch after N consecutive failures
        self._backoff_until = 0.0  # timestamp until which we back off

    @property
    def current_url(self) -> str:
        return self.urls[self.current_index]

    def connect(self) -> AsyncWeb3:
        self.w3 = AsyncWeb3(AsyncHTTPProvider(self.current_url))
        logger.info(f"RPC connected: {self.current_url[:50]}...")
        return self.w3

    async def switch_to_next(self):
        """Switch to the next RPC provider in the pool."""
        old_index = self.current_index
        self.current_index = (self.current_index + 1) % len(self.urls)
        self._fail_count = 0
        logger.warning(
            f"RPC failover: {self.urls[old_index][:40]}... -> {self.current_url[:40]}..."
        )
        self.w3 = AsyncWeb3(AsyncHTTPProvider(self.current_url))

    def report_success(self):
        self._fail_count = 0

    def report_failure(self, error: Exception):
        self._fail_count += 1
        error_str = str(error).lower()

        # Rate limit detected — apply exponential backoff
        if "429" in error_str or "rate" in error_str or "too many" in error_str:
            backoff = min(30, 5 * (2 ** (self._fail_count - 1)))
            self._backoff_until = time.time() + backoff
            logger.warning(f"Rate limited. Backing off {backoff}s (fail #{self._fail_count})")

        # Switch provider after consecutive failures
        if self._fail_count >= self._max_fail:
            asyncio.create_task(self._switch_async())

    async def _switch_async(self):
        await self.switch_to_next()

    async def wait_if_backoff(self):
        """Wait if we're in a backoff period."""
        now = time.time()
        if now < self._backoff_until:
            wait = self._backoff_until - now
            logger.info(f"Backoff: waiting {wait:.1f}s...")
            await asyncio.sleep(wait)
            self._backoff_until = 0.0
