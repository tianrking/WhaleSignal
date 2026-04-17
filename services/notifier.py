import httpx
from loguru import logger


class Notifier:
    """Unified notification dispatcher for Telegram and Discord."""

    def __init__(self, telegram_token: str = "", telegram_chat_id: str = "",
                 discord_webhook_url: str = ""):
        self.telegram_enabled = bool(telegram_token and telegram_chat_id)
        self.discord_enabled = bool(discord_webhook_url)
        self.telegram_token = telegram_token
        self.telegram_chat_id = telegram_chat_id
        self.discord_webhook_url = discord_webhook_url

        if self.telegram_enabled:
            logger.info("Telegram notifications enabled")
        if self.discord_enabled:
            logger.info("Discord notifications enabled")

    async def send(self, symbol: str, label: str, action: str, amount: float,
                   usd_value: float, gas_cost_usd: float, post_balance: str,
                   tx_hash: str):
        """Send alert to all configured channels."""
        tasks = []
        if self.telegram_enabled:
            tasks.append(self._send_telegram(
                symbol, label, action, amount, usd_value, gas_cost_usd, post_balance, tx_hash
            ))
        if self.discord_enabled:
            tasks.append(self._send_discord(
                symbol, label, action, amount, usd_value, gas_cost_usd, post_balance, tx_hash
            ))
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _send_telegram(self, symbol, label, action, amount, usd_value,
                             gas_cost_usd, post_balance, tx_hash):
        url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
        text = (
            f"<b>Whale Alert: {symbol}</b>\n"
            f"Target: <code>{label}</code>\n"
            f"Action: {action}\n"
            f"Amount: {amount:,.2f} (${usd_value:,.2f})\n"
            f"Gas: ${gas_cost_usd:.2f}\n"
            f"Balance: {post_balance}\n"
            f'<a href="https://etherscan.io/tx/{tx_hash}">View on Etherscan</a>'
        )
        payload = {
            "chat_id": self.telegram_chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json=payload, timeout=10)
                if resp.status_code != 200:
                    logger.error(f"Telegram error: {resp.status_code} {resp.text[:200]}")
        except Exception as e:
            logger.error(f"Telegram send failed: {e}")

    async def _send_discord(self, symbol, label, action, amount, usd_value,
                            gas_cost_usd, post_balance, tx_hash):
        embed = {
            "title": f"Whale Alert: {symbol}",
            "color": 0xFFD700,
            "fields": [
                {"name": "Target", "value": label, "inline": True},
                {"name": "Action", "value": action, "inline": True},
                {"name": "Amount", "value": f"{amount:,.2f} (${usd_value:,.2f})", "inline": False},
                {"name": "Gas", "value": f"${gas_cost_usd:.2f}", "inline": True},
                {"name": "Balance", "value": str(post_balance), "inline": True},
                {"name": "TX", "value": f"[View on Etherscan](https://etherscan.io/tx/{tx_hash})", "inline": False}
            ],
            "timestamp": __import__("datetime").datetime.utcnow().isoformat()
        }
        payload = {"embeds": [embed]}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(self.discord_webhook_url, json=payload, timeout=10)
                if resp.status_code not in (200, 204):
                    logger.error(f"Discord error: {resp.status_code} {resp.text[:200]}")
        except Exception as e:
            logger.error(f"Discord send failed: {e}")


import asyncio
