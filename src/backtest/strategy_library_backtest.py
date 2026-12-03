"""
策略库历史回测系统

功能：
- 批量回测所有10个策略
- 对比各策略表现
- 生成详细分析报告
- 推荐最优策略配置
"""

import sys
import os
import json
from datetime import datetime, timedelta
from typing import Dict, List
import pandas as pd
import numpy as np
from loguru import logger

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from backtest.backtest_engine import BacktestEngine
from agents.self_improving_agent import SelfImprovingAgent


class StrategyLibraryBacktester:
    """策略库批量回测器"""
    
    def __init__(self, symbol='XAUUSD', timeframe='H1', days=90):
        """
        初始化回测器
        
        Args:
            symbol: 交易品种
            timeframe: 时间周期
            days: 回测天数
        """
        self.symbol = symbol
        self.timeframe = timeframe
        self.days = days
        self.results = {}
        
        # 初始化Self-Improving Agent获取策略库
        self.agent = SelfImprovingAgent()
        self.agent.initialize_strategy_library()
        
        logger.info(f"✅ 策略库回测器初始化完成")
        logger.info(f"   品种: {symbol}")
        logger.info(f"   周期: {timeframe}")
        logger.info(f"   天数: {days}天")
        logger.info(f"   策略数量: {len(self.agent.strategy_library)}")
    
    def run_all_strategies_backtest(self) -> Dict:
        """
        运行所有策略的回测
        
        Returns:
            所有策略的回测结果
        """
        logger.info("\n" + "="*80)
        logger.info("🚀 开始策略库批量回测")
        logger.info("="*80)
        
        strategies = self.agent.strategy_library
        
        for strategy_id, strategy in strategies.items():
            try:
                logger.info(f"\n{'='*60}")
                logger.info(f"📊 回测策略: {strategy['name']} ({strategy_id})")
                logger.info(f"{'='*60}")
                
                result = self._backtest_single_strategy(strategy_id, strategy)
                self.results[strategy_id] = result
                
                logger.info(f"✅ {strategy['name']} 回测完成")
                logger.info(f"   总交易: {result['total_trades']}")
                logger.info(f"   胜率: {result['win_rate']:.2%}")
                logger.info(f"   总盈亏: ${result['total_pnl']:.2f}")
                logger.info(f"   Sharpe: {result['sharpe_ratio']:.2f}")
                
            except Exception as e:
                logger.error(f"❌ {strategy['name']} 回测失败: {e}")
                self.results[strategy_id] = {
                    'error': str(e),
                    'status': 'failed'
                }
        
        # 生成综合报告
        self._generate_comparison_report()
        
        return self.results
    
    def _backtest_single_strategy(self, strategy_id: str, strategy: Dict) -> Dict:
        """
        回测单个策略
        
        Args:
            strategy_id: 策略ID
            strategy: 策略配置
            
        Returns:
            回测结果
        """
        params = strategy['params']
        
        # 创建回测引擎
        engine = BacktestEngine(initial_capital=10000.0)
        
        # 加载历史数据
        logger.info(f"📥 加载历史数据...")
        
        # 使用 MT5 连接器获取数据
        from core.mt5_connector import MT5Connector
        mt5 = MT5Connector()
        if not mt5.connect():
            raise Exception("无法连接 MT5")
        
        data = mt5.get_historical_data(
            symbol=self.symbol,
            timeframe=self.timeframe,
            bars=self.days * 24  # H1周期，每天24根K线
        )
        
        mt5.disconnect()
        
        if data is None or len(data) == 0:
            raise Exception("无法加载历史数据")
        
        logger.info(f"✅ 加载 {len(data)} 条K线数据")
        
        # 配置策略参数
        config = {
            'stop_loss_points': params.get('stop_loss_points', 100),
            'take_profit_points': params.get('take_profit_points', 200),
            'position_size': params.get('position_size', 0.05),
            'use_trailing_stop': params.get('trailing_stop', False),
            'max_positions': 1,
            'risk_per_trade': 0.02  # 每笔风险2%
        }
        
        # 运行回测
        logger.info(f"⚙️  运行回测...")
        result = engine.run_backtest(data=data)
        
        if not result or 'trade_statistics' not in result:
            raise Exception("回测执行失败")
        
        trade_stats = result.get('trade_statistics', {})
        summary = result.get('summary', {})
        risk_metrics = result.get('risk_metrics', {})
        
        # 整理结果
        backtest_result = {
            'strategy_id': strategy_id,
            'strategy_name': strategy['name'],
            'status': 'success',
            
            # 基本统计
            'total_trades': trade_stats.get('total_trades', 0),
            'winning_trades': trade_stats.get('winning_trades', 0),
            'losing_trades': trade_stats.get('losing_trades', 0),
            'win_rate': trade_stats.get('win_rate_pct', 0) / 100.0,  # 转为小数
            
            # 盈亏统计
            'total_pnl': summary.get('net_profit', 0),
            'avg_pnl': trade_stats.get('avg_win', 0) - trade_stats.get('avg_loss', 0),
            'max_profit': summary.get('total_profit', 0),
            'max_loss': summary.get('total_loss', 0),
            
            # 风险指标
            'sharpe_ratio': risk_metrics.get('sharpe_ratio', 0),
            'max_drawdown': risk_metrics.get('max_drawdown_pct', 0) / 100.0,  # 转为小数
            'profit_factor': trade_stats.get('profit_factor', 0),
            'recovery_factor': 0.0,  # 引擎未直接提供
            
            # 策略参数
            'params': params,
            'best_regime': strategy.get('best_regime', 'unknown'),
            
            # 回测信息
            'backtest_period': f"{self.days}天",
            'data_points': len(data),
            'timestamp': datetime.now().isoformat()
        }
        
        return backtest_result
    
    def _generate_comparison_report(self):
        """生成策略对比报告"""
        logger.info("\n" + "="*80)
        logger.info("📊 策略对比分析报告")
        logger.info("="*80)
        
        # 过滤成功的结果
        successful_results = {
            k: v for k, v in self.results.items() 
            if v.get('status') == 'success'
        }
        
        if not successful_results:
            logger.warning("⚠️  没有成功的回测结果")
            return
        
        # 按不同指标排序
        by_win_rate = sorted(
            successful_results.items(),
            key=lambda x: x[1]['win_rate'],
            reverse=True
        )
        
        by_total_pnl = sorted(
            successful_results.items(),
            key=lambda x: x[1]['total_pnl'],
            reverse=True
        )
        
        by_sharpe = sorted(
            successful_results.items(),
            key=lambda x: x[1]['sharpe_ratio'],
            reverse=True
        )
        
        by_drawdown = sorted(
            successful_results.items(),
            key=lambda x: x[1]['max_drawdown']
        )
        
        # 输出排名
        logger.info("\n🏆 胜率排名:")
        for rank, (sid, result) in enumerate(by_win_rate[:5], 1):
            logger.info(f"   {rank}. {result['strategy_name']:15s} - 胜率: {result['win_rate']:6.2%} | "
                       f"交易: {result['total_trades']:3d} | 盈亏: ${result['total_pnl']:8.2f}")
        
        logger.info("\n💰 总盈亏排名:")
        for rank, (sid, result) in enumerate(by_total_pnl[:5], 1):
            logger.info(f"   {rank}. {result['strategy_name']:15s} - 盈亏: ${result['total_pnl']:8.2f} | "
                       f"胜率: {result['win_rate']:6.2%} | Sharpe: {result['sharpe_ratio']:5.2f}")
        
        logger.info("\n📈 Sharpe Ratio排名:")
        for rank, (sid, result) in enumerate(by_sharpe[:5], 1):
            logger.info(f"   {rank}. {result['strategy_name']:15s} - Sharpe: {result['sharpe_ratio']:5.2f} | "
                       f"盈亏: ${result['total_pnl']:8.2f} | 回撤: {result['max_drawdown']:5.2%}")
        
        logger.info("\n🛡️  最低回撤排名:")
        for rank, (sid, result) in enumerate(by_drawdown[:5], 1):
            logger.info(f"   {rank}. {result['strategy_name']:15s} - 回撤: {result['max_drawdown']:5.2%} | "
                       f"盈亏: ${result['total_pnl']:8.2f} | Sharpe: {result['sharpe_ratio']:5.2f}")
        
        # 综合评分
        logger.info("\n⭐ 综合评分（胜率40% + Sharpe 30% + 盈亏20% - 回撤10%）:")
        scores = []
        for sid, result in successful_results.items():
            # 归一化各项指标
            win_score = result['win_rate'] * 40
            sharpe_score = min(result['sharpe_ratio'] / 2, 1) * 30  # Sharpe上限2
            pnl_score = min(result['total_pnl'] / 1000, 1) * 20  # 盈亏上限$1000
            dd_score = (1 - result['max_drawdown']) * 10  # 回撤越小越好
            
            total_score = win_score + sharpe_score + pnl_score + dd_score
            scores.append((sid, result, total_score))
        
        scores.sort(key=lambda x: x[2], reverse=True)
        
        for rank, (sid, result, score) in enumerate(scores[:5], 1):
            logger.info(f"   {rank}. {result['strategy_name']:15s} - 评分: {score:6.2f} | "
                       f"胜率: {result['win_rate']:6.2%} | Sharpe: {result['sharpe_ratio']:5.2f} | "
                       f"盈亏: ${result['total_pnl']:8.2f}")
        
        # 保存报告
        self._save_report(successful_results, scores)
    
    def _save_report(self, successful_results: Dict, scores: List):
        """保存回测报告"""
        report = {
            'report_metadata': {
                'generated_at': datetime.now().isoformat(),
                'symbol': self.symbol,
                'timeframe': self.timeframe,
                'backtest_days': self.days,
                'total_strategies': len(self.agent.strategy_library),
                'successful_strategies': len(successful_results)
            },
            'strategy_results': successful_results,
            'ranking': {
                'by_win_rate': [sid for sid, _ in sorted(
                    successful_results.items(),
                    key=lambda x: x[1]['win_rate'],
                    reverse=True
                )],
                'by_total_pnl': [sid for sid, _ in sorted(
                    successful_results.items(),
                    key=lambda x: x[1]['total_pnl'],
                    reverse=True
                )],
                'by_sharpe': [sid for sid, _ in sorted(
                    successful_results.items(),
                    key=lambda x: x[1]['sharpe_ratio'],
                    reverse=True
                )],
                'by_composite_score': [
                    {'strategy_id': sid, 'score': score, 'strategy_name': result['strategy_name']}
                    for sid, result, score in scores
                ]
            },
            'recommendations': self._generate_recommendations(scores)
        }
        
        # 保存为JSON
        report_file = f"backtest/results/strategy_library_backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        os.makedirs(os.path.dirname(report_file), exist_ok=True)
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        logger.info(f"\n💾 报告已保存: {report_file}")
        
        # 同时保存为CSV便于Excel分析
        self._save_csv_report(successful_results)
    
    def _save_csv_report(self, successful_results: Dict):
        """保存CSV格式报告"""
        csv_file = f"backtest/results/strategy_library_backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        rows = []
        for sid, result in successful_results.items():
            rows.append({
                '策略ID': sid,
                '策略名称': result['strategy_name'],
                '适用市场': result['best_regime'],
                '总交易数': result['total_trades'],
                '盈利交易': result['winning_trades'],
                '亏损交易': result['losing_trades'],
                '胜率': f"{result['win_rate']:.2%}",
                '总盈亏': result['total_pnl'],
                '平均盈亏': result['avg_pnl'],
                '最大盈利': result['max_profit'],
                '最大亏损': result['max_loss'],
                'Sharpe Ratio': result['sharpe_ratio'],
                '最大回撤': f"{result['max_drawdown']:.2%}",
                '盈利因子': result['profit_factor'],
                '恢复因子': result['recovery_factor'],
                '止损点数': result['params'].get('stop_loss_points', 'N/A'),
                '止盈点数': result['params'].get('take_profit_points', 'N/A'),
                '仓位大小': result['params'].get('position_size', 'N/A'),
                '追踪止损': result['params'].get('trailing_stop', False)
            })
        
        df = pd.DataFrame(rows)
        df.to_csv(csv_file, index=False, encoding='utf-8-sig')
        
        logger.info(f"💾 CSV报告已保存: {csv_file}")
    
    def _generate_recommendations(self, scores: List) -> Dict:
        """生成策略推荐"""
        recommendations = {
            'best_overall': None,
            'best_for_trending': None,
            'best_for_ranging': None,
            'best_for_high_volatility': None,
            'best_for_low_volatility': None,
            'most_consistent': None,
            'highest_profit_potential': None
        }
        
        if not scores:
            return recommendations
        
        # 综合最佳
        recommendations['best_overall'] = {
            'strategy_id': scores[0][0],
            'strategy_name': scores[0][1]['strategy_name'],
            'score': scores[0][2],
            'reason': '综合评分最高'
        }
        
        # 按市场状态推荐
        regime_best = {}
        for sid, result, score in scores:
            regime = result['best_regime']
            if regime not in regime_best or score > regime_best[regime][2]:
                regime_best[regime] = (sid, result, score)
        
        for regime, (sid, result, score) in regime_best.items():
            key = f'best_for_{regime}'
            recommendations[key] = {
                'strategy_id': sid,
                'strategy_name': result['strategy_name'],
                'score': score,
                'reason': f'{regime}市场表现最佳'
            }
        
        # 最稳定（Sharpe最高）
        best_sharpe = max(scores, key=lambda x: x[1]['sharpe_ratio'])
        recommendations['most_consistent'] = {
            'strategy_id': best_sharpe[0],
            'strategy_name': best_sharpe[1]['strategy_name'],
            'sharpe_ratio': best_sharpe[1]['sharpe_ratio'],
            'reason': 'Sharpe Ratio最高，风险调整后收益最佳'
        }
        
        # 盈利潜力最大
        best_pnl = max(scores, key=lambda x: x[1]['total_pnl'])
        recommendations['highest_profit_potential'] = {
            'strategy_id': best_pnl[0],
            'strategy_name': best_pnl[1]['strategy_name'],
            'total_pnl': best_pnl[1]['total_pnl'],
            'reason': '总盈亏最高'
        }
        
        return recommendations


def main():
    """主函数"""
    print("="*80)
    print("🎯 策略库历史回测系统")
    print("="*80)
    
    # 配置回测参数（使用默认值）
    symbol = 'XAUUSD'
    timeframe = 'H1'
    days = 30
    
    print("\n" + "="*80)
    print(f"📋 回测配置:")
    print(f"   品种: {symbol}")
    print(f"   周期: {timeframe}")
    print(f"   天数: {days}天")
    print(f"   策略数: 10个")
    print("="*80)
    
    print("\n⚠️  提示: 如需自定义参数，请编辑脚本中的main()函数")
    confirm = input("\n确认开始回测? (y/n): ").strip().lower()
    if confirm != 'y':
        print("❌ 回测已取消")
        return
    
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
        print(f"   1. 查看生成的JSON和CSV报告文件")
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
        logger.error(f"❌ 回测过程出错: {e}")
        import traceback
        traceback.print_exc()
