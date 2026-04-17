import asyncio
import sys
from web3 import AsyncWeb3, AsyncHTTPProvider
from loguru import logger
from utils.config import load_config
from utils.db import db_manager
from services.price import PriceService
from services.analyzer import AnalyzerService
from eth_utils import to_checksum_address

ERC20_ABI = [
    {"anonymous": False, "inputs": [{"indexed": True, "name": "from", "type": "address"}, {"indexed": True, "name": "to", "type": "address"}, {"indexed": False, "name": "value", "type": "uint256"}], "name": "Transfer", "type": "event"},
    {"inputs": [{"name": "_owner", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "balance", "type": "uint256"}], "type": "function"},
    {"inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "type": "function"},
    {"inputs": [], "name": "symbol", "outputs": [{"name": "", "type": "string"}], "type": "function"}
]

class WhaleMonitor:
    def __init__(self):
        self.config = load_config()
        self.w3 = self._init_w3()
        self.assets = {}
        self.eth_whales = {w.address.lower(): w.label for w in self.config.monitoring.eth.whales}
        self.is_demo = "--demo" in sys.argv or self.config.system.get('demo_mode')

    def _init_w3(self):
        url = self.config.rpc.get('priority_url') or self.config.rpc['public_pool'][0]
        return AsyncWeb3(AsyncHTTPProvider(url))

    async def init_assets(self):
        if self.is_demo:
            logger.info("🛠 [DEMO] 激活极速模式：注入 Uniswap 路由")
            self.eth_whales["0x3fc91a3afd0031f48d4078395f4d30d4252fbb75"] = "Uniswap_Router"

        for t in self.config.monitoring.tokens:
            contract = self.w3.eth.contract(address=to_checksum_address(t.address), abi=ERC20_ABI)
            symbol, decimals = await asyncio.gather(
                contract.functions.symbol().call(),
                contract.functions.decimals().call()
            )
            whales = {w.address.lower(): w.label for w in t.whales}
            
            self.assets[t.address.lower()] = {
                "symbol": symbol, "decimals": decimals, "whales": whales,
                "threshold": 0.0 if self.is_demo else t.threshold, "contract": contract
            }
            logger.info(f"Loaded {symbol} Intelligence Layer.")

    async def run(self):
        await db_manager.init()
        await self.init_assets()
        logger.info("🚀 Elite Analysis Engine Online")

        last_block = await db_manager.get_last_block('Ethereum')
        if last_block == 0:
            last_block = await self.w3.eth.block_number

        while True:
            try:
                curr_block = await self.w3.eth.block_number
                if curr_block > last_block:
                    for b in range(last_block + 1, curr_block + 1):
                        await self.process_block(b)
                        await db_manager.update_last_block('Ethereum', b)
                    last_block = curr_block
                await asyncio.sleep(self.config.monitoring.scan_interval_ms / 1000)
            except Exception as e:
                logger.error(f"Engine heartbeat error: {e}")
                await asyncio.sleep(5)

    async def process_block(self, block_num):
        block = await self.w3.eth.get_block(block_num, full_transactions=True)
        logger.info(f"[BLOCK] {block_num} | Txs: {len(block.transactions)}")
        
        eth_price = await PriceService.get_price("eth")
        tasks = []

        # 1. 解析 ETH 动向
        for tx in block.transactions:
            src, dst = (tx['from'] or "").lower(), (tx['to'] or "").lower()
            if src in self.eth_whales or dst in self.eth_whales:
                val = float(AsyncWeb3.from_wei(tx['value'], 'ether'))
                if self.is_demo or val >= self.config.monitoring.eth.threshold:
                    tasks.append(self.send_elite_alert("ETH", val, eth_price, src, dst, await AnalyzerService.analyze_tx(self.w3, tx['hash'].hex(), src if src in self.eth_whales else dst), tx['hash'].hex()))

        # 2. 解析代币动向
        for addr, meta in self.assets.items():
            logs = await self.w3.eth.get_logs({
                "fromBlock": block_num, "toBlock": block_num, "address": to_checksum_address(addr)
            })
            if not logs: continue
            
            price = await PriceService.get_price(addr)
            for log in logs:
                try:
                    src, dst = "0x" + log['topics'][1].hex()[-40:], "0x" + log['topics'][2].hex()[-40:]
                    if src.lower() in meta['whales'] or dst.lower() in meta['whales']:
                        val = int(log['data'].hex(), 16) / (10 ** meta['decimals'])
                        if val >= meta['threshold']:
                            tasks.append(self.send_elite_alert(meta['symbol'], val, price, src, dst, await AnalyzerService.analyze_tx(self.w3, log['transactionHash'].hex(), src.lower() if src.lower() in meta['whales'] else dst.lower(), meta['contract']), log['transactionHash'].hex()))
                except: continue

        if tasks:
            await asyncio.gather(*tasks)

    async def send_elite_alert(self, symbol, val, price, src, dst, analysis, hash):
        usd_val = val * price
        usd_str = f"${usd_val:,.2f}"
        whale_label = self.eth_whales.get(src) or self.eth_whales.get(dst) or "重要大户"

        msg = (
            f"\n💎 [动向捕捉] {symbol} 🔥\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 目标: {whale_label}\n"
            f"⚡ 动作: {analysis['action']}\n"
            f"💰 金额: {val:,.2f} ({usd_str})\n"
            f"⛽ Gas: ${analysis['gas_cost_usd']:.2f}\n"
            f"📊 持仓: {analysis['post_balance']}\n"
            f"🔗 链接: https://etherscan.io/tx/{hash}\n"
            f"━━━━━━━━━━━━━━━━━━━━"
        )
        
        logger.warning(msg)
        await db_manager.save_tx({
            "hash": hash, "symbol": symbol, "action": analysis['action'],
            "amount": val, "usd_value": usd_val, "from": src, "to": dst
        })
