"""
📈 Trend Following EMA Strategy - 趋势跟踪策略

基于EMA均线系统的趋势跟踪策略：
- 双EMA交叉信号
- ATR动态止损
- 适合趋势明显的市场
"""

from typing import Dict, Optional
import pandas as pd
import numpy as np
from loguru import logger

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None

from .base_strategy import BaseStrategy


class TrendFollowingEMAStrategy(BaseStrategy):
    """EMA趋势跟踪策略"""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(
            strategy_id='trend_following_ema',
            name='EMA Trend Following'
        )
        
        # 默认配置
        default_config = {
            'ema_fast': 9,
            'ema_slow': 21,
            'atr_period': 14,
            'sl_atr_mult': 2.0,
            'tp_atr_mult': 6.0,
            'timeframe': 'H1'
        }
        
        if config:
            default_config.update(config)
        
        self.config = default_config
        
        # 策略元数据
        self.metadata = {
            'name': 'EMA Trend Following',
            'description': '基于EMA双均线交叉的趋势跟踪策略，使用ATR动态风险管理',
            'best_market_state': ['trending_up', 'trending_down'],
            'avg_win_rate': 0.58,
            'avg_profit_factor': 1.75,
            'timeframe': self.config['timeframe'],
            'version': '1.0.0'
        }
        
        logger.info(f"✅ TrendFollowingEMAStrategy初始化完成")
    
    def generate_signal(self, market_data: Dict) -> Dict:
        """生成交易信号"""
        try:
            # 获取数据
            df = self._get_market_data(market_data)
            
            if df is None or len(df) < 50:
                return self._create_hold_signal("数据不足")
            
            # 计算指标
            indicators = self._calculate_indicators(df)
            
            # 生成信号
            signal = self._generate_trading_signal(df, indicators)
            
            return signal
            
        except Exception as e:
            logger.error(f"❌ TrendFollowingEMAStrategy执行失败: {e}")
            return self._create_error_signal(str(e))
    
    def get_metadata(self) -> Dict:
        """获取策略元数据"""
        return self.metadata
    
    def _get_market_data(self, market_data: Dict) -> Optional[pd.DataFrame]:
        """获取市场数据"""
        # 如果传入的是DataFrame字典
        if isinstance(market_data, dict):
            timeframe_key = self.config['timeframe']
            if timeframe_key in market_data:
                df = market_data[timeframe_key]
                if isinstance(df, pd.DataFrame):
                    return df
            
            # 尝试从records转换
            if 'records' in market_data:
                return pd.DataFrame(market_data['records'])
        
        # 如果传入的是records列表
        if isinstance(market_data, list):
            return pd.DataFrame(market_data)
        
        # 尝试从MT5获取
        if mt5 is not None:
            try:
                timeframe_map = {
                    'M5': mt5.TIMEFRAME_M5,
                    'M15': mt5.TIMEFRAME_M15,
                    'H1': mt5.TIMEFRAME_H1,
                    'H4': mt5.TIMEFRAME_H4
                }
                
                tf = timeframe_map.get(self.config['timeframe'], mt5.TIMEFRAME_H1)
                rates = mt5.copy_rates_from_pos('XAUUSD', tf, 0, 100)
                
                if rates is not None and len(rates) > 0:
                    return pd.DataFrame(rates)
            except Exception as e:
                logger.warning(f"⚠️ MT5数据获取失败: {e}")
        
        return None
    
    def _calculate_indicators(self, df: pd.DataFrame) -> Dict:
        """计算技术指标"""
        close = df['close']
        
        # EMA双均线
        ema_fast = close.ewm(span=self.config['ema_fast'], adjust=False).mean()
        ema_slow = close.ewm(span=self.config['ema_slow'], adjust=False).mean()
        
        # ATR
        high = df['high']
        low = df['low']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        atr = tr.ewm(alpha=1/self.config['atr_period'], min_periods=self.config['atr_period']).mean()
        
        return {
            'ema_fast': ema_fast,
            'ema_slow': ema_slow,
            'atr': atr
        }
    
    def _generate_trading_signal(self, df: pd.DataFrame, indicators: Dict) -> Dict:
        """生成交易信号"""
        current_price = df['close'].iloc[-1]
        ema_fast = indicators['ema_fast']
        ema_slow = indicators['ema_slow']
        atr = indicators['atr']
        
        # 获取最新值
        ema_fast_curr = ema_fast.iloc[-1]
        ema_slow_curr = ema_slow.iloc[-1]
        ema_fast_prev = ema_fast.iloc[-2]
        ema_slow_prev = ema_slow.iloc[-2]
        atr_curr = atr.iloc[-1]
        
        if pd.isna(atr_curr):
            atr_curr = 0
        
        # 检测金叉（BUY信号）
        if ema_fast_prev <= ema_slow_prev and ema_fast_curr > ema_slow_curr:
            entry_price = current_price
            stop_loss = entry_price - (atr_curr * self.config['sl_atr_mult'])
            take_profit = entry_price + (atr_curr * self.config['tp_atr_mult'])
            
            logger.info(f"📈 EMA金叉 detected! BUY @ {entry_price:.2f}")
            
            return {
                'strategy_id': self.strategy_id,
                'signal_type': 'BUY',
                'confidence': 0.70,
                'suggested_position': 0.01,
                'reasoning': f'EMA{self.config["ema_fast"]}/{self.config["ema_slow"]}金叉，ATR={atr_curr:.2f}',
                'metadata': {
                    'strategy_name': self.name,
                    'entry_price': float(entry_price),
                    'stop_loss': float(stop_loss),
                    'take_profit': float(take_profit),
                    'atr': float(atr_curr),
                    'ema_fast': float(ema_fast_curr),
                    'ema_slow': float(ema_slow_curr)
                }
            }
        
        # 检测死叉（SELL信号）
        elif ema_fast_prev >= ema_slow_prev and ema_fast_curr < ema_slow_curr:
            entry_price = current_price
            stop_loss = entry_price + (atr_curr * self.config['sl_atr_mult'])
            take_profit = entry_price - (atr_curr * self.config['tp_atr_mult'])
            
            logger.info(f"📉 EMA死叉 detected! SELL @ {entry_price:.2f}")
            
            return {
                'strategy_id': self.strategy_id,
                'signal_type': 'SELL',
                'confidence': 0.70,
                'suggested_position': 0.01,
                'reasoning': f'EMA{self.config["ema_fast"]}/{self.config["ema_slow"]}死叉，ATR={atr_curr:.2f}',
                'metadata': {
                    'strategy_name': self.name,
                    'entry_price': float(entry_price),
                    'stop_loss': float(stop_loss),
                    'take_profit': float(take_profit),
                    'atr': float(atr_curr),
                    'ema_fast': float(ema_fast_curr),
                    'ema_slow': float(ema_slow_curr)
                }
            }
        
        else:
            # 无信号
            trend = "多头" if ema_fast_curr > ema_slow_curr else "空头"
            return self._create_hold_signal(f'EMA{trend}排列，等待交叉信号')
    
    def _create_hold_signal(self, reasoning: str) -> Dict:
        """创建HOLD信号"""
        return {
            'strategy_id': self.strategy_id,
            'signal_type': 'HOLD',
            'confidence': 0.30,
            'suggested_position': 0.0,
            'reasoning': reasoning,
            'metadata': {
                'strategy_name': self.name
            }
        }
    
    def _create_error_signal(self, error_msg: str) -> Dict:
        """创建错误信号"""
        return {
            'strategy_id': self.strategy_id,
            'signal_type': 'HOLD',
            'confidence': 0.0,
            'suggested_position': 0.0,
            'reasoning': f'错误: {error_msg}',
            'metadata': {
                'strategy_name': self.name,
                'error': error_msg
            }
        }
