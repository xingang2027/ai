"""
策略引擎
将策略库与信号生成和执行关联起来，实现策略驱动的交易决策

作者：AI Trading System
创建日期：2026-07-04
"""

from datetime import datetime, timedelta
from typing import Dict, Optional, List
from enum import Enum

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class StrategyType(Enum):
    TREND_FOLLOWING = "trend_following"
    MEAN_REVERSION = "mean_reversion"
    BREAKOUT = "breakout"
    MOMENTUM = "momentum"
    MULTI_TIMEFRAME = "multi_timeframe"
    GRID_TRADING = "grid_trading"
    SCALPING = "scalping"
    CONTRARIAN = "contrarian"
    SWING_TRADING = "swing_trading"
    HYBRID = "hybrid"


# 策略参数配置
STRATEGY_PARAMS = {
    'trend_following': {
        'stop_loss_pct': 0.02,
        'take_profit_pct': 0.04,
        'position_size': 0.5,
        'min_trend_strength': 0.5,
        'signal_confidence_threshold': 0.6
    },
    'mean_reversion': {
        'stop_loss_pct': 0.015,
        'take_profit_pct': 0.02,
        'position_size': 0.4,
        'max_volatility': 0.4,
        'signal_confidence_threshold': 0.55
    },
    'breakout': {
        'stop_loss_pct': 0.03,
        'take_profit_pct': 0.06,
        'position_size': 0.6,
        'min_volatility': 0.5,
        'signal_confidence_threshold': 0.7
    },
    'momentum': {
        'stop_loss_pct': 0.025,
        'take_profit_pct': 0.05,
        'position_size': 0.45,
        'min_momentum': 0.3,
        'signal_confidence_threshold': 0.6
    },
    'multi_timeframe': {
        'stop_loss_pct': 0.02,
        'take_profit_pct': 0.04,
        'position_size': 0.5,
        'required_timeframes': 2,
        'signal_confidence_threshold': 0.65
    },
    'grid_trading': {
        'grid_interval': 0.01,
        'position_size': 0.1,
        'max_grid_levels': 10,
        'signal_confidence_threshold': 0.5
    },
    'scalping': {
        'stop_loss_pct': 0.005,
        'take_profit_pct': 0.01,
        'position_size': 0.3,
        'max_holding_minutes': 30,
        'signal_confidence_threshold': 0.55
    },
    'contrarian': {
        'stop_loss_pct': 0.02,
        'take_profit_pct': 0.03,
        'position_size': 0.35,
        'extreme_sentiment_threshold': 0.85,
        'signal_confidence_threshold': 0.6
    },
    'swing_trading': {
        'stop_loss_pct': 0.03,
        'take_profit_pct': 0.06,
        'position_size': 0.55,
        'min_trend_duration_hours': 24,
        'signal_confidence_threshold': 0.65
    },
    'hybrid': {
        'stop_loss_pct': 0.02,
        'take_profit_pct': 0.04,
        'position_size': 0.5,
        'signal_confidence_threshold': 0.6
    }
}


class StrategyEngine:
    """
    策略引擎
    根据当前策略类型处理信号，应用策略参数
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化策略引擎
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        
        # 当前策略
        self.current_strategy = self.config.get('current_strategy', 'hybrid')
        self.strategy_params = STRATEGY_PARAMS.get(self.current_strategy, STRATEGY_PARAMS['hybrid'])
        
        # 策略性能跟踪
        self.strategy_performance = {
            'total_signals': 0,
            'passed_signals': 0,
            'total_trades': 0,
            'winning_trades': 0,
            'total_profit': 0.0,
            'last_update': datetime.now()
        }
        
        # 信号历史
        self.signal_history = []
        
        # 最大历史记录数
        self.max_history_size = self.config.get('max_history_size', 100)
        
        logger.info(f"✅ StrategyEngine 初始化完成 - 当前策略: {self.current_strategy}")
    
    def set_strategy(self, strategy_id: str):
        """
        设置当前策略
        
        Args:
            strategy_id: 策略ID
        """
        if strategy_id in STRATEGY_PARAMS:
            self.current_strategy = strategy_id
            self.strategy_params = STRATEGY_PARAMS[strategy_id]
            logger.info(f"📊 策略已切换: {strategy_id}")
            return True
        else:
            logger.warning(f"❌ 策略不存在: {strategy_id}")
            return False
    
    def get_strategy_params(self) -> Dict:
        """获取当前策略参数"""
        return self.strategy_params.copy()
    
    def filter_signal_by_strategy(self, signal: Dict, market_data: Dict = None) -> Dict:
        """
        根据当前策略过滤信号
        
        Args:
            signal: 原始交易信号
            market_data: 市场数据
            
        Returns:
            Dict: 过滤结果
        """
        signal_type = signal.get('type', 'HOLD')
        
        if signal_type == 'HOLD':
            return {
                'result': 'PASS',
                'signal': signal,
                'reason': 'HOLD信号无需策略过滤',
                'strategy_applied': False
            }
        
        # 获取策略参数
        params = self.strategy_params
        
        # 1. 检查置信度阈值
        confidence = signal.get('confidence', 0.0)
        if confidence < params.get('signal_confidence_threshold', 0.5):
            return {
                'result': 'BLOCKED',
                'signal': signal,
                'reason': f"置信度不足 ({confidence:.2%} < {params['signal_confidence_threshold']:.2%})",
                'strategy_applied': False
            }
        
        # 2. 根据策略类型进行特定过滤
        filter_result = self._strategy_specific_filter(signal, market_data, params)
        if filter_result['result'] == 'BLOCKED':
            return filter_result
        
        # 3. 应用策略参数到信号
        signal_with_params = self._apply_strategy_params(signal, params, market_data)
        
        # 记录信号
        self._record_signal(signal_with_params)
        
        return {
            'result': 'PASS',
            'signal': signal_with_params,
            'reason': f"信号通过{self.current_strategy}策略过滤",
            'strategy_applied': True,
            'strategy_id': self.current_strategy,
            'strategy_params': params
        }
    
    def _strategy_specific_filter(self, signal: Dict, market_data: Dict, params: Dict) -> Dict:
        """
        根据策略类型进行特定过滤
        
        Args:
            signal: 交易信号
            market_data: 市场数据
            params: 策略参数
            
        Returns:
            Dict: 过滤结果
        """
        signal_type = signal.get('type')
        strategy = self.current_strategy
        
        # 趋势跟踪策略：只接受同方向信号
        if strategy == 'trend_following':
            if market_data:
                trend_direction = market_data.get('trend_direction', 'neutral')
                if signal_type == 'BUY' and trend_direction not in ['up', 'strong_up']:
                    return {
                        'result': 'BLOCKED',
                        'signal': signal,
                        'reason': f"趋势跟踪策略：当前趋势为{trend_direction}，拒绝BUY信号",
                        'strategy_applied': False
                    }
                elif signal_type == 'SELL' and trend_direction not in ['down', 'strong_down']:
                    return {
                        'result': 'BLOCKED',
                        'signal': signal,
                        'reason': f"趋势跟踪策略：当前趋势为{trend_direction}，拒绝SELL信号",
                        'strategy_applied': False
                    }
        
        # 均值回归策略：只接受反转信号
        elif strategy == 'mean_reversion':
            if market_data:
                trend_strength = market_data.get('trend_strength', 0)
                if trend_strength > params.get('max_volatility', 0.4):
                    return {
                        'result': 'BLOCKED',
                        'signal': signal,
                        'reason': f"均值回归策略：趋势强度过高({trend_strength:.2f})，不适合反转交易",
                        'strategy_applied': False
                    }
        
        # 突破策略：只接受突破信号
        elif strategy == 'breakout':
            if market_data:
                volatility = market_data.get('volatility', 0)
                if volatility < params.get('min_volatility', 0.5):
                    return {
                        'result': 'BLOCKED',
                        'signal': signal,
                        'reason': f"突破策略：波动率不足({volatility:.2f})，不适合突破交易",
                        'strategy_applied': False
                    }
        
        # 动量策略：检查动量条件
        elif strategy == 'momentum':
            if market_data:
                momentum = market_data.get('momentum', 0)
                if momentum < params.get('min_momentum', 0.3):
                    return {
                        'result': 'BLOCKED',
                        'signal': signal,
                        'reason': f"动量策略：动量不足({momentum:.2f})",
                        'strategy_applied': False
                    }
        
        # 逆向策略：检查情绪极端程度
        elif strategy == 'contrarian':
            if market_data:
                sentiment = market_data.get('sentiment', 0.5)
                if not (sentiment > params.get('extreme_sentiment_threshold', 0.85) or 
                        sentiment < (1 - params.get('extreme_sentiment_threshold', 0.85))):
                    return {
                        'result': 'BLOCKED',
                        'signal': signal,
                        'reason': f"逆向策略：市场情绪未达到极端({sentiment:.2f})",
                        'strategy_applied': False
                    }
        
        # 剥头皮策略：检查波动性
        elif strategy == 'scalping':
            if market_data:
                volatility = market_data.get('volatility', 0)
                if volatility > 0.4:
                    return {
                        'result': 'BLOCKED',
                        'signal': signal,
                        'reason': f"剥头皮策略：波动率过高({volatility:.2f})，不适合高频交易",
                        'strategy_applied': False
                    }
        
        return {
            'result': 'PASS',
            'signal': signal,
            'reason': '策略特定过滤通过',
            'strategy_applied': False
        }
    
    def _apply_strategy_params(self, signal: Dict, params: Dict, market_data: Dict = None) -> Dict:
        """
        将策略参数应用到信号中
        
        Args:
            signal: 原始信号
            params: 策略参数
            market_data: 市场数据
            
        Returns:
            Dict: 应用参数后的信号
        """
        signal_copy = signal.copy()
        entry_price = signal.get('entry_price', 0)
        
        # 设置仓位大小（优先使用策略参数）
        if 'position_size' not in signal_copy or signal_copy['position_size'] == 0:
            signal_copy['position_size'] = params.get('position_size', 0.5)
        
        # 设置止损（如果未设置）
        if 'stop_loss' not in signal_copy or signal_copy['stop_loss'] is None:
            stop_loss_pct = params.get('stop_loss_pct', 0.02)
            if signal.get('type') == 'BUY':
                signal_copy['stop_loss'] = entry_price * (1 - stop_loss_pct)
            else:
                signal_copy['stop_loss'] = entry_price * (1 + stop_loss_pct)
        
        # 设置止盈（如果未设置）
        if 'take_profit' not in signal_copy or signal_copy['take_profit'] is None:
            take_profit_pct = params.get('take_profit_pct', 0.04)
            if signal.get('type') == 'BUY':
                signal_copy['take_profit'] = entry_price * (1 + take_profit_pct)
            else:
                signal_copy['take_profit'] = entry_price * (1 - take_profit_pct)
        
        # 标记策略来源
        signal_copy['strategy_source'] = self.current_strategy
        signal_copy['strategy_params_applied'] = True
        
        return signal_copy
    
    def update_performance(self, trade_result: Dict):
        """
        更新策略性能
        
        Args:
            trade_result: 交易结果
        """
        self.strategy_performance['total_trades'] += 1
        if trade_result.get('is_profit', False):
            self.strategy_performance['winning_trades'] += 1
            self.strategy_performance['total_profit'] += trade_result.get('profit', 0)
        
        self.strategy_performance['last_update'] = datetime.now()
        logger.info(f"📈 策略性能更新: {self.current_strategy} - 胜率: {self.get_win_rate():.1%}")
    
    def get_win_rate(self) -> float:
        """获取策略胜率"""
        total = self.strategy_performance['total_trades']
        if total == 0:
            return 0.0
        return self.strategy_performance['winning_trades'] / total
    
    def get_performance_report(self) -> Dict:
        """获取策略性能报告"""
        return {
            'current_strategy': self.current_strategy,
            'current_strategy_params': self.strategy_params,
            'total_signals': self.strategy_performance['total_signals'],
            'passed_signals': self.strategy_performance['passed_signals'],
            'total_trades': self.strategy_performance['total_trades'],
            'winning_trades': self.strategy_performance['winning_trades'],
            'win_rate': self.get_win_rate(),
            'total_profit': self.strategy_performance['total_profit'],
            'last_update': self.strategy_performance['last_update'].isoformat()
        }
    
    def _record_signal(self, signal: Dict):
        """记录信号历史"""
        signal_record = {
            'signal': signal,
            'strategy': self.current_strategy,
            'timestamp': datetime.now()
        }
        self.signal_history.append(signal_record)
        
        # 保持历史记录数量
        if len(self.signal_history) > self.max_history_size:
            self.signal_history = self.signal_history[-self.max_history_size:]
        
        self.strategy_performance['total_signals'] += 1
        if signal.get('type') in ['BUY', 'SELL']:
            self.strategy_performance['passed_signals'] += 1
    
    def suggest_strategy(self, market_data: Dict) -> Dict:
        """
        根据市场数据建议最优策略
        
        Args:
            market_data: 市场数据
            
        Returns:
            Dict: 建议的策略
        """
        regime = market_data.get('regime', 'sideways')
        volatility = market_data.get('volatility', 0.5)
        trend_strength = market_data.get('trend_strength', 0.5)
        
        # 策略评分
        strategy_scores = {}
        
        # 趋势跟踪策略
        if regime in ['strong_uptrend', 'strong_downtrend'] or trend_strength > 0.6:
            strategy_scores['trend_following'] = 85 + trend_strength * 15
        
        # 均值回归策略
        if regime in ['sideways', 'low_volatility'] or volatility < 0.4:
            strategy_scores['mean_reversion'] = 80 + (1 - volatility) * 20
        
        # 突破策略
        if regime == 'high_volatility' or volatility > 0.6:
            strategy_scores['breakout'] = 82 + volatility * 18
        
        # 动量策略
        if regime in ['strong_uptrend', 'weak_uptrend']:
            strategy_scores['momentum'] = 78 + trend_strength * 22
        
        # 逆向策略
        if regime in ['weak_uptrend', 'weak_downtrend']:
            strategy_scores['contrarian'] = 75 + (0.5 - abs(trend_strength - 0.5)) * 30
        
        # 多周期共振策略（通用）
        strategy_scores['multi_timeframe'] = 70
        
        # 混合策略（保底）
        strategy_scores['hybrid'] = 65
        
        # 选择最高分策略
        if strategy_scores:
            best_strategy = max(strategy_scores, key=strategy_scores.get)
            best_score = strategy_scores[best_strategy]
        else:
            best_strategy = 'hybrid'
            best_score = 65
        
        return {
            'suggested_strategy': best_strategy,
            'suggested_score': best_score,
            'current_strategy': self.current_strategy,
            'strategy_scores': strategy_scores,
            'market_data': {
                'regime': regime,
                'volatility': volatility,
                'trend_strength': trend_strength
            }
        }