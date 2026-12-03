"""
策略库批量回测 - 自动化版本

直接运行即可，无需手动输入
"""

import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from backtest.strategy_library_backtest import StrategyLibraryBacktester

def main():
    """自动运行回测"""
    print("="*80)
    print("🎯 策略库历史回测系统 - 自动化版")
    print("="*80)
    
    # 配置参数
    symbol = 'XAUUSD'
    timeframe = 'H1'
    days = 30
    
    print(f"\n📋 回测配置:")
    print(f"   品种: {symbol}")
    print(f"   周期: {timeframe}")
    print(f"   天数: {days}天")
    print(f"   策略数: 10个")
    print("="*80)
    
    # 创建回测器
    backtester = StrategyLibraryBacktester(
        symbol=symbol,
        timeframe=timeframe,
        days=days
    )
    
    # 运行回测
    results = backtester.run_all_strategies_backtest()
    
    # 输出总结
    print("\n" + "="*80)
    print("✅ 回测完成!")
    print("="*80)
    
    successful = sum(1 for r in results.values() if r.get('status') == 'success')
    failed = len(results) - successful
    
    print(f"\n📊 回测统计:")
    print(f"   总策略数: {len(results)}")
    print(f"   成功: {successful}")
    print(f"   失败: {failed}")
    
    if successful > 0:
        print(f"\n💡 建议:")
        print(f"   1. 查看 backtest/results/ 目录下的报告文件")
        print(f"   2. 根据回测结果选择适合的策略")
        print(f"   3. 先用小仓位实盘验证")
        print(f"   4. 持续监控策略表现")
    
    print("\n" + "="*80)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断回测")
    except Exception as e:
        from loguru import logger
        logger.error(f"❌ 回测过程出错: {e}")
        import traceback
        traceback.print_exc()
