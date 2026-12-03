# 🚀 AI策略回测 - 快速开始

## 📋 概述

AI策略回测系统可以帮你：
- ✅ 在历史数据上验证策略
- ✅ 计算完整的绩效指标
- ✅ 优化策略参数
- ✅ 评估风险收益比

---

## 💡 使用方法

### 方法1: 命令行运行（推荐）

```bash
cd D:\AI交易

# 基础回测（使用全部数据）
python backtest/run_backtest.py

# 指定时间范围
python backtest/run_backtest.py --start-date 2025-01-01 --end-date 2026-04-09

# 快速测试（采样500条）
python backtest/run_backtest.py --sample-size 500

# 自定义资金
python backtest/run_backtest.py --capital 50000
```

---

### 方法2: Python代码调用

```python
from backtest.backtest_engine import BacktestEngine
import pandas as pd

# 1. 加载数据
df = pd.read_csv('data/XAUUSD_4H_training.csv')

# 2. 创建回测引擎
engine = BacktestEngine(initial_capital=10000.0)

# 3. 加载AI模型
engine.load_models(
    lstm_path='models/lstm_model_20260409_105848.pth',
    cnn_path='models/cnn_model_20260409_105952.pth',
    rl_path='models/ppo_model_20260409_110151.pth'
)

# 4. 运行回测
results = engine.run_backtest(
    data=df.tail(2000),  # 使用最近2000条数据
    start_date=None,
    end_date=None
)

# 5. 保存结果
if 'error' not in results:
    engine.save_results(results)
    print("✅ 回测完成！")
```

---

## 📊 回测结果解读

### 关键指标

| 指标 | 优秀 | 良好 | 需优化 |
|------|------|------|--------|
| **总收益率** | > 20%/年 | 10-20% | < 10% |
| **胜率** | > 60% | 50-60% | < 50% |
| **盈利因子** | > 2.0 | 1.5-2.0 | < 1.5 |
| **最大回撤** | < 10% | 10-20% | > 25% |
| **夏普比率** | > 1.5 | 1.0-1.5 | < 1.0 |
| **交易次数** | > 50 | 30-50 | < 30 |

---

## ⚠️ 当前限制

**已知问题**:
- 特征提取需要足够的数据点（至少20条K线）
- 当前版本使用简化的交易逻辑
- 未完全集成AI模型的复杂预测

**建议**:
- 使用较大的数据集（至少1000条K线）
- 先理解回测原理，再逐步优化
- 结合实盘小资金验证

---

## 📁 文件位置

所有回测相关文件都在：
```
D:\AI交易\backtest\
├── backtest_engine.py      # 回测引擎核心
├── run_backtest.py         # 运行脚本
├── BACKTEST_GUIDE.md       # 完整指南
├── QUICK_START.md          # 本文档
└── results/                # 回测结果输出
```

---

## 🔍 查看详细文档

- [完整回测指南](BACKTEST_GUIDE.md) - 详细说明和最佳实践
- [回测引擎代码](backtest_engine.py) - 源码实现
- [运行脚本](run_backtest.py) - 命令行工具

---

## 💡 下一步

1. **阅读完整指南**: [BACKTEST_GUIDE.md](BACKTEST_GUIDE.md)
2. **运行示例回测**: `python backtest/run_backtest.py --sample-size 1000`
3. **分析结果**: 查看 `backtest/results/` 目录的JSON文件
4. **优化策略**: 根据回测结果调整参数
5. **实盘验证**: 用小资金在模拟账户测试

---

*最后更新: 2026-04-09*
