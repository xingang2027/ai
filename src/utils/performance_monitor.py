"""
交易性能监测与数据分析模块

功能：
1. 实时记录每笔交易的详细数据
2. 计算关键绩效指标（KPI）
3. 分析策略表现和参数效果
4. 提供参数优化建议
5. 自动生成改进报告
"""

import json
import os
import portalocker
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# 项目根目录: utils -> src -> project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class PerformanceMonitor:
    """交易性能监测器"""
    
    def __init__(self, data_dir: str = None):
        self.data_dir = Path(data_dir) if data_dir else PROJECT_ROOT / "data" / "performance"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # 数据存储文件
        self.trades_file = self.data_dir / "trades.json"
        self.metrics_file = self.data_dir / "metrics.json"
        self.parameters_file = self.data_dir / "parameters_history.json"
        
        # 内存缓存
        self.trades = self._load_trades()
        self.current_parameters = {}
        
        logger.info(f"📊 PerformanceMonitor 初始化完成，已加载 {len(self.trades)} 条交易记录")
    
    def _load_trades(self) -> List[Dict]:
        """加载历史交易数据"""
        if self.trades_file.exists():
            try:
                with open(self.trades_file, 'r', encoding='utf-8') as f:
                    portalocker.lock(f, portalocker.LOCK_SH)
                    return json.load(f)
            except Exception as e:
                logger.warning(f"⚠️ 加载交易数据失败: {e}")
                return []
        return []
    
    def _save_trades(self):
        """保存交易数据"""
        try:
            with open(self.trades_file, 'w', encoding='utf-8') as f:
                portalocker.lock(f, portalocker.LOCK_EX)
                json.dump(self.trades, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
        except Exception as e:
            logger.error(f"❌ 保存交易数据失败: {e}")
    
    def record_trade(self, trade_data: Dict):
        """
        记录一笔交易
        
        Args:
            trade_data: {
                'ticket': 订单号,
                'symbol': 'XAUUSD',
                'direction': 'BUY' or 'SELL',
                'entry_price': 入场价格,
                'exit_price': 出场价格,
                'volume': 手数,
                'sl_points': 止损点数,
                'tp_points': 止盈点数,
                'profit': 盈亏金额,
                'profit_points': 盈亏点数,
                'entry_time': 入场时间,
                'exit_time': 出场时间,
                'holding_time': 持仓时长(分钟),
                'entry_type': 入场类型 (市价/限价/智能挂单),
                'confidence': 置信度,
                'atr_value': ATR值,
                'volatility_state': 波动率状态,
                'parameters': 使用的参数快照
            }
        """
        trade_record = {
            **trade_data,
            'recorded_at': datetime.now().isoformat(),
            'trade_id': len(self.trades) + 1
        }
        
        self.trades.append(trade_record)
        self._save_trades()
        
        logger.info(f"📝 记录交易 #{trade_record['trade_id']}: "
                   f"{trade_data['direction']} {trade_data['symbol']} "
                   f"盈亏: ${trade_data['profit']:.2f} ({trade_data['profit_points']}点)")
    
    def calculate_metrics(self, period_days: int = 30) -> Dict:
        """
        计算绩效指标
        
        Args:
            period_days: 统计周期（天）
        
        Returns:
            绩效指标字典
        """
        cutoff_date = datetime.now() - timedelta(days=period_days)
        
        # 筛选周期内的交易
        recent_trades = [
            t for t in self.trades
            if datetime.fromisoformat(t['exit_time']) > cutoff_date
        ]
        
        if not recent_trades:
            return {
                'period_days': period_days,
                'total_trades': 0,
                'message': '周期内无交易数据'
            }
        
        # 基础统计
        total_trades = len(recent_trades)
        winning_trades = [t for t in recent_trades if t['profit'] > 0]
        losing_trades = [t for t in recent_trades if t['profit'] <= 0]
        
        win_count = len(winning_trades)
        loss_count = len(losing_trades)
        win_rate = win_count / total_trades if total_trades > 0 else 0
        
        # 盈亏统计
        total_profit = sum(t['profit'] for t in recent_trades)
        avg_profit = total_profit / total_trades if total_trades > 0 else 0
        
        winning_profits = [t['profit'] for t in winning_trades]
        losing_losses = [abs(t['profit']) for t in losing_trades]
        
        avg_win = sum(winning_profits) / len(winning_profits) if winning_profits else 0
        avg_loss = sum(losing_losses) / len(losing_losses) if losing_losses else 0
        
        profit_factor = sum(winning_profits) / sum(losing_losses) if losing_losses else float('inf')
        
        # 风险收益比
        risk_reward_ratio = avg_win / avg_loss if avg_loss > 0 else 0
        
        # 最大连续亏损
        max_consecutive_losses = self._calculate_max_consecutive_losses(recent_trades)
        
        # 平均持仓时间
        avg_holding_time = sum(t['holding_time'] for t in recent_trades) / total_trades
        
        # 入场类型分析
        entry_type_stats = self._analyze_entry_types(recent_trades)
        
        # 波动率状态分析
        volatility_stats = self._analyze_volatility_states(recent_trades)
        
        metrics = {
            'period_days': period_days,
            'calculated_at': datetime.now().isoformat(),
            
            # 基础指标
            'total_trades': total_trades,
            'win_count': win_count,
            'loss_count': loss_count,
            'win_rate': round(win_rate * 100, 2),
            
            # 盈亏指标
            'total_profit': round(total_profit, 2),
            'avg_profit': round(avg_profit, 2),
            'avg_win': round(avg_win, 2),
            'avg_loss': round(avg_loss, 2),
            'profit_factor': round(profit_factor, 2),
            'risk_reward_ratio': round(risk_reward_ratio, 2),
            
            # 风险指标
            'max_consecutive_losses': max_consecutive_losses,
            'avg_holding_time_minutes': round(avg_holding_time, 1),
            
            # 详细分析
            'entry_type_analysis': entry_type_stats,
            'volatility_analysis': volatility_stats,
            
            # 原始数据
            'recent_trades_summary': [
                {
                    'trade_id': t['trade_id'],
                    'direction': t['direction'],
                    'profit': t['profit'],
                    'profit_points': t['profit_points'],
                    'entry_type': t.get('entry_type', 'unknown')
                }
                for t in recent_trades[-10:]  # 最近10笔
            ]
        }
        
        # 保存指标
        self._save_metrics(metrics)
        
        return metrics
    
    def _calculate_max_consecutive_losses(self, trades: List[Dict]) -> int:
        """计算最大连续亏损次数"""
        max_consecutive = 0
        current_consecutive = 0
        
        for trade in trades:
            if trade['profit'] <= 0:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0
        
        return max_consecutive
    
    def _analyze_entry_types(self, trades: List[Dict]) -> Dict:
        """分析不同入场类型的表现"""
        entry_types = {}
        
        for trade in trades:
            entry_type = trade.get('entry_type', 'unknown')
            if entry_type not in entry_types:
                entry_types[entry_type] = {
                    'count': 0,
                    'wins': 0,
                    'total_profit': 0,
                    'avg_profit': 0
                }
            
            entry_types[entry_type]['count'] += 1
            if trade['profit'] > 0:
                entry_types[entry_type]['wins'] += 1
            entry_types[entry_type]['total_profit'] += trade['profit']
        
        # 计算平均值和胜率
        for entry_type, stats in entry_types.items():
            stats['win_rate'] = round(stats['wins'] / stats['count'] * 100, 2) if stats['count'] > 0 else 0
            stats['avg_profit'] = round(stats['total_profit'] / stats['count'], 2) if stats['count'] > 0 else 0
        
        return entry_types
    
    def _analyze_volatility_states(self, trades: List[Dict]) -> Dict:
        """分析不同波动率状态下的表现"""
        volatility_states = {}
        
        for trade in trades:
            vol_state = trade.get('volatility_state', 'UNKNOWN')
            if vol_state not in volatility_states:
                volatility_states[vol_state] = {
                    'count': 0,
                    'wins': 0,
                    'total_profit': 0,
                    'avg_sl_points': 0,
                    'sl_points_list': []
                }
            
            volatility_states[vol_state]['count'] += 1
            if trade['profit'] > 0:
                volatility_states[vol_state]['wins'] += 1
            volatility_states[vol_state]['total_profit'] += trade['profit']
            volatility_states[vol_state]['sl_points_list'].append(trade.get('sl_points', 0))
        
        # 计算统计值
        for state, stats in volatility_states.items():
            stats['win_rate'] = round(stats['wins'] / stats['count'] * 100, 2) if stats['count'] > 0 else 0
            stats['avg_profit'] = round(stats['total_profit'] / stats['count'], 2) if stats['count'] > 0 else 0
            stats['avg_sl_points'] = round(
                sum(stats['sl_points_list']) / len(stats['sl_points_list']), 
                1
            ) if stats['sl_points_list'] else 0
            del stats['sl_points_list']  # 清理临时数据
        
        return volatility_states
    
    def _save_metrics(self, metrics: Dict):
        """保存绩效指标"""
        try:
            # 读取历史指标
            history = []
            if self.metrics_file.exists():
                try:
                    with open(self.metrics_file, 'r', encoding='utf-8') as f:
                        portalocker.lock(f, portalocker.LOCK_SH)
                        history = json.load(f)
                except (json.JSONDecodeError, IOError, OSError):
                    history = []
            
            # 添加新指标
            history.append(metrics)
            
            # 只保留最近 100 条记录
            if len(history) > 100:
                history = history[-100:]
            
            with open(self.metrics_file, 'w', encoding='utf-8') as f:
                portalocker.lock(f, portalocker.LOCK_EX)
                json.dump(history, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
                
        except Exception as e:
            logger.error(f"❌ 保存绩效指标失败: {e}")
    
    def generate_optimization_suggestions(self, metrics: Dict) -> Dict:
        """
        生成参数优化建议
        
        Args:
            metrics: 当前绩效指标
        
        Returns:
            优化建议字典
        """
        suggestions = {
            'generated_at': datetime.now().isoformat(),
            'current_performance': {
                'win_rate': metrics.get('win_rate', 0),
                'profit_factor': metrics.get('profit_factor', 0),
                'risk_reward_ratio': metrics.get('risk_reward_ratio', 0)
            },
            'suggestions': []
        }
        
        win_rate = metrics.get('win_rate', 0)
        profit_factor = metrics.get('profit_factor', 0)
        risk_reward = metrics.get('risk_reward_ratio', 0)
        
        # 分析胜率
        if win_rate < 40:
            suggestions['suggestions'].append({
                'priority': 'HIGH',
                'category': 'ENTRY_QUALITY',
                'issue': f'胜率偏低 ({win_rate}%)',
                'suggestion': '考虑提高入场置信度阈值，或优化多空规则平衡',
                'action': '提高 min_confidence 从 0.5 到 0.6'
            })
        elif win_rate > 65:
            suggestions['suggestions'].append({
                'priority': 'INFO',
                'category': 'ENTRY_QUALITY',
                'issue': f'胜率优秀 ({win_rate}%)',
                'suggestion': '可以考虑适度增加仓位或降低止盈目标以获取更多利润',
                'action': '保持当前策略'
            })
        
        # 分析盈亏比
        if risk_reward < 1.5:
            suggestions['suggestions'].append({
                'priority': 'HIGH',
                'category': 'RISK_REWARD',
                'issue': f'风险收益比偏低 ({risk_reward})',
                'suggestion': '提高止盈倍数或收紧止损',
                'action': '将 risk_reward_ratio 从 2.0 提高到 2.5'
            })
        elif risk_reward > 3.0:
            suggestions['suggestions'].append({
                'priority': 'INFO',
                'category': 'RISK_REWARD',
                'issue': f'风险收益比很高 ({risk_reward})',
                'suggestion': '策略表现优秀，可考虑增加交易频率',
                'action': '保持当前配置'
            })
        
        # 分析盈利因子
        if profit_factor < 1.2:
            suggestions['suggestions'].append({
                'priority': 'CRITICAL',
                'category': 'PROFITABILITY',
                'issue': f'盈利因子偏低 ({profit_factor})',
                'suggestion': '策略可能处于亏损状态，需要大幅调整',
                'action': '暂停自动交易，重新评估策略'
            })
        elif profit_factor > 2.0:
            suggestions['suggestions'].append({
                'priority': 'INFO',
                'category': 'PROFITABILITY',
                'issue': f'盈利因子优秀 ({profit_factor})',
                'suggestion': '策略盈利能力强劲',
                'action': '可以考虑适度扩大仓位'
            })
        
        # 分析入场类型表现
        entry_analysis = metrics.get('entry_type_analysis', {})
        if entry_analysis:
            best_entry = max(entry_analysis.items(), key=lambda x: x[1].get('win_rate', 0))
            worst_entry = min(entry_analysis.items(), key=lambda x: x[1].get('win_rate', 0))
            
            if best_entry[1]['win_rate'] > 70:
                suggestions['suggestions'].append({
                    'priority': 'MEDIUM',
                    'category': 'ENTRY_TYPE',
                    'issue': f'{best_entry[0]} 表现优异 (胜率 {best_entry[1]["win_rate"]}%)',
                    'suggestion': f'优先使用 {best_entry[0]} 入场方式',
                    'action': '调整 order_type 配置'
                })
        
        # 分析波动率状态
        vol_analysis = metrics.get('volatility_analysis', {})
        if vol_analysis:
            for state, stats in vol_analysis.items():
                if stats['count'] > 5 and stats['win_rate'] < 35:
                    suggestions['suggestions'].append({
                        'priority': 'MEDIUM',
                        'category': 'VOLATILITY',
                        'issue': f'{state} 波动率下表现不佳 (胜率 {stats["win_rate"]}%)',
                        'suggestion': f'在 {state} 波动率时减少交易或调整止损倍数',
                        'action': f'调整 {state.lower()} 状态的 ATR 倍数'
                    })
        
        # 排序建议（按优先级）
        priority_order = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3, 'INFO': 4}
        suggestions['suggestions'].sort(key=lambda x: priority_order.get(x['priority'], 5))
        
        return suggestions
    
    def get_performance_report(self, period_days: int = 30) -> Dict:
        """
        生成完整的性能报告
        
        Args:
            period_days: 统计周期
        
        Returns:
            完整报告
        """
        # 计算指标
        metrics = self.calculate_metrics(period_days)
        
        # 生成建议
        suggestions = self.generate_optimization_suggestions(metrics)
        
        report = {
            'report_generated_at': datetime.now().isoformat(),
            'period_days': period_days,
            'performance_metrics': metrics,
            'optimization_suggestions': suggestions,
            'summary': self._generate_summary(metrics, suggestions)
        }
        
        # 保存报告
        report_file = self.data_dir / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                portalocker.lock(f, portalocker.LOCK_EX)
                json.dump(report, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            logger.info(f"📊 性能报告已保存: {report_file}")
        except Exception as e:
            logger.error(f"❌ 保存报告失败: {e}")
        
        return report
    
    def _generate_summary(self, metrics: Dict, suggestions: Dict) -> str:
        """生成报告摘要"""
        if metrics.get('total_trades', 0) == 0:
            return "周期内无交易数据"
        
        summary_parts = []
        
        # 总体表现
        win_rate = metrics.get('win_rate', 0)
        total_profit = metrics.get('total_profit', 0)
        
        if total_profit > 0:
            summary_parts.append(f"✅ 盈利 ${total_profit:.2f}")
        else:
            summary_parts.append(f"❌ 亏损 ${abs(total_profit):.2f}")
        
        summary_parts.append(f"胜率 {win_rate}%")
        summary_parts.append(f"共 {metrics['total_trades']} 笔交易")
        
        # 关键问题
        critical_suggestions = [
            s for s in suggestions.get('suggestions', [])
            if s['priority'] in ['CRITICAL', 'HIGH']
        ]
        
        if critical_suggestions:
            summary_parts.append(f"\n⚠️ 发现 {len(critical_suggestions)} 个需要关注的问题")
            for s in critical_suggestions[:3]:  # 最多显示3个
                summary_parts.append(f"  - {s['issue']}: {s['action']}")
        
        return "\n".join(summary_parts)
    
    def export_data(self, format: str = 'json') -> str:
        """
        导出数据
        
        Args:
            format: 导出格式 ('json' 或 'csv')
        
        Returns:
            导出的文件路径
        """
        if format == 'json':
            export_file = self.data_dir / f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(export_file, 'w', encoding='utf-8') as f:
                portalocker.lock(f, portalocker.LOCK_EX)
                json.dump({
                    'trades': self.trades,
                    'exported_at': datetime.now().isoformat()
                }, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            return str(export_file)
        
        elif format == 'csv':
            import csv
            export_file = self.data_dir / f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            
            if not self.trades:
                return "无数据可导出"
            
            with open(export_file, 'w', newline='', encoding='utf-8-sig') as f:
                portalocker.lock(f, portalocker.LOCK_EX)
                writer = csv.DictWriter(f, fieldnames=self.trades[0].keys())
                writer.writeheader()
                writer.writerows(self.trades)
                f.flush()
                os.fsync(f.fileno())
            
            return str(export_file)
        
        else:
            raise ValueError(f"不支持的格式: {format}")
