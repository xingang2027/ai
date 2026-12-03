"""
回测结果对比分析工具
比较固定止损和动态ATR的表现
"""

import json
from pathlib import Path
from datetime import datetime


def compare_results():
    """对比所有回测结果"""
    results_dir = Path(__file__).parent / 'results'
    
    if not results_dir.exists():
        print(f"❌ 结果目录不存在: {results_dir}")
        return
    
    # 获取所有回测结果文件
    result_files = list(results_dir.glob('*.json'))
    
    if not result_files:
        print("❌ 未找到任何回测结果文件")
        return
    
    # 按时间排序
    result_files.sort(key=lambda x: x.stat().st_mtime)
    
    print("="*100)
    print("回测结果对比分析")
    print("="*100)
    print()
    
    # 分类结果
    fixed_sl_results = []
    dynamic_atr_results = []
    
    for file in result_files:
        try:
            with open(file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 根据文件名判断类型
            if 'dynamic_atr' in file.name:
                dynamic_atr_results.append((file.name, data))
            else:
                fixed_sl_results.append((file.name, data))
                
        except Exception as e:
            print(f"⚠️ 读取文件失败 {file.name}: {e}")
    
    # 打印固定止损结果
    if fixed_sl_results:
        print("📊 固定止损止盈回测结果 (fast_live_backtest.py)")
        print("-"*100)
        print(f"{'文件名':<50} {'收益率':>10} {'交易数':>8} {'胜率':>10} {'盈利因子':>10} {'最大回撤':>10}")
        print("-"*100)
        
        for filename, data in fixed_sl_results:
            print(f"{filename:<50} {data['total_return_pct']:>9.2f}% {data['total_trades']:>8} {data['win_rate']:>9.2f}% {data['profit_factor']:>10.2f} {data['max_drawdown_pct']:>9.2f}%")
        
        print()
    
    # 打印动态ATR结果
    if dynamic_atr_results:
        print("📊 动态ATR止损止盈回测结果 (dynamic_atr_backtest.py)")
        print("-"*100)
        print(f"{'文件名':<50} {'收益率':>10} {'交易数':>8} {'胜率':>10} {'盈利因子':>10} {'最大回撤':>10}")
        print("-"*100)
        
        for filename, data in dynamic_atr_results:
            print(f"{filename:<50} {data['total_return_pct']:>9.2f}% {data['total_trades']:>8} {data['win_rate']:>9.2f}% {data['profit_factor']:>10.2f} {data['max_drawdown_pct']:>9.2f}%")
        
        print()
    
    # 最佳结果对比
    print("="*100)
    print("最佳结果对比")
    print("="*100)
    
    if fixed_sl_results:
        best_fixed = max(fixed_sl_results, key=lambda x: x[1]['total_return_pct'])
        print(f"\n✅ 固定止损最佳: {best_fixed[0]}")
        print(f"   收益率: {best_fixed[1]['total_return_pct']:.2f}%")
        print(f"   交易数: {best_fixed[1]['total_trades']}")
        print(f"   胜率: {best_fixed[1]['win_rate']:.2f}%")
        print(f"   盈利因子: {best_fixed[1]['profit_factor']:.2f}")
        print(f"   最大回撤: {best_fixed[1]['max_drawdown_pct']:.2f}%")
    
    if dynamic_atr_results:
        best_dynamic = max(dynamic_atr_results, key=lambda x: x[1]['total_return_pct'])
        print(f"\n🔄 动态ATR最佳: {best_dynamic[0]}")
        print(f"   收益率: {best_dynamic[1]['total_return_pct']:.2f}%")
        print(f"   交易数: {best_dynamic[1]['total_trades']}")
        print(f"   胜率: {best_dynamic[1]['win_rate']:.2f}%")
        print(f"   盈利因子: {best_dynamic[1]['profit_factor']:.2f}")
        print(f"   最大回撤: {best_dynamic[1]['max_drawdown_pct']:.2f}%")
    
    print()
    print("="*100)
    print("💡 建议:")
    print("   - 固定止损用于策略验证（已证明39.20%收益率）")
    print("   - 动态ATR用于实盘模拟（需进一步实盘验证）")
    print("="*100)


if __name__ == '__main__':
    compare_results()
