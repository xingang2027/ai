# 策略库历史回测指南

## 📊 概述

本系统可以对10个专业策略进行批量历史回测，帮助您：
- 评估各策略在历史数据上的表现
- 对比不同策略的风险收益特征
- 选择最适合当前市场的策略
- 优化策略参数配置

---

## 🎯 可用策略（10个）

### 基础策略
1. **趋势跟踪策略** (trend_following)
2. **均值回归策略** (mean_reversion)
3. **突破策略** (breakout)
4. **保守策略** (conservative)

### 高级策略
5. **剥头皮策略** (scalping)
6. **动量策略** (momentum)
7. **网格交易策略** (grid_trading)
8. **新闻交易策略** (news_trading)
9. **波段交易策略** (swing_trading)
10. **对冲策略** (hedging)

---

## 🔧 回测方法

### 方法1: 使用现有回测工具（推荐）

系统已经有多个回测脚本可以使用：

#### A. 快速实盘回测
```bash
.\.venv\Scripts\python.exe backtest\fast_live_backtest.py
```

**特点**:
- 使用真实MT5历史数据
- 模拟实盘环境
- 速度快，结果准确

**修改策略参数**:
编辑 `backtest/fast_live_backtest.py` 中的配置部分：

```python
# 示例：测试趋势跟踪策略
config = {
    'stop_loss_points': 150,
    'take_profit_points': 300,
    'position_size': 0.05,
    'use_trailing_stop': True
}
```

#### B. 动态ATR回测
```bash
.\.venv\Scripts\python.exe backtest\dynamic_atr_backtest.py
```

**特点**:
- 基于ATR动态调整止损止盈
- 适应不同波动性
- 适合震荡市场

#### C. 实盘策略回测
```bash
.\.venv\Scripts\python.exe backtest\live_strategy_backtest.py
```

**特点**:
- 完整的实盘逻辑模拟
- 包含滑点、点差等实际因素
- 最接近真实交易

---

### 方法2: 手动逐个策略回测

由于回测引擎需要适配，建议按以下步骤进行：

#### 步骤1: 准备回测脚本

创建文件 `backtest/test_single_strategy.py`:

```python
"""测试单个策略的回测"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest.fast_live_backtest import FastLiveBacktest

# 选择要测试的策略
STRATEGY_CONFIGS = {
    'trend_following': {
        'stop_loss_points': 150,
        'take_profit_points': 300,
        'position_size': 0.05,
        'use_trailing_stop': True
    },
    'mean_reversion': {
        'stop_loss_points': 80,
        'take_profit_points': 150,
        'position_size': 0.06,
        'use_trailing_stop': False
    },
    # ... 添加其他策略配置
}

def test_strategy(strategy_name, config):
    """测试单个策略"""
    print(f"\n{'='*60}")
    print(f"测试策略: {strategy_name}")
    print(f"{'='*60}")
    
    backtest = FastLiveBacktest()
    result = backtest.run(config)
    
    if result:
        print(f"✅ 回测完成")
        print(f"   总交易: {result.get('total_trades', 0)}")
        print(f"   胜率: {result.get('win_rate', 0):.2%}")
        print(f"   总盈亏: ${result.get('total_pnl', 0):.2f}")
    
    return result

if __name__ == '__main__':
    # 测试所有策略
    for name, config in STRATEGY_CONFIGS.items():
        test_strategy(name, config)
```

#### 步骤2: 运行回测

```bash
.\.venv\Scripts\python.exe backtest\test_single_strategy.py
```

---

### 方法3: 使用Web界面查看实时表现

如果您已经让系统运行一段时间，可以直接在Web界面查看：

1. 打开 http://localhost:5000
2. 滚动到 "Self-Improving Agent - 自我改进系统" 面板
3. 查看 "策略库管理" 部分
4. 每个策略卡片显示实时统计数据：
   - 总交易数
   - 胜率
   - 平均盈亏
   - 激活次数

---

## 📈 关键指标解读

### 基本指标

| 指标 | 说明 | 优秀标准 |
|------|------|---------|
| **胜率** (Win Rate) | 盈利交易占比 | >55% |
| **总盈亏** (Total P&L) | 累计盈亏金额 | 正值且稳定增长 |
| **平均盈亏** (Avg P&L) | 平均每笔盈亏 | >$10 |
| **最大盈利** (Max Profit) | 单笔最大盈利 | 越大越好 |
| **最大亏损** (Max Loss) | 单笔最大亏损 | 越小越好 |

### 风险指标

| 指标 | 说明 | 优秀标准 |
|------|------|---------|
| **Sharpe Ratio** | 风险调整后收益 | >1.0 |
| **最大回撤** (Max DD) | 最大资金跌幅 | <15% |
| **盈利因子** (Profit Factor) | 总盈利/总亏损 | >1.5 |
| **恢复因子** (Recovery Factor) | 总盈利/最大回撤 | >2.0 |

---

## 🎯 策略选择建议

### 根据回测结果选择

#### 保守型投资者
优先选择：
- ✅ 胜率高 (>60%)
- ✅ 回撤小 (<10%)
- ✅ Sharpe > 1.5

**推荐策略**:
- 保守策略
- 对冲策略
- 均值回归策略

#### 平衡型投资者
优先选择：
- ✅ 盈亏比好 (1:2以上)
- ✅ 稳定性强
- ✅ Sharpe > 1.0

**推荐策略**:
- 趋势跟踪策略
- 动量策略
- 波段交易策略

#### 激进型投资者
优先选择：
- ✅ 盈利潜力大
- ✅ 可承受较大回撤
- ✅ 交易频率高

**推荐策略**:
- 剥头皮策略
- 新闻交易策略
- 网格交易策略

---

## 📊 回测报告分析

### 查看JSON报告

回测完成后会生成JSON报告：
```
backtest/results/strategy_library_backtest_YYYYMMDD_HHMMSS.json
```

**包含内容**:
- 所有策略的详细统计
- 各项指标排名
- 综合评分
- 策略推荐

### 查看CSV报告

同时生成CSV文件便于Excel分析：
```
backtest/results/strategy_library_backtest_YYYYMMDD_HHMMSS.csv
```

**可以用Excel**:
- 排序筛选
- 制作图表
- 深度分析

---

## 💡 最佳实践

### 1. 多周期回测

不要只测试一个时间段：
- **短期**: 30天（近期表现）
- **中期**: 90天（季度表现）
- **长期**: 180天+（半年以上）

**原因**: 市场条件会变化，需要验证策略的适应性

### 2. 多品种测试

如果可能，在不同品种上测试：
- XAUUSD（黄金）
- EURUSD（欧元）
- GBPUSD（英镑）

**目的**: 验证策略的普适性

### 3. 参数敏感性分析

对关键参数进行微调：
- 止损点数 ±20%
- 止盈点数 ±20%
- 仓位大小 ±0.01

**目标**: 找到最优参数区间，避免过拟合

### 4. 样本外验证

将数据分为两部分：
- **训练集** (70%): 用于优化参数
- **测试集** (30%): 用于验证效果

**原则**: 测试集表现必须与训练集接近

---

## ⚠️ 注意事项

### 回测局限性

1. **过度拟合风险**
   - 问题: 针对历史数据优化太好
   - 解决: 保持参数简洁，样本外验证

2. **未来函数**
   - 问题: 使用了当时不知道的信息
   - 解决: 确保回测逻辑符合实盘

3. **滑点和点差**
   - 问题: 回测未考虑实际交易成本
   - 解决: 加入合理的滑点和点差假设

4. **流动性假设**
   - 问题: 假设随时可以成交
   - 解决: 避开低流动性时段

### 从回测到实盘

回测良好 ≠ 实盘成功

**过渡步骤**:
1. ✅ 回测验证（至少100笔交易）
2. ✅ 模拟盘测试（1-2周）
3. ✅ 小仓位实盘（0.01手，2-4周）
4. ✅ 逐步增加仓位

---

## 🔍 常见问题

### Q1: 为什么回测和实盘表现差异大？

**可能原因**:
- 滑点和点差未充分考虑
- 市场流动性变化
- 策略过度拟合历史数据
- 心理因素影响实盘执行

**解决方法**:
- 增加回测的交易成本假设
- 简化策略，减少参数
- 进行样本外验证
- 严格执行回测时的规则

### Q2: 如何选择最优策略？

**综合考虑**:
1. 回测表现（权重40%）
2. 策略逻辑合理性（权重30%）
3. 个人风险偏好（权重20%）
4. 当前市场状态（权重10%）

**不要只看单一指标**，要综合评估。

### Q3: 多久重新回测一次？

**建议频率**:
- 市场结构变化时
- 策略表现持续下滑时
- 每月例行检查
- 添加新策略时

---

## 📞 技术支持

如遇到问题：
1. 检查回测日志
2. 验证数据完整性
3. 确认策略参数合理
4. 联系开发团队

---

**祝您回测顺利，找到最适合的策略！** 💰📈

*最后更新: 2026-04-11*
