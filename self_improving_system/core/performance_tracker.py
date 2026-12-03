"""
📊 Performance Tracker - 性能追踪器

追踪和记录策略的交易表现：
- 实时记录交易结果
- 按市场状态分类统计
- 计算关键指标（胜率、盈亏比、夏普比率等）
- 支持历史数据查询
"""

from typing import Dict, List, Optional
from collections import defaultdict
import numpy as np
import pandas as pd
from datetime import datetime
from loguru import logger


class PerformanceTracker:
    """策略性能追踪器"""
    
    def __init__(self):
        # 交易历史记录
        self.trade_history: List[Dict] = []
        
        # 策略统计数据
        self.strategy_stats: Dict[str, Dict] = defaultdict(lambda: {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'total_profit': 0.0,
            'max_drawdown': 0.0,
            'sharpe_ratio': 0.0,
            'avg_win': 0.0,
            'avg_loss': 0.0,
            'profit_factor': 0.0,
            'by_regime': defaultdict(list)  # 按市场状态分类
        })
        
        logger.info("✅ PerformanceTracker初始化完成")
        
        # WebSocket服务器引用（稍后由外部设置）
        self.ws_server = None
    
    def record_trade(self, trade: Dict):
        """
        记录交易结果
        
        Args:
            trade: 交易结果字典，包含：
                - strategy_id: 策略ID
                - signal_type: 'BUY' or 'SELL'
                - entry_price: 入场价格
                - exit_price: 出场价格
                - pnl: 盈亏金额
                - pnl_percent: 盈亏百分比
                - market_regime: 市场状态
                - timestamp: 交易时间
                - duration: 持仓时长（分钟）
        """
        try:
            # 添加到历史记录
            if 'timestamp' not in trade:
                trade['timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            self.trade_history.append(trade)
            
            # 更新策略统计
            strategy_id = trade.get('strategy_id', 'unknown')
            stats = self.strategy_stats[strategy_id]
            
            stats['total_trades'] += 1
            
            pnl = trade.get('pnl', 0)
            if pnl > 0:
                stats['winning_trades'] += 1
            elif pnl < 0:
                stats['losing_trades'] += 1
            
            stats['total_profit'] += pnl
            
            # 按市场状态分类统计
            regime = trade.get('market_regime', 'unknown')
            stats['by_regime'][regime].append(trade)
            
            # 重新计算关键指标
            self._recalculate_metrics(strategy_id)
            
            logger.debug(
                f"📊 记录交易: {strategy_id} | "
                f"PnL: {pnl:.2f} | "
                f"总交易: {stats['total_trades']}"
            )
            
            # ✅ WebSocket推送: 性能更新（每10笔交易推送一次，避免过于频繁）
            if self.ws_server and stats['total_trades'] % 10 == 0:
                try:
                    metrics = {
                        'win_rate': stats.get('win_rate', 0),
                        'profit_factor': stats.get('profit_factor', 0),
                        'sharpe_ratio': stats.get('sharpe_ratio', 0),
                        'total_trades': stats['total_trades'],
                        'total_profit': stats['total_profit']
                    }
                    self.ws_server.emit_performance_update(
                        strategy_id=strategy_id,
                        metrics=metrics
                    )
                except Exception as e:
                    logger.warning(f"⚠️ WebSocket推送失败: {e}")
            
        except Exception as e:
            logger.error(f"❌ 记录交易失败: {e}")
    
    def _recalculate_metrics(self, strategy_id: str):
        """重新计算策略的关键指标"""
        stats = self.strategy_stats[strategy_id]
        
        total = stats['total_trades']
        if total == 0:
            return
        
        # 获取该策略的所有交易
        trades = [t for t in self.trade_history if t.get('strategy_id') == strategy_id]
        
        if not trades:
            return
        
        # 计算胜率和平均盈亏
        pnls = [t.get('pnl', 0) for t in trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]
        
        stats['avg_win'] = np.mean(wins) if wins else 0
        stats['avg_loss'] = abs(np.mean(losses)) if losses else 0
        
        # 盈亏比
        if stats['avg_loss'] > 0:
            stats['profit_factor'] = stats['avg_win'] / stats['avg_loss']
        else:
            stats['profit_factor'] = 0
        
        # 最大回撤（简化版）
        cumulative = np.cumsum(pnls)
        if len(cumulative) > 0:
            peak = np.maximum.accumulate(cumulative)
            drawdown = peak - cumulative
            stats['max_drawdown'] = float(np.max(drawdown)) if len(drawdown) > 0 else 0
        
        # 夏普比率（简化版，假设无风险利率为0）
        if len(pnls) > 1:
            returns = np.array(pnls)
            sharpe = np.mean(returns) / (np.std(returns) + 1e-8) * np.sqrt(252)
            stats['sharpe_ratio'] = float(sharpe)
    
    def get_performance_by_regime(self, regime: str) -> Dict:
        """
        获取各策略在特定市场状态下的表现
        
        Args:
            regime: 市场状态 ('trending_up', 'trending_down', etc.)
            
        Returns:
            字典，key为策略ID，value为性能指标
        """
        performance = {}
        
        for strategy_id, stats in self.strategy_stats.items():
            regime_trades = stats['by_regime'].get(regime, [])
            
            if len(regime_trades) >= 5:  # 最小样本要求
                pnls = [t.get('pnl', 0) for t in regime_trades]
                win_rate = sum(1 for p in pnls if p > 0) / len(pnls)
                avg_profit = np.mean(pnls)
                
                # 计算盈亏比
                wins = [p for p in pnls if p > 0]
                losses = [abs(p) for p in pnls if p < 0]
                
                profit_factor = (
                    np.mean(wins) / np.mean(losses) 
                    if losses and np.mean(losses) > 0 
                    else 0
                )
                
                performance[strategy_id] = {
                    'win_rate': float(win_rate),
                    'avg_profit': float(avg_profit),
                    'sample_size': len(regime_trades),
                    'profit_factor': float(profit_factor),
                    'total_profit': float(sum(pnls))
                }
        
        return performance
    
    def get_strategy_summary(self, strategy_id: str) -> Dict:
        """获取指定策略的完整性能摘要"""
        if strategy_id not in self.strategy_stats:
            return {}
        
        stats = self.strategy_stats[strategy_id]
        total = stats['total_trades']
        
        if total > 0:
            win_rate = stats['winning_trades'] / total
        else:
            win_rate = 0
        
        return {
            'strategy_id': strategy_id,
            'total_trades': total,
            'winning_trades': stats['winning_trades'],
            'losing_trades': stats['losing_trades'],
            'win_rate': win_rate,
            'total_profit': stats['total_profit'],
            'avg_win': stats['avg_win'],
            'avg_loss': stats['avg_loss'],
            'profit_factor': stats['profit_factor'],
            'max_drawdown': stats['max_drawdown'],
            'sharpe_ratio': stats['sharpe_ratio']
        }
    
    def get_all_summaries(self) -> Dict:
        """获取所有策略的性能摘要"""
        summaries = {}
        for strategy_id in self.strategy_stats.keys():
            summaries[strategy_id] = self.get_strategy_summary(strategy_id)
        return summaries
    
    def get_recent_trades(self, strategy_id: Optional[str] = None, 
                         last_n: int = 20) -> List[Dict]:
        """获取最近的交易记录"""
        if strategy_id:
            trades = [t for t in self.trade_history 
                     if t.get('strategy_id') == strategy_id]
        else:
            trades = self.trade_history
        
        return trades[-last_n:]
    
    def export_to_csv(self, filepath: str):
        """导出交易历史到CSV文件"""
        if not self.trade_history:
            logger.warning("⚠️ 没有交易记录可导出")
            return
        
        df = pd.DataFrame(self.trade_history)
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        logger.info(f"✅ 交易历史已导出到: {filepath}")
    
    def calculate_dynamic_weights(self, regime: str, min_trades: int = 10) -> Dict[str, float]:
        """
        根据市场状态和策略表现计算动态权重
        
        Args:
            regime: 当前市场状态
            min_trades: 最小交易样本数
            
        Returns:
            字典，key为策略ID，value为权重（0-1之间，总和为1）
        """
        performance = self.get_performance_by_regime(regime)
        
        if not performance:
            # 如果没有性能数据，返回均匀权重
            return {}
        
        # 过滤掉样本不足的策画
        qualified_strategies = {
            sid: perf for sid, perf in performance.items()
            if perf['sample_size'] >= min_trades
        }
        
        if not qualified_strategies:
            logger.warning(f"⚠️ 无足够样本的策略（min_trades={min_trades}）")
            return {}
        
        # 计算综合评分：胜率 * 0.4 + 盈亏比 * 0.3 + 平均盈利 * 0.3
        scores = {}
        for sid, perf in qualified_strategies.items():
            win_rate_score = perf['win_rate'] * 0.4
            pf_score = min(perf['profit_factor'] / 2.0, 1.0) * 0.3  # 归一化到0-1
            avg_profit_normalized = min(perf['avg_profit'] / 1000.0, 1.0) * 0.3  # 假设1000为基准
            
            scores[sid] = win_rate_score + pf_score + avg_profit_normalized
        
        # 归一化为概率分布（总和为1）
        total_score = sum(scores.values())
        if total_score > 0:
            weights = {sid: score / total_score for sid, score in scores.items()}
        else:
            # 如果所有分数都为0，均匀分配
            weights = {sid: 1.0 / len(scores) for sid in scores.keys()}
        
        logger.info(f"📊 动态权重计算完成 ({regime}): {len(weights)}个策略")
        for sid, weight in sorted(weights.items(), key=lambda x: x[1], reverse=True)[:5]:
            logger.info(f"   {sid}: {weight:.3f}")
        
        return weights
