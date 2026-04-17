import time
import httpx
from loguru import logger


class PriceService:
    _cache: dict = {}  # {address: {"price": float, "ts": float}}
    _cache_ttl: float = 30.0  # seconds

    @classmethod
    async def get_price(cls, token_address: str) -> float:
        addr = token_address.lower()
        if addr == "eth":
            addr = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"  # WETH

        # Check cache
        cached = cls._cache.get(addr)
        if cached and (time.time() - cached["ts"]) < cls._cache_ttl:
            return cached["price"]

        try:
            async with httpx.AsyncClient() as client:
                url = f"https://api.dexscreener.com/latest/dex/tokens/{addr}"
                resp = await client.get(url, timeout=5)
                data = resp.json()
                price = float(data.get('pairs', [{}])[0].get('priceUsd', 0))

                # Update cache
                cls._cache[addr] = {"price": price, "ts": time.time()}
                return price
        except Exception as e:
            logger.error(f"Price error for {token_address}: {e}")
            return 0.0
