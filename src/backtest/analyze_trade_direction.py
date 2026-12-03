"""
分析回测结果中的多空分布
检查是否存在多空失调问题
"""

import json
import glob
from pathlib import Path


def analyze_trade_direction():
    """分析最近回测的多空分布"""
    
    results_dir = Path(__file__).parent / 'results'
    
    # 获取最新的回测结果文件
    result_files = sorted(results_dir.glob('fast_live_strategy_*.json'))
    
    if not result_files:
        print("❌ 未找到回测结果文件")
        return
    
    latest_file = result_files[-1]
    print("="*80)
    print(f"分析文件: {latest_file.name}")
    print("="*80)
    
    with open(latest_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    print(f"\n📊 基本统计:")
    print(f"   总交易数: {data['total_trades']}")
    print(f"   胜率: {data['win_rate']:.2f}%")
    print(f"   盈利因子: {data['profit_factor']:.2f}")
    print(f"   收益率: {data['total_return_pct']:.2f}%")
    
    # 注意：当前的回测结果JSON不包含详细的交易列表
    # 需要查看回测日志才能分析多空分布
    
    print("\n⚠️  当前回测结果文件不包含详细交易记录")
    print("   建议检查回测日志文件以分析多空分布")
    print()
    
    # 检查是否有交易日志
    log_files = list(Path(__file__).parent.parent.glob('logs/*.log'))
    if log_files:
        latest_log = sorted(log_files)[-1]
        print(f"📝 最新日志文件: {latest_log.name}")
        print(f"   路径: {latest_log}")
        print()
        print("💡 提示: 可以手动查看日志文件中的开仓记录")
        print("   搜索关键词: '开仓: BUY' 或 '开仓: SELL'")
    else:
        print("⚠️  未找到日志文件")
    
    print("\n" + "="*80)
    print("🔍 快速诊断方法:")
    print("="*80)
    print("1. 查看回测输出日志，统计BUY和SELL的数量")
    print("2. 检查TechnicalAgent的信号分布")
    print("3. 分析市场数据是否存在趋势偏向")
    print()
    print("📋 可能的原因:")
    print("   - 市场处于单边上涨/下跌趋势")
    print("   - TechnicalAgent的规则偏向某一方向")
    print("   - 数据时间段特殊（如强趋势行情）")
    print("   - 多智能体共识机制导致方向偏向")
    print("="*80)


if __name__ == '__main__':
    analyze_trade_direction()
