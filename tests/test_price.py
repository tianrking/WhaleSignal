"""Tests for PriceService with caching."""
import time
from unittest.mock import AsyncMock, patch, MagicMock
import pytest

from services.price import PriceService


def test_cache_structure():
    """Cache should be empty initially."""
    PriceService._cache = {}
    assert PriceService._cache == {}


@pytest.mark.asyncio
async def test_price_cache_hit():
    """Second call within TTL should return cached price."""
    PriceService._cache = {
        "0xtest": {"price": 1234.56, "ts": time.time()}
    }
    PriceService._cache_ttl = 30.0

    # The cache should be hit (no HTTP call needed)
    with patch("services.price.httpx.AsyncClient") as mock_client:
        result = await PriceService.get_price("0xTest")
        assert result == 1234.56
        mock_client.assert_not_called()


@pytest.mark.asyncio
async def test_price_cache_expired():
    """Expired cache entry should trigger a new API call."""
    PriceService._cache = {
        "0xtest": {"price": 1234.56, "ts": time.time() - 100}  # expired
    }
    PriceService._cache_ttl = 30.0

    mock_response = MagicMock()
    mock_response.json.return_value = {"pairs": [{"priceUsd": "2000.00"}]}
    mock_response.status_code = 200

    mock_client_instance = AsyncMock()
    mock_client_instance.get.return_value = mock_response
    mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
    mock_client_instance.__aexit__ = AsyncMock()

    with patch("services.price.httpx.AsyncClient", return_value=mock_client_instance):
        result = await PriceService.get_price("0xTest")
        assert result == 2000.0


@pytest.mark.asyncio
async def test_price_eth_mapping():
    """ETH should be resolved to WETH address."""
    PriceService._cache = {}
    PriceService._cache_ttl = 30.0

    mock_response = MagicMock()
    mock_response.json.return_value = {"pairs": [{"priceUsd": "3000.00"}]}

    mock_client_instance = AsyncMock()
    mock_client_instance.get.return_value = mock_response
    mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
    mock_client_instance.__aexit__ = AsyncMock()

    with patch("services.price.httpx.AsyncClient", return_value=mock_client_instance):
        result = await PriceService.get_price("eth")
        assert result == 3000.0
        # Verify the URL used WETH address
        call_args = mock_client_instance.get.call_args
        assert "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2" in call_args[0][0]


@pytest.mark.asyncio
async def test_price_error_returns_zero():
    """On API error, should return 0.0 gracefully."""
    PriceService._cache = {}

    with patch("services.price.httpx.AsyncClient") as mock_cls:
        mock_cls.return_value.__aenter__ = AsyncMock(side_effect=Exception("Network error"))
        mock_cls.return_value.__aexit__ = AsyncMock()
        result = await PriceService.get_price("0xTest")
        assert result == 0.0
