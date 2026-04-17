"""Tests for DatabaseManager."""
import os
import tempfile
import pytest

from utils.db import DatabaseManager


@pytest.fixture
def db(tmp_path):
    """Create a DatabaseManager with a temp database."""
    db_path = str(tmp_path / "test.db")
    manager = DatabaseManager.__new__(DatabaseManager)
    manager.db_path = db_path
    return manager


@pytest.mark.asyncio
async def test_init_creates_tables(db):
    await db.init()
    assert os.path.exists(db.db_path)


@pytest.mark.asyncio
async def test_block_persistence(db):
    await db.init()

    # Initially 0
    block = await db.get_last_block("Ethereum")
    assert block == 0

    # Update and verify
    await db.update_last_block("Ethereum", 12345)
    block = await db.get_last_block("Ethereum")
    assert block == 12345

    # Update again
    await db.update_last_block("Ethereum", 12350)
    block = await db.get_last_block("Ethereum")
    assert block == 12350


@pytest.mark.asyncio
async def test_multi_chain_blocks(db):
    await db.init()

    await db.update_last_block("Ethereum", 100)
    await db.update_last_block("BSC", 200)

    assert await db.get_last_block("Ethereum") == 100
    assert await db.get_last_block("BSC") == 200


@pytest.mark.asyncio
async def test_save_and_query_tx(db):
    await db.init()

    tx = {
        "hash": "0xabc123",
        "symbol": "ETH",
        "action": "Transfer",
        "amount": 1.5,
        "usd_value": 4500.0,
        "from": "0xsender",
        "to": "0xreceiver"
    }
    await db.save_tx(tx)

    # Verify by reading directly
    import aiosqlite
    async with aiosqlite.connect(db.db_path) as conn:
        async with conn.execute("SELECT * FROM transactions WHERE hash = ?", ("0xabc123",)) as cursor:
            row = await cursor.fetchone()
            assert row is not None
            assert row[1] == "ETH"
            assert row[3] == 1.5


@pytest.mark.asyncio
async def test_save_tx_duplicate_ignored(db):
    await db.init()

    tx = {
        "hash": "0xdup",
        "symbol": "ETH",
        "action": "Transfer",
        "amount": 1.0,
        "usd_value": 3000.0,
        "from": "0xa",
        "to": "0xb"
    }
    await db.save_tx(tx)
    await db.save_tx(tx)  # Should not raise

    import aiosqlite
    async with aiosqlite.connect(db.db_path) as conn:
        async with conn.execute("SELECT COUNT(*) FROM transactions WHERE hash = ?", ("0xdup",)) as cursor:
            count = (await cursor.fetchone())[0]
            assert count == 1
