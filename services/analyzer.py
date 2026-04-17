from web3 import AsyncWeb3
from services.price import PriceService
from loguru import logger
import asyncio

class AnalyzerService:
    @staticmethod
    async def analyze_tx(w3: AsyncWeb3, tx_hash: str, whale_addr: str, token_contract=None):
        try:
            # 1. 获取回执 (带重试逻辑确保 Gas 数据加载)
            receipt = None
            for _ in range(3):
                receipt = await w3.eth.get_transaction_receipt(tx_hash)
                if receipt: break
                await asyncio.sleep(1)
            
            if not receipt:
                return {"action": "Transfer", "gas_cost_usd": 0, "post_balance": "N/A"}

            # 2. 获取实时 ETH 价格
            eth_price = await PriceService.get_price("eth")
            
            # 3. 计算 Gas 成本
            # EIP-1559 兼容性处理
            gas_used = receipt.get('gasUsed', 0)
            effective_gas_price = receipt.get('effectiveGasPrice', 0)
            if effective_gas_price == 0:
                tx_data = await w3.eth.get_transaction(tx_hash)
                effective_gas_price = tx_data.get('gasPrice', 0)
                
            gas_cost_eth = (gas_used * effective_gas_price) / 1e18
            gas_cost_usd = float(gas_cost_eth) * eth_price
            
            # 4. 识别 Swap
            swap_topic = "0xc4202136e0a91176bc5419918231362e92c30089e9bb1a18204b081691238d2f"
            is_swap = any(log['topics'][0].hex() == swap_topic for log in receipt['logs'] if log.get('topics'))
            
            # 5. 获取余额
            post_balance = "N/A"
            if token_contract:
                bal = await token_contract.functions.balanceOf(w3.to_checksum_address(whale_addr)).call()
                decimals = await token_contract.functions.decimals().call()
                post_balance = f"{bal / (10 ** decimals):,.2f}"
            else:
                bal = await w3.eth.get_balance(w3.to_checksum_address(whale_addr))
                post_balance = f"{bal / 1e18:,.4f} ETH"

            return {
                "action": "Swap (交易)" if is_swap else "Transfer (转账)",
                "gas_cost_usd": gas_cost_usd,
                "post_balance": post_balance
            }
        except Exception as e:
            logger.error(f"分析失败 {tx_hash}: {e}")
            return {"action": "Unknown", "gas_cost_usd": 0, "post_balance": "Error"}
