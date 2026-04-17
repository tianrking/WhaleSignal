import asyncio
import sys
from monitor.framework import MonitoringFramework
from loguru import logger

async def main():
    # 初始化框架
    framework = MonitoringFramework()
    
    try:
        # 预加载资产和数据库
        await framework.initialize()
        
        # 启动主循环
        await framework.run_forever()
        
    except Exception as e:
        logger.critical(f"框架致命错误: {e}")
        sys.exit(1)

if __name__ == "__main__":
    # 配置 Loguru 日志格式
    logger.remove()
    logger.add(sys.stderr, format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{message}</cyan>", level="INFO")
    logger.add("whale_monitor.log", rotation="10 MB")

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.warning("监控已手动停止。")
