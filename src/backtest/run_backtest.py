"""
AI策略回测运行脚本

用法:
    python run_backtest.py --data data/XAUUSD_4H_training.csv --capital 10000
    python run_backtest.py --start-date 2025-01-01 --end-date 2026-04-09
"""

import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
from loguru import logger
from backtest.backtest_engine import BacktestEngine


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description='AI策略历史数据回测')
    
    parser.add_argument('--data', type=str, default='data/XAUUSD_4H_training.csv',
                       help='历史数据文件路径')
    parser.add_argument('--capital', type=float, default=10000.0,
                       help='初始资金 (默认: 10000)')
    parser.add_argument('--start-date', type=str, default=None,
                       help='回测开始日期 YYYY-MM-DD')
    parser.add_argument('--end-date', type=str, default=None,
                       help='回测结束日期 YYYY-MM-DD')
    parser.add_argument('--lstm-model', type=str, 
                       default='models/lstm_model_20260409_105848.pth',
                       help='LSTM模型路径')
    parser.add_argument('--cnn-model', type=str,
                       default='models/cnn_model_20260409_105952.pth',
                       help='CNN模型路径')
    parser.add_argument('--ppo-model', type=str,
                       default='models/ppo_model_20260409_110151.pth',
                       help='PPO模型路径')
    parser.add_argument('--sample-size', type=int, default=None,
                       help='采样数据条数（用于快速测试）')
    
    return parser.parse_args()


def main():
    """主函数"""
    args = parse_args()
    
    logger.info("="*70)
    logger.info("🚀 AI策略回测系统")
    logger.info("="*70)
    
    # 1. 加载数据
    logger.info(f"\n📂 加载数据: {args.data}")
    data_path = Path(args.data)
    
    if not data_path.exists():
        logger.error(f"❌ 数据文件不存在: {data_path}")
        return
    
    df = pd.read_csv(data_path)
    logger.info(f"✅ 数据加载成功: {len(df)} 条记录")
    
    # 采样（如果指定）
    if args.sample_size and args.sample_size < len(df):
        df = df.tail(args.sample_size).reset_index(drop=True)
        logger.info(f"📊 使用采样数据: {len(df)} 条记录")
    
    # 2. 创建回测引擎
    logger.info(f"\n💰 初始资金: ${args.capital:.2f}")
    engine = BacktestEngine(initial_capital=args.capital)
    
    # 3. 加载AI模型
    logger.info("\n🧠 加载AI模型...")
    model_paths = {
        'lstm_path': args.lstm_model,
        'cnn_path': args.cnn_model,  # 修复：cnn_model -> cnn_path
        'rl_path': args.ppo_model
    }
    
    try:
        engine.load_models(**model_paths)
        logger.info("✅ AI模型加载成功")
    except Exception as e:
        logger.warning(f"⚠️ AI模型加载失败，将使用随机信号: {e}")
        logger.warning("   提示: 回测结果可能不准确")
    
    # 4. 运行回测
    logger.info("\n" + "="*70)
    logger.info("▶️  开始回测...")
    logger.info("="*70)
    
    results = engine.run_backtest(
        data=df,
        start_date=args.start_date,
        end_date=args.end_date
    )
    
    # 5. 保存结果
    if 'error' not in results:
        output_file = engine.save_results(results)
        
        logger.info("\n" + "="*70)
        logger.info("✅ 回测完成！")
        logger.info("="*70)
        logger.info(f"\n📁 结果文件: {output_file}")
        logger.info("\n💡 下一步:")
        logger.info("   1. 查看回测结果JSON文件")
        logger.info("   2. 分析绩效指标")
        logger.info("   3. 优化策略参数")
        logger.info("   4. 生成可视化报告")
    else:
        logger.error(f"\n❌ 回测失败: {results['error']}")


if __name__ == "__main__":
    main()
