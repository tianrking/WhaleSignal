import asyncio
import sys
import time
from typing import Dict
from web3 import AsyncWeb3, AsyncHTTPProvider
from loguru import logger
from eth_utils import to_checksum_address

from utils.config import load_config
from utils.db import db_manager
from utils.rpc import RPCManager
from services.price import PriceService
from services.analyzer import AnalyzerService
from services.notifier import Notifier

ERC20_ABI = [
    {"anonymous": False, "inputs": [{"indexed": True, "name": "from", "type": "address"}, {"indexed": True, "name": "to", "type": "address"}, {"indexed": False, "name": "value", "type": "uint256"}], "name": "Transfer", "type": "event"},
    {"inputs": [{"name": "_owner", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "balance", "type": "uint256"}], "type": "function"},
    {"inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "type": "function"},
    {"inputs": [], "name": "symbol", "outputs": [{"name": "", "type": "string"}], "type": "function"}
]


class MonitoringFramework:
    def __init__(self):
        self.config = load_config()
        self.rpc = RPCManager(
            priority_url=self.config.rpc.priority_url,
            public_pool=self.config.rpc.public_pool,
        )
        self.w3: AsyncWeb3 = self.rpc.connect()
        self.assets_meta: Dict[str, dict] = {}
        self.notifier = Notifier(
            telegram_token=self.config.notifications.telegram.token,
            telegram_chat_id=self.config.notifications.telegram.chat_id,
            discord_webhook_url=self.config.notifications.discord.webhook_url,
        )
        self.stats = {"blocks_scanned": 0, "alerts_sent": 0, "start_time": time.time()}

    async def initialize(self):
        await db_manager.init()
        logger.info("Initializing Asset Framework...")

        for asset in self.config.monitoring.assets:
            if asset.address.upper() == "ETH":
                self.assets_meta["ETH"] = {
                    "symbol": "ETH",
                    "whales": {w.address.lower(): w.label for w in asset.whales},
                    "threshold": asset.threshold,
                    "contract": None
                }
            else:
                try:
                    addr = to_checksum_address(asset.address)
                    contract = self.w3.eth.contract(address=addr, abi=ERC20_ABI)

                    self.assets_meta[addr.lower()] = {
                        "symbol": asset.symbol,
                        "whales": {w.address.lower(): w.label for w in asset.whales},
                        "threshold": asset.threshold,
                        "contract": contract
                    }
                    logger.info(f"Asset Registered: {asset.symbol} | Whales: {len(asset.whales)}")
                except Exception as e:
                    logger.error(f"Failed to register asset {asset.symbol}: {e}")

        # Demo mode injection
        if "--demo" in sys.argv or self.config.system.demo_mode:
            demo_addr = "0x3fc91a3afd0031f48d4078395f4d30d4252fbb75".lower()
            if "ETH" in self.assets_meta:
                self.assets_meta["ETH"]["whales"][demo_addr] = "Uniswap_Router_Demo"
                self.assets_meta["ETH"]["threshold"] = 0.0

    async def run_forever(self):
        logger.info("Framework Engine Running...")
        last_block = await db_manager.get_last_block("Ethereum") or await self.w3.eth.block_number

        while True:
            try:
                await self.rpc.wait_if_backoff()
                current_block = await self.w3.eth.block_number
                self.rpc.report_success()

                if current_block > last_block:
                    for b in range(last_block + 1, current_block + 1):
                        await self.scan_block(b)
                        last_block = b
                        await db_manager.update_last_block("Ethereum", b)
                        self.stats["blocks_scanned"] += 1

                        if self.stats["blocks_scanned"] % self.config.system.metrics_interval_blocks == 0:
                            self.report_metrics()

                await asyncio.sleep(self.config.monitoring.scan_interval_ms / 1000)
            except Exception as e:
                logger.error(f"Framework Heartbeat Failure: {e}")
                self.rpc.report_failure(e)
                await asyncio.sleep(5)

    async def scan_block(self, block_num: int):
        block = await self.w3.eth.get_block(block_num, full_transactions=True)
        tasks = []

        # 1. Scan ETH transfers from whales
        eth_price = await PriceService.get_price("ETH")
        for tx in block.transactions:
            src, dst = (tx['from'] or "").lower(), (tx['to'] or "").lower()
            eth_meta = self.assets_meta.get("ETH")
            if eth_meta and (src in eth_meta["whales"] or dst in eth_meta["whales"]):
                val = float(AsyncWeb3.from_wei(tx['value'], 'ether'))
                if val >= eth_meta["threshold"]:
                    tasks.append(self.trigger_alert("ETH", val, eth_price, src, dst, tx['hash'].hex()))

        # 2. Scan ERC-20 Transfer logs
        for addr, meta in self.assets_meta.items():
            if addr == "ETH":
                continue

            try:
                logs = await self.w3.eth.get_logs({
                    "fromBlock": block_num, "toBlock": block_num,
                    "address": to_checksum_address(addr)
                })
            except Exception as e:
                logger.error(f"Failed to fetch logs for {meta['symbol']}: {e}")
                self.rpc.report_failure(e)
                continue

            if not logs:
                continue

            token_price = await PriceService.get_price(addr)
            for log in logs:
                try:
                    src = "0x" + log['topics'][1].hex()[-40:]
                    dst = "0x" + log['topics'][2].hex()[-40:]
                    if src.lower() in meta["whales"] or dst.lower() in meta["whales"]:
                        decimals = await meta["contract"].functions.decimals().call()
                        val = int(log['data'].hex(), 16) / (10 ** decimals)
                        if val >= meta["threshold"]:
                            tasks.append(self.trigger_alert(
                                meta["symbol"], val, token_price, src, dst,
                                log['transactionHash'].hex(), meta["contract"]
                            ))
                except (KeyError, IndexError, ValueError) as e:
                    logger.debug(f"Failed to parse token log in block {block_num}: {e}")

        if tasks:
            await asyncio.gather(*tasks)

    async def trigger_alert(self, symbol, val, price, src, dst, tx_hash, contract=None):
        label = "Unknown Whale"
        meta_key = "ETH" if symbol == "ETH" else (contract.address.lower() if contract else "")
        meta = self.assets_meta.get(meta_key)
        if meta:
            label = meta["whales"].get(src.lower()) or meta["whales"].get(dst.lower()) or "Important Address"

        whale_addr = src if meta and src.lower() in meta["whales"] else dst
        analysis = await AnalyzerService.analyze_tx(self.w3, tx_hash, whale_addr, contract)
        usd_val = val * price

        self.stats["alerts_sent"] += 1
        logger.warning(
            f"\n[Alert: {symbol}]\n"
            f"  Target: {label}\n"
            f"  Action: {analysis['action']} | Balance: {analysis['post_balance']}\n"
            f"  Amount: {val:,.2f} (${usd_val:,.2f})\n"
            f"  Gas: ${analysis['gas_cost_usd']:.2f}\n"
            f"  Link: https://etherscan.io/tx/{tx_hash}"
        )

        await self.notifier.send(
            symbol=symbol, label=label, action=analysis['action'],
            amount=val, usd_value=usd_val, gas_cost_usd=analysis['gas_cost_usd'],
            post_balance=analysis['post_balance'], tx_hash=tx_hash
        )

    def report_metrics(self):
        uptime = (time.time() - self.stats["start_time"]) / 3600
        logger.info(
            f"Metrics | Uptime: {uptime:.2f}h | "
            f"Blocks: {self.stats['blocks_scanned']} | "
            f"Alerts: {self.stats['alerts_sent']}"
        )
