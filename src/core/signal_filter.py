"""
信号过滤器
实现信号去重、冷却期、趋势一致性检查等功能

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


class FilterResult(Enum):
    PASS = "PASS"
    BLOCKED = "BLOCKED"


class SignalFilter:
    """
    信号过滤器
    过滤重复/无效/冲突的交易信号
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化信号过滤器
        
        Args:
            config: 过滤配置字典
        """
        self.config = config or {}
        
        # 冷却期配置（秒）
        self.signal_cool_down = self.config.get('cool_down_seconds', 300)  # 5分钟
        self.same_direction_cool_down = self.config.get('same_direction_cool_down', 600)  # 10分钟
        
        # 信号历史
        self.signal_history = []
        self.last_signal_time = None
        self.last_signal_type = None
        
        # 最大历史记录数
        self.max_history_size = self.config.get('max_history_size', 50)
        
        # 趋势一致性检查
        self.trend_consistency_enabled = self.config.get('trend_consistency_enabled', True)
        
        # 最小置信度
        self.min_confidence = self.config.get('min_confidence', 0.5)
        
        logger.info("✅ SignalFilter 初始化完成")
    
    def filter(self, signal: Dict, market_data: Dict = None) -> Dict:
        """
        过滤信号
        
        Args:
            signal: 交易信号
            market_data: 市场数据（用于趋势一致性检查）
            
        Returns:
            Dict: 过滤后的信号或被拒绝的原因
        """
        signal_type = signal.get('type', 'HOLD')
        
        # HOLD信号直接通过
        if signal_type == 'HOLD':
            return {
                'result': FilterResult.PASS.value,
                'signal': signal,
                'reason': 'HOLD信号无需过滤'
            }
        
        # 1. 检查冷却期
        result = self._check_cool_down(signal)
        if result['result'] == FilterResult.BLOCKED.value:
            return result
        
        # 2. 检查重复信号
        result = self._check_duplicate(signal)
        if result['result'] == FilterResult.BLOCKED.value:
            return result
        
        # 3. 检查置信度
        result = self._check_confidence(signal)
        if result['result'] == FilterResult.BLOCKED.value:
            return result
        
        # 4. 检查趋势一致性
        if self.trend_consistency_enabled and market_data:
            result = self._check_trend_consistency(signal, market_data)
            if result['result'] == FilterResult.BLOCKED.value:
                return result
        
        # 5. 检查与现有持仓的冲突
        result = self._check_position_conflict(signal)
        if result['result'] == FilterResult.BLOCKED.value:
            return result
        
        # 信号通过，记录历史
        self._record_signal(signal)
        
        return {
            'result': FilterResult.PASS.value,
            'signal': signal,
            'reason': '所有过滤条件通过'
        }
    
    def _check_cool_down(self, signal: Dict) -> Dict:
        """检查冷却期"""
        if self.last_signal_time is None:
            return {'result': FilterResult.PASS.value, 'reason': '首次信号，无冷却期限制'}
        
        elapsed = (datetime.now() - self.last_signal_time).total_seconds()
        
        signal_type = signal.get('type')
        
        # 相同方向冷却期更长
        if signal_type == self.last_signal_type:
            required_cool_down = self.same_direction_cool_down
        else:
            required_cool_down = self.signal_cool_down
        
        if elapsed < required_cool_down:
            remaining = required_cool_down - elapsed
            minutes = int(remaining // 60)
            seconds = int(remaining % 60)
            return {
                'result': FilterResult.BLOCKED.value,
                'reason': f"信号冷却期未过，剩余 {minutes}分{seconds}秒"
            }
        
        return {'result': FilterResult.PASS.value, 'reason': '冷却期检查通过'}
    
    def _check_duplicate(self, signal: Dict) -> Dict:
        """检查重复信号"""
        signal_type = signal.get('type')
        entry_price = signal.get('entry_price')
        
        # 检查最近的信号是否重复
        for hist_signal in self.signal_history[-5:]:  # 检查最近5个信号
            if hist_signal.get('type') == signal_type:
                hist_entry = hist_signal.get('entry_price')
                
                # 价格接近视为重复（0.1%范围内）
                if hist_entry and entry_price:
                    price_diff = abs(entry_price - hist_entry) / entry_price
                    if price_diff < 0.001:  # 0.1%
                        return {
                            'result': FilterResult.BLOCKED.value,
                            'reason': f"重复信号: {signal_type} @ {entry_price:.2f}"
                        }
        
        return {'result': FilterResult.PASS.value, 'reason': '无重复信号'}
    
    def _check_confidence(self, signal: Dict) -> Dict:
        """检查置信度"""
        confidence = signal.get('confidence', 0.0)
        
        if confidence >= self.min_confidence:
            return {'result': FilterResult.PASS.value, 'reason': f"置信度达标: {confidence:.2%}"}
        else:
            return {
                'result': FilterResult.BLOCKED.value,
                'reason': f"置信度不足: {confidence:.2%} < {self.min_confidence:.2%}"
            }
    
    def _check_trend_consistency(self, signal: Dict, market_data: Dict) -> Dict:
        """检查趋势一致性"""
        signal_type = signal.get('type')
        
        try:
            candles = market_data.get('candles')
            if candles is None or len(candles) < 20:
                return {'result': FilterResult.PASS.value, 'reason': '数据不足，跳过趋势检查'}
            
            # 计算最近20根K线的趋势
            recent_data = candles.tail(20)
            if len(recent_data) < 20:
                return {'result': FilterResult.PASS.value, 'reason': '数据不足，跳过趋势检查'}
            
            # 简单趋势判断：比较首尾收盘价
            first_close = recent_data.iloc[0]['close']
            last_close = recent_data.iloc[-1]['close']
            
            # 计算趋势强度（百分比变化）
            trend_change = (last_close - first_close) / first_close
            
            # 判断趋势方向
            if trend_change > 0.005:  # 上涨趋势 > 0.5%
                trend_direction = 'UP'
            elif trend_change < -0.005:  # 下跌趋势 < -0.5%
                trend_direction = 'DOWN'
            else:
                trend_direction = 'SIDEways'
            
            # 检查一致性
            if trend_direction == 'UP' and signal_type == 'BUY':
                return {'result': FilterResult.PASS.value, 'reason': f"趋势一致: 上涨趋势 + BUY信号"}
            elif trend_direction == 'DOWN' and signal_type == 'SELL':
                return {'result': FilterResult.PASS.value, 'reason': f"趋势一致: 下跌趋势 + SELL信号"}
            elif trend_direction == 'SIDEways':
                return {'result': FilterResult.PASS.value, 'reason': f"横盘趋势，允许任意信号"}
            else:
                # 趋势不一致，但不是强信号，允许通过（弱过滤）
                logger.warning(f"⚠️ 趋势不一致: {trend_direction}趋势 + {signal_type}信号")
                return {'result': FilterResult.PASS.value, 'reason': f"趋势不一致，但允许通过"}
                
        except Exception as e:
            logger.error(f"❌ 趋势一致性检查失败: {e}")
            return {'result': FilterResult.PASS.value, 'reason': '趋势检查异常，允许通过'}
    
    def _check_position_conflict(self, signal: Dict) -> Dict:
        """检查与现有持仓的冲突"""
        try:
            import MetaTrader5 as mt5
            
            positions = mt5.positions_get()
            if not positions:
                return {'result': FilterResult.PASS.value, 'reason': '无持仓，无冲突'}
            
            signal_type = signal.get('type')
            
            for pos in positions:
                pos_type = 'BUY' if pos.type == mt5.POSITION_TYPE_BUY else 'SELL'
                
                if pos_type == signal_type:
                    return {
                        'result': FilterResult.BLOCKED.value,
                        'reason': f"已有同方向持仓: {pos_type} {pos.volume}手"
                    }
            
            return {'result': FilterResult.PASS.value, 'reason': '无持仓冲突'}
        
        except Exception as e:
            logger.error(f"❌ 持仓冲突检查失败: {e}")
            return {'result': FilterResult.PASS.value, 'reason': '持仓检查异常，允许通过'}
    
    def _record_signal(self, signal: Dict):
        """记录信号到历史"""
        signal_record = {
            'type': signal.get('type'),
            'entry_price': signal.get('entry_price'),
            'confidence': signal.get('confidence'),
            'timestamp': datetime.now()
        }
        
        self.signal_history.append(signal_record)
        self.last_signal_time = datetime.now()
        self.last_signal_type = signal.get('type')
        
        # 保持历史记录在最大限制内
        if len(self.signal_history) > self.max_history_size:
            self.signal_history = self.signal_history[-self.max_history_size:]
    
    def get_history_summary(self) -> Dict:
        """获取历史信号摘要"""
        if not self.signal_history:
            return {'total_signals': 0, 'buy_signals': 0, 'sell_signals': 0, 'recent_signals': []}
        
        buy_count = sum(1 for s in self.signal_history if s['type'] == 'BUY')
        sell_count = sum(1 for s in self.signal_history if s['type'] == 'SELL')
        
        recent_signals = []
        for s in self.signal_history[-10:]:
            recent_signals.append({
                'type': s['type'],
                'price': s.get('entry_price'),
                'confidence': s.get('confidence'),
                'time': s['timestamp'].strftime('%H:%M:%S')
            })
        
        return {
            'total_signals': len(self.signal_history),
            'buy_signals': buy_count,
            'sell_signals': sell_count,
            'recent_signals': recent_signals,
            'last_signal_type': self.last_signal_type,
            'last_signal_time': self.last_signal_time.strftime('%Y-%m-%d %H:%M:%S') if self.last_signal_time else None
        }
    
    def reset(self):
        """重置过滤器状态"""
        self.signal_history = []
        self.last_signal_time = None
        self.last_signal_type = None
        logger.info("✅ SignalFilter 已重置")
