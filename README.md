# WhaleSignal

这是一个基于 Python 异步架构构建的专业级区块链监控工具。

## 🚀 快速启动

### 1. 环境准备
系统已为您配置好虚拟环境 (`venv`)。

### 2. 配置文件
所有的设置均在根目录的 `config.json` 中：
*   `rpc.priority_url`: 建议使用你的 Alchemy 链接。
*   `monitoring.tokens`: 在此添加不同币种及其对应的大户。

### 3. 运行命令
*   **演示模式 (验证系统)**：
    ```bash
    ./venv/bin/python3 main.py --demo
    ```
*   **生产模式 (真实大户监控)**：
    ```bash
    ./venv/bin/python3 main.py
    ```

## 📂 项目结构
*   `main.py`: 程序入口。
*   `monitor/engine.py`: 核心扫描引擎。
*   `services/price.py`: 实时价格获取服务。
*   `utils/config.py`: 强类型配置校验。

## 🛠 维护说明
*   **增加大户**: 直接修改 `config.json` 中的 `whales` 列表，保存后重启。
*   **查看日志**: 程序运行时会在终端实时显示美化的 `loguru` 日志。

---
