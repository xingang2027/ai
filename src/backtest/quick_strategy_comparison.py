"""
策略库快速对比测试

⚠️⚠️⚠️ 重要警告 ⚠️⚠️⚠️
本脚本当前使用随机入场信号生成交易数据。
输出的"胜率排名"、"总盈亏排名"等指标完全基于随机数据，
不代表任何策略的真实表现。
请勿依据本脚本的结果进行策略选择或参数调优。
⚠️⚠️⚠️

不使用复杂的AI模型，直接基于策略参数进行简单回测
快速评估10个策略的基本表现
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.self_improving_agent import SelfImprovingAgent
from loguru import logger
import pandas as pd
import numpy as np


WARNING_TEXT = """
⚠️⚠️⚠️ 重要警告 ⚠️⚠️⚠️
本脚本当前使用随机入场信号生成交易数据。
输出的"胜率排名"、"总盈亏排名"等指标完全基于随机数据，
不代表任何策略的真实表现。
请勿依据本脚本的结果进行策略选择或参数调优。
"""


def simple_backtest_strategy(strategy_name, strategy_config, data):
    """
    简化版策略回测
    
    Args:
        strategy_name: 策略名称
        strategy_config: 策略配置
        data: K线数据DataFrame
        
    Returns:
        回测结果字典
    """
    params = strategy_config['params']
    
    # 提取参数
    sl_points = params.get('stop_loss_points', 100)
    tp_points = params.get('take_profit_points', 200)
    position_size = params.get('position_size', 0.05)
    use_trailing = params.get('trailing_stop', False)
    
    # 简化假设：点值 $0.1/点 (XAUUSD)
    point_value = 0.1
    
    # 初始化
    capital = 10000.0
    trades = []
    in_position = False
    entry_price = 0
    position_type = None  # 'buy' or 'sell'
    
    # 遍历数据（简化：每隔N根K线检查一次）
    step = max(1, len(data) // 100)  # 最多测试100个时间点
    
    for i in range(0, len(data) - 1, step):
        if in_position:
            current_price = data.iloc[i]['close']
            
            # 计算盈亏点数
            if position_type == 'buy':
                pnl_points = (current_price - entry_price) / 0.01
            else:
                pnl_points = (entry_price - current_price) / 0.01
            
            # 检查止损止盈
            hit_sl = False
            hit_tp = False
            
            if position_type == 'buy':
                if pnl_points <= -sl_points:
                    hit_sl = True
                elif pnl_points >= tp_points:
                    hit_tp = True
            else:
                if pnl_points <= -sl_points:
                    hit_sl = True
                elif pnl_points >= tp_points:
                    hit_tp = True
            
            # 平仓
            if hit_sl or hit_tp:
                pnl_usd = pnl_points * point_value * position_size * 100  # 简化计算
                capital += pnl_usd
                
                trades.append({
                    'type': position_type,
                    'entry': entry_price,
                    'exit': current_price,
                    'pnl_points': pnl_points,
                    'pnl_usd': pnl_usd,
                    'result': 'win' if pnl_usd > 0 else 'loss',
                    'reason': 'SL' if hit_sl else 'TP'
                })
                
                in_position = False
        
        else:
            # 简化入场逻辑：随机入场（仅用于演示）
            # 实际应该根据策略信号
            if np.random.random() < 0.3:  # 30%概率入场
                in_position = True
                entry_price = data.iloc[i]['close']
                position_type = np.random.choice(['buy', 'sell'])
    
    # 计算统计
    total_trades = len(trades)
    if total_trades == 0:
        return {
            'strategy': strategy_name,
            'total_trades': 0,
            'win_rate': 0,
            'total_pnl': 0,
            'avg_pnl': 0,
            'max_drawdown': 0
        }
    
    winning_trades = [t for t in trades if t['result'] == 'win']
    losing_trades = [t for t in trades if t['result'] == 'loss']
    
    win_rate = len(winning_trades) / total_trades
    total_pnl = sum(t['pnl_usd'] for t in trades)
    avg_pnl = total_pnl / total_trades
    
    # 计算最大回撤（简化）
    equity_curve = [capital]
    running_capital = capital
    for t in reversed(trades):
        running_capital -= t['pnl_usd']
        equity_curve.append(running_capital)
    
    peak = max(equity_curve)
    drawdowns = [(peak - v) / peak for v in equity_curve]
    max_drawdown = max(drawdowns) if drawdowns else 0
    
    return {
        'strategy': strategy_name,
        'best_regime': strategy_config.get('best_regime', 'unknown'),
        'total_trades': total_trades,
        'winning_trades': len(winning_trades),
        'losing_trades': len(losing_trades),
        'win_rate': win_rate,
        'total_pnl': total_pnl,
        'avg_pnl': avg_pnl,
        'max_profit': max([t['pnl_usd'] for t in trades]) if trades else 0,
        'max_loss': min([t['pnl_usd'] for t in trades]) if trades else 0,
        'max_drawdown': max_drawdown,
        'params': params
    }


def main():
    """主函数"""
    print(WARNING_TEXT)
    print("="*80)
    print("🎯 策略库快速对比测试")
    print("="*80)
    
    # 初始化Self-Improving Agent获取策略库
    agent = SelfImprovingAgent()
    agent.initialize_strategy_library()
    
    strategies = agent.strategy_library
    
    print(f"\n📋 找到 {len(strategies)} 个策略:")
    for sid, s in strategies.items():
        print(f"   • {s['name']:15s} - SL:{s['params']['stop_loss_points']:3d}点 | "
              f"TP:{s['params']['take_profit_points']:3d}点 | "
              f"仓位:{s['params']['position_size']:.2f}手")
    
    # 生成模拟数据（实际应该从MT5加载）
    print("\n📥 生成模拟市场数据...")
    np.random.seed(42)
    n_bars = 1000
    prices = [4500 + np.random.randn() * 10 for _ in range(n_bars)]
    for i in range(1, n_bars):
        prices[i] = prices[i-1] + np.random.randn() * 5
    
    data = pd.DataFrame({
        'timestamp': pd.date_range('2026-01-01', periods=n_bars, freq='h'),
        'open': prices,
        'high': [p + abs(np.random.randn()) * 3 for p in prices],
        'low': [p - abs(np.random.randn()) * 3 for p in prices],
        'close': prices,
        'volume': np.random.randint(100, 1000, n_bars)
    })
    
    print(f"✅ 生成 {len(data)} 条K线数据")
    
    # 回测所有策略
    print("\n" + "="*80)
    print("🚀 开始批量回测")
    print("="*80)
    
    results = {}
    for sid, strategy in strategies.items():
        print(f"\n⚙️  回测: {strategy['name']}...")
        result = simple_backtest_strategy(sid, strategy, data)
        results[sid] = result
        
        print(f"   交易数: {result['total_trades']:3d} | "
              f"胜率: {result['win_rate']:5.1%} | "
              f"盈亏: ${result['total_pnl']:8.2f} | "
              f"平均: ${result['avg_pnl']:7.2f}")
    
    # 生成对比报告
    print("\n" + "="*80)
    print("📊 策略对比报告")
    print("="*80)
    
    # 按胜率排序
    by_win_rate = sorted(results.items(), key=lambda x: x[1]['win_rate'], reverse=True)
    print("\n🏆 胜率排名:")
    for rank, (sid, r) in enumerate(by_win_rate[:5], 1):
        print(f"   {rank}. {r['strategy']:15s} - 胜率: {r['win_rate']:6.1%} | "
              f"交易: {r['total_trades']:3d} | 盈亏: ${r['total_pnl']:8.2f}")
    
    # 按总盈亏排序
    by_pnl = sorted(results.items(), key=lambda x: x[1]['total_pnl'], reverse=True)
    print("\n💰 总盈亏排名:")
    for rank, (sid, r) in enumerate(by_pnl[:5], 1):
        print(f"   {rank}. {r['strategy']:15s} - 盈亏: ${r['total_pnl']:8.2f} | "
              f"胜率: {r['win_rate']:6.1%} | 平均: ${r['avg_pnl']:7.2f}")
    
    # 按回撤排序
    by_dd = sorted(results.items(), key=lambda x: x[1]['max_drawdown'])
    print("\n🛡️  最低回撤排名:")
    for rank, (sid, r) in enumerate(by_dd[:5], 1):
        print(f"   {rank}. {r['strategy']:15s} - 回撤: {r['max_drawdown']:5.1%} | "
              f"盈亏: ${r['total_pnl']:8.2f}")
    
    # 保存结果
    import json
    from datetime import datetime
    
    report = {
        'generated_at': datetime.now().isoformat(),
        'note': '这是简化版回测，使用模拟数据和随机入场逻辑',
        'strategies': results,
        'rankings': {
            'by_win_rate': [sid for sid, _ in by_win_rate],
            'by_total_pnl': [sid for sid, _ in by_pnl],
            'by_max_drawdown': [sid for sid, _ in by_dd]
        }
    }
    
    report_file = f"backtest/results/quick_strategy_comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    os.makedirs(os.path.dirname(report_file), exist_ok=True)
    
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 报告已保存: {report_file}")
    
    print("\n" + "="*80)
    print("⚠️  重要提示:")
    print("="*80)
    print("   1. 这是简化版回测，使用模拟数据")
    print("   2. 入场逻辑是随机的，不代表真实策略信号")
    print("   3. 仅供参考策略参数的风险收益特征")
    print("   4. 实盘前请使用完整回测引擎验证")
    print("   5. 建议让系统实盘运行积累真实数据")
    print("="*80)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断")
    except Exception as e:
        logger.error(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
