import asyncio
import sys
from monitor.framework import MonitoringFramework
from utils.config import load_config
from loguru import logger

# Load .env file if present (for API keys and secrets)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


async def main():
    framework = MonitoringFramework()

    try:
        await framework.initialize()
        await framework.run_forever()
    except Exception as e:
        logger.critical(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    config = load_config()
    log_level = config.system.log_level.upper()

    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{message}</cyan>",
        level=log_level
    )
    logger.add("whale_monitor.log", rotation="10 MB")

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.warning("Monitor stopped by user.")
