# WhaleSignal 使用手册

这是一个工业级的区块链大户情报框架。通过本框架，你可以实现对“任意代币”+“指定大户”的毫秒级追踪。

## 🚀 启动与测试

### 1. 极速 Demo 模式 (验证系统)
自动监控 Uniswap 流量中心，几秒内即可看到大量真实报警：
```bash
cd /root/OMG
./venv/bin/python3 main.py --demo
```

### 2. 正式大户监控 (生产环境)
只监控 `config.json` 中配置的目标：
```bash
./venv/bin/python3 main.py
```

---

## 🛠 配置玩法 (config.json)

### A. 监控一个新代币
在 `assets` 数组中增加一项即可：
```json
{
  "symbol": "PEPE",
  "address": "0x6982508145454ce325ddbe47a25d4ec3d2311933",
  "threshold": 1000000,
  "whales": [
    { "address": "0x...", "label": "PEPE巨鲸" }
  ]
}
```
*提示：框架会自动识别 PEPE 的精度，你只需填地址和想要报警的金额。*

### B. 调整性能
*   `scan_interval_ms`: 扫描区块的间隔。如果你用的是 Alchemy，可以设为 `3000` (3秒)。
*   `metrics_interval_blocks`: 系统每隔多少个块向你汇报一次“健康进度”。

---

## 💎 高级功能说明

1.  **断点续传**: 系统会自动记录扫描到的区块。如果你关机重启，它会从上次漏掉的地方开始补课。
2.  **交易解剖**:
    *   **动作识别**: 自动判断大户是在 `Swap (交易)`、`卖出` 还是 `买入`。
    *   **持仓快照**: 每条报警都会显示大户当前的“变动后持仓”，让你知道他的仓位变化。
    *   **Gas 计算**: 显示大户这笔操作花了多少美元。
3.  **多节点容错**: 优先尝试 `priority_url`，如果挂了会自动去 `public_pool` 轮询。

---

## 📂 数据查询
如果你想查看抓到的历史记录，可以使用 SQL：
```bash
sqlite3 data/whale_monitor.db "SELECT * FROM transactions;"
```

---
