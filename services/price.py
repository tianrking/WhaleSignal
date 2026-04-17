import httpx
from loguru import logger

class PriceService:
    _cache = {}

    @classmethod
    async def get_price(cls, token_address: str) -> float:
        addr = token_address.lower()
        if addr == "eth":
            addr = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2" # WETH

        try:
            async with httpx.AsyncClient() as client:
                url = f"https://api.dexscreener.com/latest/dex/tokens/{addr}"
                resp = await client.get(url, timeout=5)
                data = resp.json()
                price = float(data.get('pairs', [{}])[0].get('priceUsd', 0))
                return price
        except Exception as e:
            logger.error(f"Price error for {token_address}: {e}")
            return 0.0
