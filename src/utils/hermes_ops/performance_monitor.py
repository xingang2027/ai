"""
性能监控器

实时监控交易系统性能指标，包括：
- 胜率跟踪
- 盈亏分析
- 回撤监控
- Agent表现评估
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)


class PerformanceMonitor:
    """
    性能监控器
    
    功能：
    1. 实时跟踪交易性能
    2. 计算关键指标（胜率、盈亏比、夏普比率等）
    3. 监控各Agent表现
    4. 生成性能报告
    """
    
    def __init__(self):
        """初始化性能监控器"""
        self.trades = []
        self.agent_performance = defaultdict(lambda: {
            'total_signals': 0,
            'correct_predictions': 0,
            'accuracy': 0.0
        })
        
        logger.info("✅ PerformanceMonitor初始化完成")
    
    def record_trade(self, trade_data: Dict):
        """
        记录一笔交易
        
        Args:
            trade_data: 交易数据
        """
        self.trades.append({
            **trade_data,
            'recorded_at': datetime.now().isoformat()
        })
        
        logger.debug(f"📊 记录交易: {trade_data.get('symbol')} {trade_data.get('signal')} PnL={trade_data.get('pnl', 0)}")
    
    def record_agent_signal(self, agent_name: str, signal: str, actual_outcome: str = None):
        """
        记录Agent信号及后续结果
        
        Args:
            agent_name: Agent名称
            signal: 信号 (buy/sell/hold)
            actual_outcome: 实际结果 (profitable/loss/break_even)，事后填充
        """
        perf = self.agent_performance[agent_name]
        perf['total_signals'] += 1
        
        if actual_outcome:
            # 判断预测是否正确
            if signal == 'buy' and actual_outcome == 'profitable':
                perf['correct_predictions'] += 1
            elif signal == 'sell' and actual_outcome == 'profitable':
                perf['correct_predictions'] += 1
            elif signal == 'hold' and actual_outcome == 'break_even':
                perf['correct_predictions'] += 1
            
            # 更新准确率
            total = perf['total_signals']
            correct = perf['correct_predictions']
            perf['accuracy'] = correct / total if total > 0 else 0.0
    
    def get_overall_performance(self, days: int = 7) -> Dict:
        """
        获取整体性能指标
        
        Args:
            days: 统计天数
        
        Returns:
            性能指标字典
        """
        start_time = datetime.now() - timedelta(days=days)
        
        # 筛选近期交易
        recent_trades = [
            t for t in self.trades
            if datetime.fromisoformat(t.get('recorded_at', t.get('timestamp', ''))) >= start_time
        ]
        
        if not recent_trades:
            return self._empty_performance(days)
        
        # 计算基础指标
        total_trades = len(recent_trades)
        profitable = sum(1 for t in recent_trades if t.get('pnl', 0) > 0)
        loss = sum(1 for t in recent_trades if t.get('pnl', 0) < 0)
        break_even = total_trades - profitable - loss
        
        win_rate = profitable / total_trades if total_trades > 0 else 0
        
        pnls = [t.get('pnl', 0) for t in recent_trades]
        total_pnl = sum(pnls)
        avg_pnl = total_pnl / total_trades
        
        profits = [p for p in pnls if p > 0]
        losses = [abs(l) for l in pnls if l < 0]
        
        avg_profit = sum(profits) / len(profits) if profits else 0
        avg_loss = sum(losses) / len(losses) if losses else 0
        profit_factor = avg_profit / avg_loss if avg_loss > 0 else 0
        
        # 计算最大回撤
        max_drawdown = self._calculate_max_drawdown(pnls)
        
        # 计算夏普比率（简化版）
        sharpe_ratio = self._calculate_sharpe_ratio(pnls)
        
        performance = {
            "period_days": days,
            "start_date": start_time.strftime('%Y-%m-%d'),
            "end_date": datetime.now().strftime('%Y-%m-%d'),
            "total_trades": total_trades,
            "profitable_trades": profitable,
            "loss_trades": loss,
            "break_even_trades": break_even,
            "win_rate": round(win_rate, 3),
            "total_pnl": round(total_pnl, 2),
            "avg_pnl": round(avg_pnl, 2),
            "avg_profit": round(avg_profit, 2),
            "avg_loss": round(avg_loss, 2),
            "profit_factor": round(profit_factor, 2),
            "max_drawdown": round(max_drawdown, 2),
            "sharpe_ratio": round(sharpe_ratio, 2),
            "best_trade": round(max(pnls), 2) if pnls else 0,
            "worst_trade": round(min(pnls), 2) if pnls else 0
        }
        
        return performance
    
    def get_agent_performance_report(self) -> Dict:
        """
        获取各Agent表现报告
        
        Returns:
            Agent表现字典
        """
        report = {}
        
        for agent_name, perf in self.agent_performance.items():
            report[agent_name] = {
                "total_signals": perf['total_signals'],
                "correct_predictions": perf['correct_predictions'],
                "accuracy": round(perf['accuracy'], 3)
            }
        
        return report
    
    def generate_performance_report(self, days: int = 7) -> Dict:
        """
        生成完整性能报告
        
        Args:
            days: 统计天数
        
        Returns:
            完整报告字典
        """
        report = {
            "generated_at": datetime.now().isoformat(),
            "overall_performance": self.get_overall_performance(days),
            "agent_performance": self.get_agent_performance_report(),
            "recommendations": self._generate_recommendations(days)
        }
        
        return report
    
    def _calculate_max_drawdown(self, pnls: List[float]) -> float:
        """计算最大回撤"""
        if not pnls:
            return 0.0
        
        cumulative = 0
        max_cumulative = 0
        max_drawdown = 0
        
        for pnl in pnls:
            cumulative += pnl
            max_cumulative = max(max_cumulative, cumulative)
            drawdown = max_cumulative - cumulative
            max_drawdown = max(max_drawdown, drawdown)
        
        return max_drawdown
    
    def _calculate_sharpe_ratio(self, pnls: List[float], risk_free_rate: float = 0.02) -> float:
        """计算夏普比率（简化版）"""
        if not pnls or len(pnls) < 2:
            return 0.0
        
        import statistics
        
        avg_return = statistics.mean(pnls)
        std_dev = statistics.stdev(pnls) if len(pnls) > 1 else 1
        
        if std_dev == 0:
            return 0.0
        
        # 年化夏普比率
        sharpe = (avg_return - risk_free_rate / 252) / std_dev * (252 ** 0.5)
        
        return sharpe
    
    def _empty_performance(self, days: int) -> Dict:
        """返回空性能数据"""
        return {
            "period_days": days,
            "total_trades": 0,
            "win_rate": 0,
            "total_pnl": 0,
            "avg_pnl": 0,
            "profit_factor": 0,
            "max_drawdown": 0,
            "sharpe_ratio": 0
        }
    
    def _generate_recommendations(self, days: int) -> List[str]:
        """基于性能生成建议"""
        perf = self.get_overall_performance(days)
        recommendations = []
        
        win_rate = perf.get('win_rate', 0)
        profit_factor = perf.get('profit_factor', 0)
        max_drawdown = perf.get('max_drawdown', 0)
        
        if win_rate < 0.45:
            recommendations.append("⚠️ 胜率偏低，建议审查入场策略或降低交易频率")
        
        if profit_factor < 1.5:
            recommendations.append("💡 盈亏比不佳，考虑优化止盈止损设置")
        
        if max_drawdown > 0.15:
            recommendations.append("🛑 回撤过大，建议降低仓位或增加风控措施")
        
        if perf.get('total_trades', 0) == 0:
            recommendations.append("📉 无交易记录，可能需要放宽信号条件")
        
        if not recommendations:
            recommendations.append("✅ 系统表现良好，继续保持")
        
        return recommendations
