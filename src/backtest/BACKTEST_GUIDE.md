# 📊 AI策略历史数据回测指南

**创建时间**: 2026-04-09  
**版本**: 1.0

---

## 🎯 回测系统概述

本回测系统用于验证AI交易策略在历史数据上的表现，帮助你：
- ✅ 评估策略盈利能力
- ✅ 分析风险指标
- ✅ 优化策略参数
- ✅ 避免过度拟合
- ✅ 建立交易信心

---

## 📁 文件结构

```
backtest/
├── backtest_engine.py      # 回测引擎核心
├── run_backtest.py         # 回测运行脚本
├── results/                # 回测结果输出目录
└── BACKTEST_GUIDE.md       # 本文档
```

---

## 🚀 快速开始

### 1. 基础回测（默认参数）

```bash
cd D:\AI交易
python backtest/run_backtest.py
```

这将：
- 使用 `data/XAUUSD_4H_training.csv` 全部数据
- 初始资金 $10,000
- 加载最新的AI模型
- 自动保存结果到 `backtest/results/`

---

### 2. 自定义回测

#### 指定数据范围
```bash
python backtest/run_backtest.py \
    --start-date 2025-01-01 \
    --end-date 2026-04-09
```

#### 调整初始资金
```bash
python backtest/run_backtest.py --capital 50000
```

#### 快速测试（采样1000条数据）
```bash
python backtest/run_backtest.py --sample-size 1000
```

#### 完整示例
```bash
python backtest/run_backtest.py \
    --data data/XAUUSD_4H_training.csv \
    --capital 10000 \
    --start-date 2025-06-01 \
    --end-date 2026-04-09 \
    --sample-size 2000
```

---

## 📋 命令行参数说明

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--data` | str | `data/XAUUSD_4H_training.csv` | 历史数据文件路径 |
| `--capital` | float | `10000.0` | 初始资金（美元） |
| `--start-date` | str | `None` | 回测开始日期 (YYYY-MM-DD) |
| `--end-date` | str | `None` | 回测结束日期 (YYYY-MM-DD) |
| `--lstm-model` | str | 最新LSTM模型 | LSTM模型路径 |
| `--cnn-model` | str | 最新CNN模型 | CNN模型路径 |
| `--ppo-model` | str | 最新PPO模型 | PPO模型路径 |
| `--sample-size` | int | `None` | 采样数据条数（快速测试） |

---

## 📊 回测结果解读

### 输出示例

```
======================================================================
📊 回测结果汇总
======================================================================

💰 资金表现:
   初始资金:     $10000.00
   最终资金:     $12350.50
   净收益:       $2350.50
   总收益率:     23.51%

📈 交易统计:
   总交易数:     45
   盈利交易:     28
   亏损交易:     17
   胜率:         62.22%
   平均盈利:     $320.50
   平均亏损:     $185.30
   盈利因子:     1.73
   平均持仓:     8.50 小时

⚠️ 风险指标:
   最大回撤:     -8.50%
   夏普比率:     1.25
   索提诺比率:   1.68
======================================================================
```

---

### 关键指标说明

#### 1. 资金表现指标

**总收益率 (Total Return)**
- 公式: `(最终资金 - 初始资金) / 初始资金 × 100%`
- 优秀: > 20%/年
- 良好: 10-20%/年
- 一般: < 10%/年

**净收益 (Net Profit)**
- 扣除所有亏损后的实际盈利
- 应为正值且稳定增长

---

#### 2. 交易统计指标

**胜率 (Win Rate)**
- 公式: `盈利交易数 / 总交易数 × 100%`
- 优秀: > 60%
- 良好: 50-60%
- 需优化: < 50%

**盈利因子 (Profit Factor)**
- 公式: `总盈利 / 总亏损`
- 优秀: > 2.0
- 良好: 1.5-2.0
- 临界: 1.0-1.5
- 亏损: < 1.0

**平均盈亏比**
- 公式: `平均盈利 / 平均亏损`
- 建议: > 1.5
- 理想: 2.0-3.0

---

#### 3. 风险指标

**最大回撤 (Max Drawdown)**
- 从最高点到最低点的最大跌幅
- 优秀: < 10%
- 良好: 10-20%
- 警戒: > 25%
- **重要**: 应小于你的心理承受能力

**夏普比率 (Sharpe Ratio)**
- 衡量风险调整后收益
- 优秀: > 1.5
- 良好: 1.0-1.5
- 一般: 0.5-1.0
- 差: < 0.5

**索提诺比率 (Sortino Ratio)**
- 类似夏普，但只考虑下行风险
- 通常高于夏普比率
- 优秀: > 2.0

---

## 🔍 回测最佳实践

### 1. 数据选择

#### 样本内 vs 样本外
```
总数据: 2020-01-01 ~ 2026-04-09

训练期（样本内）: 2020-01-01 ~ 2024-12-31
验证期（样本外）: 2025-01-01 ~ 2026-04-09
```

**原则**:
- ✅ 用训练期数据优化策略
- ✅ 用验证期数据检验泛化能力
- ❌ 不要用同一数据既训练又验证

---

### 2. 避免过度拟合

**警告信号**:
- ⚠️ 样本内表现极好，样本外很差
- ⚠️ 参数微小变化导致结果剧变
- ⚠️ 胜率异常高（> 80%）
- ⚠️ 交易次数过少（< 30笔）

**解决方案**:
- ✅ 使用滚动窗口回测
- ✅ 增加数据量（至少1000条K线）
- ✅ 简化策略逻辑
- ✅ 限制参数数量

---

### 3. 考虑交易成本

当前回测已包含：
- ✅ 点差（Spread）
- ✅ 滑点（Slippage）
- ⚠️ 手续费（需手动计算）

**估算手续费**:
```
黄金交易: 约 $3-5/手/单边
100笔交易 × 0.1手 × $4 × 2 = $80
```

---

### 4. 多周期验证

建议在不同时间段回测：
```bash
# 牛市期间
python backtest/run_backtest.py --start-date 2023-01-01 --end-date 2023-12-31

# 熊市期间
python backtest/run_backtest.py --start-date 2022-01-01 --end-date 2022-12-31

# 震荡市
python backtest/run_backtest.py --start-date 2024-01-01 --end-date 2024-06-30
```

**目标**: 策略应在各种市场环境下都能生存

---

## 📈 进阶用法

### 1. Python代码调用

```python
from backtest.backtest_engine import BacktestEngine
import pandas as pd

# 加载数据
df = pd.read_csv('data/XAUUSD_4H_training.csv')

# 创建引擎
engine = BacktestEngine(initial_capital=10000.0)

# 加载模型
engine.load_models(
    lstm_path='models/lstm_model_20260409_105848.pth',
    cnn_path='models/cnn_model_20260409_105952.pth',
    rl_path='models/ppo_model_20260409_110151.pth'
)

# 运行回测
results = engine.run_backtest(
    data=df.tail(2000),
    start_date='2025-01-01',
    end_date='2026-04-09'
)

# 保存结果
engine.save_results(results)
```

---

### 2. 参数优化循环

```python
# 测试不同的置信度阈值
for min_confidence in [0.5, 0.6, 0.7, 0.8]:
    engine.min_confidence = min_confidence
    results = engine.run_backtest(data=df)
    
    print(f"Confidence={min_confidence}: "
          f"Return={results['summary']['total_return_pct']:.2f}%, "
          f"WinRate={results['trade_statistics']['win_rate_pct']:.2f}%")
```

---

### 3. 对比不同模型版本

```python
# 旧模型
engine_old = BacktestEngine()
engine_old.load_models(
    lstm_path='models/lstm_model_20260404_025625.pth',
    ...
)
results_old = engine_old.run_backtest(data=df)

# 新模型
engine_new = BacktestEngine()
engine_new.load_models(
    lstm_path='models/lstm_model_20260409_105848.pth',
    ...
)
results_new = engine_new.run_backtest(data=df)

# 对比
print(f"旧模型收益: {results_old['summary']['total_return_pct']}%")
print(f"新模型收益: {results_new['summary']['total_return_pct']}%")
```

---

## ⚠️ 注意事项

### 1. 回测 ≠ 实盘

**回测优势**:
- ✅ 无心理压力
- ✅ 可快速迭代
- ✅ 成本低廉

**实盘差异**:
- ❌ 情绪影响决策
- ❌ 滑点可能更大
- ❌ 网络延迟
- ❌ 黑天鹅事件

**建议**: 回测盈利后，先用模拟账户测试1-2个月

---

### 2. 数据质量

**检查清单**:
- ✅ 数据完整性（无缺失K线）
- ✅ 时间连续性（无跳跃）
- ✅ 价格合理性（无异常值）
- ✅ 成交量合理

**清洗数据**:
```python
# 去除异常值
df = df[df['volume'] > 0]
df = df[df['close'] > 0]

# 填补缺失
df = df.fillna(method='ffill')
```

---

### 3. 幸存者偏差

**问题**: 只用当前存在的数据回测，忽略了已退市品种

**解决**: 
- 使用完整的历史数据库
- 包含已失效的交易机会

---

### 4. 前视偏差

**问题**: 使用了未来信息（如用收盘价决定开盘买入）

**解决**:
- ✅ 只用当前及之前的数据做决策
- ✅ 下一根K线才执行交易
- ✅ 回测引擎已处理此问题

---

## 📊 结果分析工具

### 1. 查看JSON结果

```python
import json

with open('backtest/results/backtest_results_XXX.json', 'r') as f:
    results = json.load(f)

# 查看权益曲线
equity_curve = results['equity_curve']

# 查看所有交易
trades = results['trades']
for trade in trades[:5]:  # 前5笔
    print(f"Trade {trade['trade_id']}: "
          f"{trade['direction']} ${trade['profit']:.2f}")
```

---

### 2. 可视化（待开发）

计划添加：
- 📈 权益曲线图
- 📊 月度收益热力图
- 📉 回撤曲线
- 🎯 交易分布图

---

## 🎯 回测检查清单

运行回测前确认：

- [ ] 数据文件存在且格式正确
- [ ] AI模型文件存在
- [ ] 回测时间段合理（至少6个月）
- [ ] 初始资金符合实际情况
- [ ] 已理解各项指标含义

回测完成后检查：

- [ ] 总收益率为正
- [ ] 胜率 > 50%
- [ ] 盈利因子 > 1.5
- [ ] 最大回撤 < 20%
- [ ] 交易次数 > 30笔
- [ ] 样本外验证通过

---

## 💡 常见问题

### Q1: 回测结果很好，实盘很差？

**可能原因**:
1. 过度拟合历史数据
2. 未考虑交易成本
3. 市场环境变化
4. 情绪影响执行

**解决**:
- 增加样本外测试
- 降低预期收益
- 严格执行纪律

---

### Q2: 如何提高回测速度？

**方法**:
```bash
# 1. 减少数据量
python backtest/run_backtest.py --sample-size 1000

# 2. 不加载AI模型（测试逻辑）
# 修改代码跳过模型加载

# 3. 并行回测多个参数
# 使用multiprocessing
```

---

### Q3: 回测需要多少数据？

**建议**:
- 最少: 500条K线
- 推荐: 2000-5000条K线
- 理想: 10000+条K线

**时间跨度**:
- 短线策略: 至少3-6个月
- 中线策略: 至少1-2年
- 长线策略: 至少3-5年

---

### Q4: 如何判断策略是否有效？

**标准**:
1. ✅ 样本内外都盈利
2. ✅ 多个时间段都有效
3. ✅ 参数敏感性低
4. ✅ 逻辑合理可解释
5. ✅ 风险可控

---

## 📚 相关资源

- [回测引擎代码](backtest_engine.py)
- [运行脚本](run_backtest.py)
- [性能监控](../utils/performance_monitor.py)
- [模型优化指南](../MODEL_WEIGHT_OPTIMIZATION_GUIDE.md)

---

## 🔄 更新日志

**v1.0 (2026-04-09)**
- ✅ 基础回测引擎
- ✅ AI模型集成
- ✅ 完整绩效指标
- ✅ JSON结果导出
- ⏳ 可视化报告（待开发）
- ⏳ 参数优化器（待开发）
- ⏳ 蒙特卡洛模拟（待开发）

---

*最后更新: 2026-04-09*  
*作者: AI Trading System*
