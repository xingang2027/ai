"""
策略参数网格搜索脚本
在回测框架下搜索最优参数组合

用法:
    python backtest/grid_search.py --sample-size 500
"""

import argparse
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import json
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

from backtest.backtest_engine import BacktestEngine
from ai_models.feature_engineering import FeatureExtractor
from ai_models.model_ensemble import ModelEnsemble


def load_data(data_path: str, sample_size: int = None) -> pd.DataFrame:
    """加载数据"""
    logger.info(f"加载数据: {data_path}")
    df = pd.read_csv(data_path)
    
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    if sample_size and len(df) > sample_size:
        df = df.tail(sample_size)
        logger.info(f"使用采样数据: {sample_size} 条记录")
    else:
        logger.info(f"数据加载成功: {len(df)} 条记录")
    
    return df


def run_backtest_with_params(df: pd.DataFrame, model_ensemble: ModelEnsemble, 
                             params: dict) -> dict:
    """
    使用指定参数运行回测
    
    Args:
        df: 市场数据
        model_ensemble: 模型集成
        params: 参数字典
        
    Returns:
        回测结果摘要
    """
    # 创建回测引擎
    engine = BacktestEngine(
        initial_capital=10000.0
    )
    engine.model_ensemble = model_ensemble
    engine.feature_extractor = FeatureExtractor()
    
    # 修改策略参数
    engine.min_confidence = params['min_confidence']
    engine.max_positions = params['max_positions']
    engine.stop_loss_points = params['stop_loss_points']
    engine.take_profit_points = params['take_profit_points']
    engine.trend_filter_enabled = params.get('trend_filter_enabled', True)
    engine.trailing_stop_trigger = params.get('trailing_stop_trigger', 50)
    engine.max_holding_bars = params.get('max_holding_bars', 50)
    
    # 运行回测
    results = engine.run_backtest(df)
    
    # 提取关键指标
    summary = {
        'total_trades': results['trade_statistics']['total_trades'],
        'win_rate': results['trade_statistics']['win_rate_pct'],
        'total_return': results['summary']['total_return_pct'],
        'max_drawdown': results['risk_metrics']['max_drawdown_pct'],
        'profit_factor': results['trade_statistics']['profit_factor'],
        'avg_holding_hours': results['trade_statistics']['avg_holding_time_hours'],
        'sharpe_ratio': results['risk_metrics']['sharpe_ratio'],
        'sortino_ratio': results['risk_metrics']['sortino_ratio'],
        'params': params
    }
    
    return summary


def grid_search(df: pd.DataFrame, model_ensemble: ModelEnsemble):
    """
    网格搜索最优参数
    
    Args:
        df: 市场数据
        model_ensemble: 模型集成
    """
    logger.info("="*80)
    logger.info("开始参数网格搜索")
    logger.info("="*80)
    
    # 定义参数空间（简化版）
    param_grid = {
        'min_confidence': [0.45, 0.50, 0.55],
        'max_positions': [2, 3],
        'stop_loss_points': [80, 100],
        'take_profit_points': [200, 250],
        'trend_filter_enabled': [True],
        'trailing_stop_trigger': [50],
        'max_holding_bars': [50]
    }
    
    # 生成所有参数组合
    from itertools import product
    keys = param_grid.keys()
    values = param_grid.values()
    combinations = list(product(*values))
    
    total_combinations = len(combinations)
    logger.info(f"总参数组合数: {total_combinations}")
    logger.info(f"预计耗时: 约 {total_combinations * 2} 分钟\n")
    
    results = []
    
    for i, combo in enumerate(combinations, 1):
        params = dict(zip(keys, combo))
        
        logger.info(f"[{i}/{total_combinations}] 测试参数组合:")
        logger.info(f"  min_confidence={params['min_confidence']}, "
                   f"max_positions={params['max_positions']}, "
                   f"SL={params['stop_loss_points']}/TP={params['take_profit_points']}")
        
        try:
            result = run_backtest_with_params(df, model_ensemble, params)
            results.append(result)
            
            logger.info(f"  ✅ 完成 - 胜率: {result['win_rate']:.1f}%, "
                       f"收益: {result['total_return']:.2f}%, "
                       f"回撤: {result['max_drawdown']:.2f}%\n")
            
        except Exception as e:
            logger.error(f"  ❌ 失败: {e}\n")
            continue
    
    # 排序结果
    if results:
        # 按综合评分排序（胜率*0.3 + 收益率*0.3 - 回撤*0.2 + 盈利因子*0.2）
        for r in results:
            r['score'] = (
                r['win_rate'] * 0.3 + 
                r['total_return'] * 0.3 - 
                r['max_drawdown'] * 0.2 + 
                r['profit_factor'] * 0.2
            )
        
        results.sort(key=lambda x: x['score'], reverse=True)
        
        # 保存结果
        output_file = f"backtest/results/grid_search_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info("="*80)
        logger.info("网格搜索完成！")
        logger.info("="*80)
        logger.info(f"\n📊 Top 5 参数组合:\n")
        
        for i, result in enumerate(results[:5], 1):
            logger.info(f"#{i} 评分: {result['score']:.2f}")
            logger.info(f"   胜率: {result['win_rate']:.1f}% | "
                       f"收益: {result['total_return']:.2f}% | "
                       f"回撤: {result['max_drawdown']:.2f}%")
            logger.info(f"   交易数: {result['total_trades']} | "
                       f"盈利因子: {result['profit_factor']:.2f} | "
                       f"持仓: {result['avg_holding_hours']:.0f}小时")
            logger.info(f"   参数: {result['params']}\n")
        
        logger.info(f"💾 完整结果已保存: {output_file}")
        
        # 返回最优参数
        best_params = results[0]['params']
        logger.info(f"\n🎯 最优参数:")
        for key, value in best_params.items():
            logger.info(f"   {key}: {value}")
        
        return best_params
    
    return None


def main():
    parser = argparse.ArgumentParser(description='策略参数网格搜索')
    parser.add_argument('--data', type=str, default='data/XAUUSD_4H_training.csv',
                       help='数据文件路径')
    parser.add_argument('--sample-size', type=int, default=500,
                       help='采样数据量')
    parser.add_argument('--lstm-model', type=str, 
                       default='models/lstm_model_20260409_105848.pth',
                       help='LSTM模型路径')
    parser.add_argument('--cnn-model', type=str,
                       default='models/cnn_model_20260409_105952.pth',
                       help='CNN模型路径')
    parser.add_argument('--ppo-model', type=str,
                       default='models/ppo_optimizer_20260409_110056.pkl',
                       help='PPO模型路径')
    
    args = parser.parse_args()
    
    # 加载数据
    df = load_data(args.data, args.sample_size)
    
    # 加载模型
    logger.info("\n加载AI模型...")
    model_ensemble = ModelEnsemble()
    
    model_paths = {
        'lstm_path': args.lstm_model,
        'cnn_path': args.cnn_model,
        'rl_path': args.ppo_model
    }
    
    try:
        model_ensemble.load_models(**model_paths)
        logger.info("✅ AI模型加载成功")
    except Exception as e:
        logger.warning(f"⚠️ AI模型加载失败，将使用随机信号: {e}")
        model_ensemble = None
    
    # 运行网格搜索
    best_params = grid_search(df, model_ensemble)
    
    if best_params:
        logger.info("\n" + "="*80)
        logger.info("✅ 网格搜索完成！请使用最优参数更新 backtest_engine.py")
        logger.info("="*80)
    else:
        logger.error("\n❌ 网格搜索失败，未找到有效参数")


if __name__ == '__main__':
    main()
