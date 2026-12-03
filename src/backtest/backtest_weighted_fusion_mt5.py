"""
加权融合引擎 - MT5真实历史数据回测

使用真实的XAUUSD历史数据，测试WeightedFusionEngine在实际市场中的表现
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import numpy as np
from datetime import datetime
from loguru import logger

from agents.weighted_fusion_engine import WeightedFusionEngine
from agents.signal_types import SignalType, create_signal


def load_historical_data(data_file: str = 'data/XAUUSD_H1_real.csv') -> pd.DataFrame:
    """加载MT5历史数据"""
    
    logger.info(f"📂 加载历史数据: {data_file}")
    
    data_path = Path(data_file)
    if not data_path.exists():
        logger.error(f"❌ 数据文件不存在: {data_path}")
        return None
    
    df = pd.read_csv(data_path)
    logger.info(f"✅ 数据加载成功: {len(df)} 条记录")
    logger.info(f"   时间范围: {df['timestamp'].iloc[0]} 至 {df['timestamp'].iloc[-1]}")
    logger.info(f"   价格范围: ${df['close'].min():.2f} - ${df['close'].max():.2f}")
    
    return df


def simulate_agent_signals(row: pd.DataFrame, market_context: dict) -> dict:
    """
    根据历史数据模拟Agent信号
    
    Args:
        row: 当前K线数据
        market_context: 市场环境上下文
    
    Returns:
        Dict[str, TradingSignal]
    """
    signals = {}
    
    # 1. TechnicalAgent - 基于技术指标
    close = row.get('close', 0)
    open_price = row.get('open', 0)
    high = row.get('high', 0)
    low = row.get('low', 0)
    
    # 简单趋势判断
    price_change = (close - open_price) / open_price * 100
    
    if price_change > 0.3:
        tech_signal = 'buy'
        tech_confidence = min(0.80, 0.50 + abs(price_change) / 10)
        tech_reasoning = f"价格上涨{price_change:.2f}%"
    elif price_change < -0.3:
        tech_signal = 'sell'
        tech_confidence = min(0.80, 0.50 + abs(price_change) / 10)
        tech_reasoning = f"价格下跌{abs(price_change):.2f}%"
    else:
        tech_signal = 'hold'
        tech_confidence = 0.60
        tech_reasoning = "价格震荡"
    
    signals['TechnicalAgent'] = create_signal(
        agent_name='TechnicalAgent',
        signal=tech_signal,
        confidence=tech_confidence,
        reasoning=tech_reasoning
    )
    
    # 2. FundamentalAgent - 简化版（实际应从宏观数据获取）
    # 这里用随机模拟，实际应接入真实宏观数据
    fund_bias = market_context.get('fundamental_bias', 0)
    
    if fund_bias > 0.3:
        fund_signal = 'buy'
        fund_confidence = 0.65 + fund_bias * 0.2
        fund_reasoning = "宏观偏向看涨"
    elif fund_bias < -0.3:
        fund_signal = 'sell'
        fund_confidence = 0.65 + abs(fund_bias) * 0.2
        fund_reasoning = "宏观偏向看跌"
    else:
        fund_signal = 'hold'
        fund_confidence = 0.60
        fund_reasoning = "宏观中性"
    
    signals['FundamentalAgent'] = create_signal(
        agent_name='FundamentalAgent',
        signal=fund_signal,
        confidence=min(0.85, fund_confidence),
        reasoning=fund_reasoning
    )
    
    # 3. SentimentAgent - 情绪分析（简化）
    vol_ratio = row.get('volume', 0) / max(market_context.get('avg_volume', 1), 1)
    
    if vol_ratio > 1.5:
        sent_signal = 'hold'
        sent_confidence = 0.80
        sent_reasoning = f"成交量异常({vol_ratio:.1f}x)，观望"
    else:
        sent_signal = 'hold'
        sent_confidence = 0.70
        sent_reasoning = "情绪中性"
    
    signals['SentimentAgent'] = create_signal(
        agent_name='SentimentAgent',
        signal=sent_signal,
        confidence=sent_confidence,
        reasoning=sent_reasoning
    )
    
    # 4. BreakoutPullbackAgent - 形态检测（简化）
    breakout_signal = 'hold'
    breakout_confidence = 0.50
    breakout_reasoning = "无形态确认"
    
    signals['BreakoutPullbackAgent'] = create_signal(
        agent_name='BreakoutPullbackAgent',
        signal=breakout_signal,
        confidence=breakout_confidence,
        reasoning=breakout_reasoning
    )
    
    # 5. RiskAgent - 风控检查
    signals['RiskAgent'] = create_signal(
        agent_name='RiskAgent',
        signal='hold',
        confidence=0.50,
        reasoning='风险检查通过',
        metadata={'veto': False}
    )
    
    return signals


def run_backtest(data_file: str = 'data/XAUUSD_H1_real.csv', 
                 start_date: str = None,
                 end_date: str = None,
                 sample_size: int = None):
    """
    运行历史回测
    
    Args:
        data_file: 数据文件路径
        start_date: 开始日期 (YYYY-MM-DD)
        end_date: 结束日期 (YYYY-MM-DD)
        sample_size: 采样数量（用于快速测试）
    """
    
    logger.info("="*80)
    logger.info("🚀 WeightedFusionEngine - MT5真实数据回测")
    logger.info("="*80)
    
    # 1. 加载数据
    df = load_historical_data(data_file)
    if df is None:
        return
    
    # 2. 过滤时间范围
    if start_date:
        df = df[df['timestamp'] >= start_date]
        logger.info(f"📅 过滤后开始日期: {start_date}")
    
    if end_date:
        df = df[df['timestamp'] <= end_date]
        logger.info(f"📅 过滤后结束日期: {end_date}")
    
    # 3. 采样（可选）
    if sample_size and sample_size < len(df):
        df = df.tail(sample_size).reset_index(drop=True)
        logger.info(f"📊 使用采样数据: {sample_size} 条")
    
    logger.info(f"\n📈 回测数据量: {len(df)} 条K线")
    
    # 4. 初始化融合引擎
    weighted_engine = WeightedFusionEngine(config={
        'base_threshold': 0.30,
        'min_threshold': 0.25,
        'max_threshold': 0.40
    })
    
    # 5. 回测统计
    total_bars = len(df)
    buy_signals = 0
    sell_signals = 0
    hold_signals = 0
    
    decisions_log = []
    
    logger.info(f"\n{'─'*80}")
    logger.info("开始回测...")
    logger.info(f"{'─'*80}")
    
    # 6. 逐条回测
    market_context = {
        'fundamental_bias': 0.0,
        'avg_volume': df['volume'].mean() if 'volume' in df.columns else 1000
    }
    
    for i, row in df.iterrows():
        # 模拟Agent信号
        signals = simulate_agent_signals(row, market_context)
        
        # 计算动态市场状态
        trend_strength = abs(row.get('close', 0) - row.get('open', 0)) / max(row.get('open', 1), 1) * 100
        volatility_ratio = row.get('volume', 0) / max(market_context['avg_volume'], 1)
        
        market_data = {
            'trend_strength': min(1.0, trend_strength / 2),  # 归一化到0-1
            'volatility_ratio': volatility_ratio,
            'atr': row.get('high', 0) - row.get('low', 0)
        }
        
        # 融合决策
        decision = weighted_engine.fuse_signals(signals, market_data)
        
        # 统计
        if decision.decision == SignalType.BUY:
            buy_signals += 1
        elif decision.decision == SignalType.SELL:
            sell_signals += 1
        else:
            hold_signals += 1
        
        # 记录（只记录交易信号）
        if decision.decision != SignalType.HOLD:
            decisions_log.append({
                'index': i,
                'timestamp': row.get('timestamp', ''),
                'close': row.get('close', 0),
                'decision': decision.decision.name,
                'confidence': decision.confidence,
                'reasoning': decision.reasoning[:80]
            })
        
        # 进度显示
        if (i + 1) % 100 == 0 or i == total_bars - 1:
            progress = (i + 1) / total_bars * 100
            logger.info(f"   进度: {i+1}/{total_bars} ({progress:.1f}%) - "
                       f"BUY:{buy_signals} SELL:{sell_signals} HOLD:{hold_signals}")
    
    # 7. 结果汇总
    logger.info(f"\n{'='*80}")
    logger.info("📊 回测结果汇总")
    logger.info(f"{'='*80}")
    
    trade_signals = buy_signals + sell_signals
    trade_rate = trade_signals / total_bars * 100 if total_bars > 0 else 0
    
    logger.info(f"\n总K线数: {total_bars}")
    logger.info(f"交易信号: {trade_signals} ({trade_rate:.2f}%)")
    logger.info(f"  ├─ BUY: {buy_signals} ({buy_signals/total_bars*100:.2f}%)")
    logger.info(f"  └─ SELL: {sell_signals} ({sell_signals/total_bars*100:.2f}%)")
    logger.info(f"HOLD信号: {hold_signals} ({hold_signals/total_bars*100:.2f}%)")
    
    # 估算每日信号数（假设H1数据）
    if 'timestamp' in df.columns:
        try:
            df['datetime'] = pd.to_datetime(df['timestamp'])
            days = (df['datetime'].max() - df['datetime'].min()).days
            if days > 0:
                daily_signals = trade_signals / days
                logger.info(f"\n日均信号数: {daily_signals:.2f} 个/天")
                logger.info(f"   目标: 5-10个/天")
                
                if 5 <= daily_signals <= 10:
                    logger.info(f"   ✅ 符合日内交易目标！")
                elif daily_signals < 5:
                    logger.info(f"   ⚠️  信号偏少，建议降低阈值")
                else:
                    logger.info(f"   ⚠️  信号偏多，建议提高阈值")
        except Exception as e:
            logger.warning(f"⚠️ 无法计算日均信号: {e}")
    
    # 8. 显示部分交易信号
    logger.info(f"\n{'─'*80}")
    logger.info("交易信号示例（前10个）:")
    logger.info(f"{'─'*80}")
    
    for log in decisions_log[:10]:
        logger.info(f"{log['timestamp']} | {log['decision']:<4} | "
                   f"置信度:{log['confidence']:.2%} | "
                   f"价格:${log['close']:.2f}")
        logger.info(f"   {log['reasoning']}")
    
    # 9. 引擎统计
    logger.info(f"\n{'='*80}")
    logger.info("📈 WeightedFusionEngine 统计:")
    logger.info(f"{'='*80}")
    stats = weighted_engine.get_stats()
    for key, value in stats.items():
        logger.info(f"   {key}: {value}")
    
    logger.info(f"\n{'='*80}")
    logger.info("✅ 回测完成!")
    logger.info(f"{'='*80}")
    
    return {
        'total_bars': total_bars,
        'buy_signals': buy_signals,
        'sell_signals': sell_signals,
        'hold_signals': hold_signals,
        'trade_rate': trade_rate,
        'decisions_log': decisions_log
    }


if __name__ == '__main__':
    # 配置日志
    logger.remove()
    logger.add(sys.stderr, level="INFO", 
              format="<green>{time:HH:mm:ss}</green> | <level>{message}</level>")
    
    # 运行回测
    result = run_backtest(
        data_file='data/XAUUSD_H1_real.csv',
        sample_size=500  # 先测试500条，快速验证
    )
    
    if result:
        print("\n" + "="*80)
        print("💡 结论与建议:")
        print("="*80)
        
        trade_rate = result['trade_rate']
        print(f"\n1. 信号频率: {trade_rate:.2f}%")
        
        if trade_rate >= 2:  # H1数据，2%约等于每日5个信号
            print("   ✅ 信号频率适合日内交易")
        else:
            print("   ⚠️  信号频率偏低，建议:")
            print("      • 降低base_threshold至0.25")
            print("      • 增加TechnicalAgent权重")
        
        print("\n2. 下一步:")
        print("   • 使用完整数据集回测（移除sample_size参数）")
        print("   • 添加盈亏计算和胜率统计")
        print("   • 与旧引擎对比回测结果")
        print("   • 实盘观察1周验证效果")
