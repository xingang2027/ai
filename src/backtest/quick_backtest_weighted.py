"""快速回测 - 简化版"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from loguru import logger
from agents.weighted_fusion_engine import WeightedFusionEngine
from agents.signal_types import SignalType, create_signal

# 配置日志
logger.remove()
logger.add(sys.stderr, level="INFO")

print("="*80)
print("🚀 快速回测 - WeightedFusionEngine")
print("="*80)

# 加载数据
print("\n📂 加载数据...")
df = pd.read_csv('data/XAUUSD_H1_real.csv')
print(f"✅ 加载成功: {len(df)} 条记录")

# 采样100条快速测试
df_sample = df.head(100)
print(f"📊 使用样本: 100条K线")

# 初始化引擎 - 测试不同阈值
thresholds = [0.20, 0.25, 0.30]

for threshold in thresholds:
    print(f"\n{'='*80}")
    print(f"🔍 测试阈值: {threshold}")
    print(f"{'='*80}")
    
    engine = WeightedFusionEngine(config={
        'base_threshold': threshold,
        'min_threshold': threshold - 0.05,
        'max_threshold': threshold + 0.10
    })

    # 回测
    buy_count = 0
    sell_count = 0
    hold_count = 0

    print("\n开始回测...")
    for i, row in df_sample.iterrows():
        # 简单信号模拟
        price_change = (row['close'] - row['open']) / row['open'] * 100
        
        if price_change > 0.3:
            tech_sig = create_signal('TechnicalAgent', 'buy', 0.65, '上涨')
        elif price_change < -0.3:
            tech_sig = create_signal('TechnicalAgent', 'sell', 0.65, '下跌')
        else:
            tech_sig = create_signal('TechnicalAgent', 'hold', 0.60, '震荡')
        
        signals = {
            'TechnicalAgent': tech_sig,
            'FundamentalAgent': create_signal('FundamentalAgent', 'hold', 0.60, '中性'),
            'SentimentAgent': create_signal('SentimentAgent', 'hold', 0.70, '中性'),
            'BreakoutPullbackAgent': create_signal('BreakoutPullbackAgent', 'hold', 0.50, '无'),
            'RiskAgent': create_signal('RiskAgent', 'hold', 0.50, 'OK', metadata={'veto': False})
        }
        
        market_data = {'trend_strength': 0.5, 'volatility_ratio': 1.0}
        decision = engine.fuse_signals(signals, market_data)
        
        if decision.decision == SignalType.BUY:
            buy_count += 1
        elif decision.decision == SignalType.SELL:
            sell_count += 1
        else:
            hold_count += 1

    # 结果
    trade_count = buy_count + sell_count
    total = len(df_sample)

    print(f"\n{'='*80}")
    print(f"📊 回测结果 (样本: {total}条)")
    print(f"{'='*80}")
    print(f"BUY信号:  {buy_count} ({buy_count/total*100:.1f}%)")
    print(f"SELL信号: {sell_count} ({sell_count/total*100:.1f}%)")
    print(f"HOLD信号: {hold_count} ({hold_count/total*100:.1f}%)")
    print(f"交易信号: {trade_count} ({trade_count/total*100:.1f}%)")

    # 估算每日信号（H1数据，24小时）
    daily_estimate = trade_count / (total / 24)
    print(f"\n预估日均信号: {daily_estimate:.1f} 个/天")
    print(f"目标范围: 5-10 个/天")

    if 5 <= daily_estimate <= 10:
        print("✅ 符合日内交易目标！")
    elif daily_estimate < 5:
        print("⚠️  信号偏少，建议降低阈值")
    else:
        print("⚠️  信号偏多，建议提高阈值")

    stats = engine.get_stats()
    print(f"\n引擎统计:")
    for k, v in stats.items():
        print(f"  {k}: {v}")

    print(f"\n{'='*80}")
    print(f"✅ 阈值 {threshold} 测试完成！")
    print(f"{'='*80}")
