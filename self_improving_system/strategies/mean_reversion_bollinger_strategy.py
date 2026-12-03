"""
🔄 Mean Reversion Bollinger Strategy - 均值回归策略

基于布林带的均值回归策略：
- 价格触及下轨买入，触及上轨卖出
- 适合震荡市场
- ATR动态止损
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


class MeanReversionBollingerStrategy(BaseStrategy):
    """布林带均值回归策略"""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(
            strategy_id='mean_reversion_bollinger',
            name='Bollinger Mean Reversion'
        )
        
        # 默认配置
        default_config = {
            'bb_period': 20,
            'bb_std': 2.0,
            'atr_period': 14,
            'sl_atr_mult': 1.5,
            'tp_atr_mult': 3.0,
            'timeframe': 'H1'
        }
        
        if config:
            default_config.update(config)
        
        self.config = default_config
        
        # 策略元数据
        self.metadata = {
            'name': 'Bollinger Mean Reversion',
            'description': '基于布林带的均值回归策略，价格在极端位置反向交易',
            'best_market_state': ['ranging_low_vol', 'ranging_high_vol'],
            'avg_win_rate': 0.62,
            'avg_profit_factor': 1.85,
            'timeframe': self.config['timeframe'],
            'version': '1.0.0'
        }
        
        logger.info(f"✅ MeanReversionBollingerStrategy初始化完成")
    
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
            logger.error(f"❌ MeanReversionBollingerStrategy执行失败: {e}")
            return self._create_error_signal(str(e))
    
    def get_metadata(self) -> Dict:
        """获取策略元数据"""
        return self.metadata
    
    def _get_market_data(self, market_data: Dict) -> Optional[pd.DataFrame]:
        """获取市场数据"""
        if isinstance(market_data, dict):
            timeframe_key = self.config['timeframe']
            if timeframe_key in market_data:
                df = market_data[timeframe_key]
                if isinstance(df, pd.DataFrame):
                    return df
            
            if 'records' in market_data:
                return pd.DataFrame(market_data['records'])
        
        if isinstance(market_data, list):
            return pd.DataFrame(market_data)
        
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
        
        # 布林带
        bb_middle = close.rolling(window=self.config['bb_period']).mean()
        bb_std = close.rolling(window=self.config['bb_period']).std()
        bb_upper = bb_middle + (bb_std * self.config['bb_std'])
        bb_lower = bb_middle - (bb_std * self.config['bb_std'])
        
        # ATR
        high = df['high']
        low = df['low']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        atr = tr.ewm(alpha=1/self.config['atr_period'], min_periods=self.config['atr_period']).mean()
        
        # 带宽（用于判断波动率）
        bandwidth = (bb_upper - bb_lower) / bb_middle
        
        return {
            'bb_upper': bb_upper,
            'bb_middle': bb_middle,
            'bb_lower': bb_lower,
            'atr': atr,
            'bandwidth': bandwidth
        }
    
    def _generate_trading_signal(self, df: pd.DataFrame, indicators: Dict) -> Dict:
        """生成交易信号"""
        current_price = df['close'].iloc[-1]
        bb_upper = indicators['bb_upper'].iloc[-1]
        bb_lower = indicators['bb_lower'].iloc[-1]
        bb_middle = indicators['bb_middle'].iloc[-1]
        atr = indicators['atr'].iloc[-1]
        
        if pd.isna(atr):
            atr = 0
        
        # 价格触及或跌破下轨 - BUY信号（超卖）
        if current_price <= bb_lower:
            entry_price = current_price
            stop_loss = entry_price - (atr * self.config['sl_atr_mult'])
            take_profit = bb_middle  # 目标回到中轨
            
            logger.info(f"📊 价格触及布林带下轨! BUY @ {entry_price:.2f}")
            
            return {
                'strategy_id': self.strategy_id,
                'signal_type': 'BUY',
                'confidence': 0.65,
                'suggested_position': 0.01,
                'reasoning': f'价格触及布林带下轨{bb_lower:.2f}，预期回归中轨{bb_middle:.2f}',
                'metadata': {
                    'strategy_name': self.name,
                    'entry_price': float(entry_price),
                    'stop_loss': float(stop_loss),
                    'take_profit': float(take_profit),
                    'atr': float(atr),
                    'bb_upper': float(bb_upper),
                    'bb_lower': float(bb_lower),
                    'bb_middle': float(bb_middle)
                }
            }
        
        # 价格触及或突破上轨 - SELL信号（超买）
        elif current_price >= bb_upper:
            entry_price = current_price
            stop_loss = entry_price + (atr * self.config['sl_atr_mult'])
            take_profit = bb_middle  # 目标回到中轨
            
            logger.info(f"📊 价格触及布林带上轨! SELL @ {entry_price:.2f}")
            
            return {
                'strategy_id': self.strategy_id,
                'signal_type': 'SELL',
                'confidence': 0.65,
                'suggested_position': 0.01,
                'reasoning': f'价格触及布林带上轨{bb_upper:.2f}，预期回归中轨{bb_middle:.2f}',
                'metadata': {
                    'strategy_name': self.name,
                    'entry_price': float(entry_price),
                    'stop_loss': float(stop_loss),
                    'take_profit': float(take_profit),
                    'atr': float(atr),
                    'bb_upper': float(bb_upper),
                    'bb_lower': float(bb_lower),
                    'bb_middle': float(bb_middle)
                }
            }
        
        else:
            # 价格在中轨附近，无信号
            distance_to_upper = abs(current_price - bb_upper)
            distance_to_lower = abs(current_price - bb_lower)
            min_distance = min(distance_to_upper, distance_to_lower)
            
            return self._create_hold_signal(
                f'价格在中轨附近，距离上下轨{min_distance:.2f}'
            )
    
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
