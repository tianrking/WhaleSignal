import aiosqlite
from loguru import logger
from utils.config import load_config

class DatabaseManager:
    def __init__(self):
        self.config = load_config()
        self.db_path = self.config.system.get('database_path', './whale_monitor.db')

    async def init(self):
        async with aiosqlite.connect(self.db_path) as db:
            # 扫描高度表
            await db.execute("""
                CREATE TABLE IF NOT EXISTS scan_state (
                    chain TEXT PRIMARY KEY,
                    last_block INTEGER
                )
            """)
            # 交易历史表
            await db.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    hash TEXT PRIMARY KEY,
                    symbol TEXT,
                    action TEXT,
                    amount REAL,
                    usd_value REAL,
                    from_addr TEXT,
                    to_addr TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.commit()
            logger.info("Database Persistence Layer Ready.")

    async def get_last_block(self, chain: str) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT last_block FROM scan_state WHERE chain = ?", (chain,)) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else 0

    async def update_last_block(self, chain: str, block: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("INSERT OR REPLACE INTO scan_state (chain, last_block) VALUES (?, ?)", (chain, block))
            await db.commit()

    async def save_tx(self, tx: dict):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR IGNORE INTO transactions (hash, symbol, action, amount, usd_value, from_addr, to_addr)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (tx['hash'], tx['symbol'], tx['action'], tx['amount'], tx['usd_value'], tx['from'], tx['to']))
            await db.commit()

db_manager = DatabaseManager()
