"""
交易复盘器
交易后自动复盘分析，评估交易质量并提出改进建议

作者：AI Trading System
创建日期：2026-07-04
"""

from datetime import datetime, timedelta
from typing import Dict, Optional, List
import numpy as np

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class TradeReviewer:
    """
    交易复盘器
    自动评估交易质量，生成改进建议
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化交易复盘器
        
        Args:
            config: 复盘配置字典
        """
        self.config = config or {}
        
        # 复盘历史
        self.review_history = []
        
        # 统计数据
        self.stats = {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'total_profit': 0.0,
            'total_loss': 0.0,
            'avg_win': 0.0,
            'avg_loss': 0.0,
            'win_rate': 0.0,
            'profit_factor': 0.0
        }
        
        logger.info("✅ TradeReviewer 初始化完成")
    
    def review_trade(self, trade_record: Dict, market_data: Dict = None) -> Dict:
        """
        复盘单笔交易
        
        Args:
            trade_record: 交易记录
            market_data: 市场数据（用于评估入场/出场时机）
            
        Returns:
            Dict: 复盘报告
        """
        review = {
            'trade_id': trade_record.get('order_id', 'N/A'),
            'timestamp': datetime.now().isoformat(),
            'trade_type': trade_record.get('type', 'N/A'),
            'entry_price': trade_record.get('entry_price', 0),
            'exit_price': trade_record.get('exit_price', 0),
            'volume': trade_record.get('volume', 0),
            'profit': trade_record.get('profit', 0),
            'is_profit': trade_record.get('is_profit', False),
            'analysis': {},
            'suggestions': []
        }
        
        # 1. 评估入场质量
        entry_quality = self._evaluate_entry_quality(trade_record, market_data)
        review['analysis']['entry_quality'] = entry_quality
        
        # 2. 评估止损/止盈设置
        sl_tp_quality = self._evaluate_sl_tp(trade_record)
        review['analysis']['sl_tp_quality'] = sl_tp_quality
        
        # 3. 评估持仓时间
        holding_time_analysis = self._evaluate_holding_time(trade_record)
        review['analysis']['holding_time'] = holding_time_analysis
        
        # 4. 评估盈亏比
        risk_reward_analysis = self._evaluate_risk_reward(trade_record)
        review['analysis']['risk_reward'] = risk_reward_analysis
        
        # 5. 生成改进建议
        suggestions = self._generate_suggestions(review)
        review['suggestions'] = suggestions
        
        # 6. 更新统计数据
        self._update_stats(trade_record)
        
        # 7. 记录复盘
        self._record_review(review)
        
        logger.info(f"📋 交易复盘完成: {trade_record.get('type')} - {'盈利' if trade_record.get('is_profit') else '亏损'}")
        
        return review
    
    def _evaluate_entry_quality(self, trade_record: Dict, market_data: Dict) -> Dict:
        """评估入场质量"""
        entry_price = trade_record.get('entry_price', 0)
        
        if not market_data or not entry_price:
            return {'score': 0.5, 'reason': '数据不足'}
        
        try:
            candles = market_data.get('candles')
            if candles is None or len(candles) < 5:
                return {'score': 0.5, 'reason': 'K线数据不足'}
            
            # 获取入场时的K线
            recent_candles = candles.tail(5)
            entry_candle = recent_candles.iloc[-1]
            
            # 计算入场位置（相对于K线范围）
            candle_range = entry_candle['high'] - entry_candle['low']
            
            if candle_range == 0:
                return {'score': 0.5, 'reason': 'K线范围为0'}
            
            # 多头入场：靠近低点更好
            # 空头入场：靠近高点更好
            trade_type = trade_record.get('type')
            
            if trade_type == 'BUY':
                entry_position = (entry_price - entry_candle['low']) / candle_range
                # 理想位置：0.3-0.5（靠近低点但不是最低点）
                if 0.2 <= entry_position <= 0.5:
                    score = 0.8 + (0.5 - entry_position) * 0.4
                elif entry_position < 0.2:
                    score = 0.9
                elif entry_position > 0.7:
                    score = 0.3
                else:
                    score = 0.5
            else:  # SELL
                entry_position = (entry_candle['high'] - entry_price) / candle_range
                # 理想位置：0.3-0.5（靠近高点但不是最高点）
                if 0.2 <= entry_position <= 0.5:
                    score = 0.8 + (0.5 - entry_position) * 0.4
                elif entry_position < 0.2:
                    score = 0.9
                elif entry_position > 0.7:
                    score = 0.3
                else:
                    score = 0.5
            
            score = max(0.0, min(1.0, score))
            
            # 添加额外评估因素
            additional_factors = []
            
            # 检查是否在支撑/阻力位附近
            if self._is_near_level(entry_price, candles):
                additional_factors.append("在关键价位附近入场")
                score = min(1.0, score + 0.1)
            
            return {
                'score': round(score, 2),
                'reason': f"入场位置评分: {score:.2f}",
                'additional_factors': additional_factors,
                'entry_candle': {
                    'open': entry_candle['open'],
                    'high': entry_candle['high'],
                    'low': entry_candle['low'],
                    'close': entry_candle['close'],
                    'range': candle_range
                }
            }
        
        except Exception as e:
            logger.error(f"❌ 入场质量评估失败: {e}")
            return {'score': 0.5, 'reason': f"评估异常: {str(e)}"}
    
    def _evaluate_sl_tp(self, trade_record: Dict) -> Dict:
        """评估止损/止盈设置"""
        sl = trade_record.get('sl', 0)
        tp = trade_record.get('tp', 0)
        entry_price = trade_record.get('entry_price', 0)
        
        if not entry_price or not sl:
            return {'score': 0.3, 'reason': '缺少止损或入场价格'}
        
        # 计算止损距离
        sl_distance = abs(entry_price - sl)
        
        # 计算止盈距离（如果有）
        tp_distance = abs(entry_price - tp) if tp else 0
        
        # 评估止损合理性（不应过小或过大）
        if sl_distance < entry_price * 0.001:  # 小于0.1%
            sl_score = 0.3
            sl_reason = '止损过近'
        elif sl_distance > entry_price * 0.02:  # 大于2%
            sl_score = 0.4
            sl_reason = '止损过远'
        else:
            sl_score = 0.8
            sl_reason = '止损设置合理'
        
        # 评估盈亏比
        if tp_distance > 0:
            risk_reward_ratio = tp_distance / sl_distance
            if risk_reward_ratio >= 2.0:
                rr_score = 0.9
                rr_reason = f"盈亏比优秀: {risk_reward_ratio:.1f}:1"
            elif risk_reward_ratio >= 1.5:
                rr_score = 0.7
                rr_reason = f"盈亏比良好: {risk_reward_ratio:.1f}:1"
            elif risk_reward_ratio >= 1.0:
                rr_score = 0.5
                rr_reason = f"盈亏比一般: {risk_reward_ratio:.1f}:1"
            else:
                rr_score = 0.3
                rr_reason = f"盈亏比不足: {risk_reward_ratio:.1f}:1"
        else:
            rr_score = 0.4
            rr_reason = '未设置止盈'
        
        # 综合评分
        overall_score = (sl_score * 0.6 + rr_score * 0.4)
        
        return {
            'score': round(overall_score, 2),
            'reason': f"{sl_reason}, {rr_reason}",
            'sl_distance': round(sl_distance, 2),
            'tp_distance': round(tp_distance, 2),
            'risk_reward_ratio': round(tp_distance / sl_distance, 2) if sl_distance > 0 else 0,
            'sl_score': sl_score,
            'rr_score': rr_score
        }
    
    def _evaluate_holding_time(self, trade_record: Dict) -> Dict:
        """评估持仓时间"""
        entry_time = trade_record.get('entry_time')
        exit_time = trade_record.get('exit_time') or datetime.now()
        
        if not entry_time:
            return {'score': 0.5, 'reason': '缺少入场时间'}
        
        # 计算持仓时间
        if isinstance(entry_time, str):
            entry_time = datetime.fromisoformat(entry_time)
        
        holding_seconds = (exit_time - entry_time).total_seconds()
        holding_minutes = holding_seconds / 60
        
        # 评估持仓时间是否合理
        if holding_minutes < 5:
            score = 0.4
            reason = '持仓时间过短（<5分钟）'
        elif holding_minutes < 30:
            score = 0.7
            reason = '持仓时间合理（5-30分钟）'
        elif holding_minutes < 120:
            score = 0.8
            reason = '持仓时间良好（30-120分钟）'
        elif holding_minutes < 480:
            score = 0.6
            reason = '持仓时间较长（2-8小时）'
        else:
            score = 0.3
            reason = '持仓时间过长（>8小时）'
        
        return {
            'score': round(score, 2),
            'reason': reason,
            'holding_minutes': round(holding_minutes, 1),
            'holding_seconds': round(holding_seconds, 0)
        }
    
    def _evaluate_risk_reward(self, trade_record: Dict) -> Dict:
        """评估盈亏比"""
        profit = trade_record.get('profit', 0)
        sl = trade_record.get('sl', 0)
        entry_price = trade_record.get('entry_price', 0)
        
        if not entry_price or not sl:
            return {'score': 0.5, 'reason': '数据不足'}
        
        # 计算风险金额（如果止损被触发）
        sl_distance = abs(entry_price - sl)
        volume = trade_record.get('volume', 0.01)
        
        # 黄金每手每点价值约$10
        risk_amount = sl_distance * volume * 10
        
        if risk_amount <= 0:
            return {'score': 0.5, 'reason': '风险金额计算错误'}
        
        # 实际盈亏比
        if profit > 0:
            actual_rr = profit / risk_amount
            if actual_rr >= 2.0:
                score = 0.9
                reason = f"实际盈亏比优秀: {actual_rr:.1f}:1"
            elif actual_rr >= 1.5:
                score = 0.7
                reason = f"实际盈亏比良好: {actual_rr:.1f}:1"
            else:
                score = 0.5
                reason = f"实际盈亏比一般: {actual_rr:.1f}:1"
        else:
            actual_rr = 0
            score = 0.3
            reason = f"交易亏损，风险金额: ${risk_amount:.2f}"
        
        return {
            'score': round(score, 2),
            'reason': reason,
            'risk_amount': round(risk_amount, 2),
            'profit': round(profit, 2),
            'actual_risk_reward': round(actual_rr, 2) if actual_rr else 0
        }
    
    def _is_near_level(self, price: float, candles) -> bool:
        """检查价格是否在关键价位附近"""
        try:
            # 计算近期支撑/阻力位
            recent_high = candles['high'].tail(20).max()
            recent_low = candles['low'].tail(20).min()
            
            # 检查是否在关键价位附近（0.1%范围内）
            tolerance = price * 0.001
            
            if abs(price - recent_high) < tolerance or abs(price - recent_low) < tolerance:
                return True
            
            return False
        except Exception:
            return False
    
    def _generate_suggestions(self, review: Dict) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        # 根据入场质量生成建议
        entry_score = review['analysis']['entry_quality']['score']
        if entry_score < 0.5:
            suggestions.append("💡 建议优化入场时机，尽量在支撑/阻力位附近入场")
        
        # 根据止损/止盈生成建议
        sl_tp_score = review['analysis']['sl_tp_quality']['score']
        if sl_tp_score < 0.5:
            suggestions.append("💡 建议设置合理的止损和止盈，目标盈亏比至少1.5:1")
        
        # 根据持仓时间生成建议
        holding_score = review['analysis']['holding_time']['score']
        if holding_score < 0.5:
            suggestions.append("💡 建议关注持仓时间，避免过短或过长的持仓")
        
        # 根据盈亏比生成建议
        rr_score = review['analysis']['risk_reward']['score']
        if rr_score < 0.5:
            suggestions.append("💡 建议提高盈亏比，减少高风险低回报的交易")
        
        # 如果交易亏损
        if not review['is_profit']:
            suggestions.append("💡 分析亏损原因，考虑调整策略或风控参数")
        
        # 如果交易盈利但评分不高
        if review['is_profit'] and (entry_score < 0.7 or sl_tp_score < 0.7):
            suggestions.append("💡 虽然盈利，但入场或风控设置仍有优化空间")
        
        return suggestions
    
    def _update_stats(self, trade_record: Dict):
        """更新统计数据"""
        self.stats['total_trades'] += 1
        
        profit = trade_record.get('profit', 0)
        
        if profit > 0:
            self.stats['winning_trades'] += 1
            self.stats['total_profit'] += profit
        elif profit < 0:
            self.stats['losing_trades'] += 1
            self.stats['total_loss'] += abs(profit)
        
        # 计算统计指标
        if self.stats['winning_trades'] > 0:
            self.stats['avg_win'] = self.stats['total_profit'] / self.stats['winning_trades']
        
        if self.stats['losing_trades'] > 0:
            self.stats['avg_loss'] = self.stats['total_loss'] / self.stats['losing_trades']
        
        if self.stats['total_trades'] > 0:
            self.stats['win_rate'] = self.stats['winning_trades'] / self.stats['total_trades']
        
        if self.stats['total_loss'] > 0:
            self.stats['profit_factor'] = self.stats['total_profit'] / self.stats['total_loss']
    
    def _record_review(self, review: Dict):
        """记录复盘到历史"""
        self.review_history.append(review)
        
        # 保持历史记录在合理范围内
        if len(self.review_history) > 100:
            self.review_history = self.review_history[-100:]
    
    def get_statistics(self) -> Dict:
        """获取统计数据"""
        return {
            'total_trades': self.stats['total_trades'],
            'winning_trades': self.stats['winning_trades'],
            'losing_trades': self.stats['losing_trades'],
            'win_rate': round(self.stats['win_rate'] * 100, 2),
            'total_profit': round(self.stats['total_profit'], 2),
            'total_loss': round(self.stats['total_loss'], 2),
            'net_profit': round(self.stats['total_profit'] - self.stats['total_loss'], 2),
            'avg_win': round(self.stats['avg_win'], 2),
            'avg_loss': round(self.stats['avg_loss'], 2),
            'profit_factor': round(self.stats['profit_factor'], 2),
            'recent_reviews': self.review_history[-5:]
        }
    
    def get_review_history(self) -> List[Dict]:
        """获取复盘历史"""
        return self.review_history
