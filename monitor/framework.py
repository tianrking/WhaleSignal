import asyncio
from typing import Dict, List, Set
from web3 import AsyncWeb3, AsyncHTTPProvider
from loguru import logger
from utils.config import load_config
from utils.db import db_manager
from services.price import PriceService
from services.analyzer import AnalyzerService
from eth_utils import to_checksum_address
import sys
import time

ERC20_ABI = [
    {"anonymous": False, "inputs": [{"indexed": True, "name": "from", "type": "address"}, {"indexed": True, "name": "to", "type": "address"}, {"indexed": False, "name": "value", "type": "uint256"}], "name": "Transfer", "type": "event"},
    {"inputs": [{"name": "_owner", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "balance", "type": "uint256"}], "type": "function"},
    {"inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "type": "function"},
    {"inputs": [], "name": "symbol", "outputs": [{"name": "", "type": "string"}], "type": "function"}
]

class MonitoringFramework:
    def __init__(self):
        self.config = load_config()
        self.w3 = AsyncWeb3(AsyncHTTPProvider(self.config.rpc.get('priority_url') or self.config.rpc['public_pool'][0]))
        self.assets_meta: Dict[str, dict] = {}
        self.stats = {"blocks_scanned": 0, "alerts_sent": 0, "start_time": time.time()}

    async def initialize(self):
        await db_manager.init()
        logger.info("Initializing Asset Framework...")
        
        for asset in self.config.monitoring.assets:
            if asset.address.upper() == "ETH":
                self.assets_meta["ETH"] = {
                    "whales": {w.address.lower(): w.label for w in asset.whales},
                    "threshold": asset.threshold,
                    "contract": None
                }
            else:
                try:
                    # 自动探测代币元数据
                    addr = to_checksum_address(asset.address)
                    from monitor.engine import ERC20_ABI # 复用之前的ABI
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

        # Demo 模式注入
        if "--demo" in sys.argv or self.config.system.get('demo_mode'):
            demo_addr = "0x3fc91a3afd0031f48d4078395f4d30d4252fbb75".lower()
            if "ETH" in self.assets_meta:
                self.assets_meta["ETH"]["whales"][demo_addr] = "Uniswap_Router_Demo"
                self.assets_meta["ETH"]["threshold"] = 0.0

    async def run_forever(self):
        logger.info("🚀 Framework Engine Running...")
        last_block = await db_manager.get_last_block("Ethereum") or await self.w3.eth.block_number
        
        while True:
            try:
                current_block = await self.w3.eth.block_number
                if current_block > last_block:
                    for b in range(last_block + 1, current_block + 1):
                        await self.scan_block(b)
                        last_block = b
                        await db_manager.update_last_block("Ethereum", b)
                        self.stats["blocks_scanned"] += 1
                        
                        if self.stats["blocks_scanned"] % self.config.system.get('metrics_interval_blocks', 50) == 0:
                            self.report_metrics()
                
                await asyncio.sleep(self.config.monitoring.scan_interval_ms / 1000)
            except Exception as e:
                logger.error(f"Framework Heartbeat Failure: {e}")
                await asyncio.sleep(10)

    async def scan_block(self, block_num: int):
        block = await self.w3.eth.get_block(block_num, full_transactions=True)
        tasks = []
        
        # 1. 扫描所有交易中的 ETH 大户
        eth_price = await PriceService.get_price("ETH")
        for tx in block.transactions:
            src, dst = (tx['from'] or "").lower(), (tx['to'] or "").lower()
            eth_meta = self.assets_meta.get("ETH")
            if eth_meta and (src in eth_meta["whales"] or dst in eth_meta["whales"]):
                val = float(AsyncWeb3.from_wei(tx['value'], 'ether'))
                if val >= eth_meta["threshold"]:
                    tasks.append(self.trigger_alert("ETH", val, eth_price, src, dst, tx['hash'].hex()))

        # 2. 扫描所有注册代币的 Transfer 日志
        for addr, meta in self.assets_meta.items():
            if addr == "ETH": continue
            
            logs = await self.w3.eth.get_logs({
                "fromBlock": block_num, "toBlock": block_num, "address": to_checksum_address(addr)
            })
            if not logs: continue
            
            token_price = await PriceService.get_price(addr)
            for log in logs:
                try:
                    src = "0x" + log['topics'][1].hex()[-40:]
                    dst = "0x" + log['topics'][2].hex()[-40:]
                    if src.lower() in meta["whales"] or dst.lower() in meta["whales"]:
                        decimals = await meta["contract"].functions.decimals().call()
                        val = int(log['data'].hex(), 16) / (10 ** decimals)
                        if val >= meta["threshold"]:
                            tasks.append(self.trigger_alert(meta["symbol"], val, token_price, src, dst, log['transactionHash'].hex(), meta["contract"]))
                except: continue

        if tasks:
            await asyncio.gather(*tasks)

    async def trigger_alert(self, symbol, val, price, src, dst, tx_hash, contract=None):
        # 路由寻找准确的标签
        label = "未知大户"
        meta = self.assets_meta.get("ETH" if symbol == "ETH" else contract.address.lower() if contract else "")
        if meta:
            label = meta["whales"].get(src.lower()) or meta["whales"].get(dst.lower()) or "重要地址"

        analysis = await AnalyzerService.analyze_tx(self.w3, tx_hash, src if src.lower() in (meta["whales"] if meta else {}) else dst, contract)
        usd_val = val * price
        
        self.stats["alerts_sent"] += 1
        logger.warning(
            f"\n💎 [框架捕捉: {symbol}] 💎\n"
            f"👤 目标: {label}\n"
            f"⚡ 动作: {analysis['action']} | 持仓: {analysis['post_balance']}\n"
            f"💰 金额: {val:,.2f} (${usd_val:,.2f})\n"
            f"⛽ Gas: ${analysis['gas_cost_usd']:.2f}\n"
            f"🔗 链接: https://etherscan.io/tx/{tx_hash}"
        )

    def report_metrics(self):
        uptime = (time.time() - self.stats["start_time"]) / 3600
        logger.info(
            f"📊 系统指标报告 | 运行: {uptime:.2f}h | "
            f"已扫区块: {self.stats['blocks_scanned']} | "
            f"捕获动向: {self.stats['alerts_sent']}"
        )

if __name__ == "__main__":
    # 该脚本由 main.py 调用，此处留作测试
    pass
