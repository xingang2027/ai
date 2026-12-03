"""
🔧 Legacy Strategy Adapter - 遗留策略适配器

将原有self_improving_agent.py中的参数字典式策略
适配为新的BaseStrategy标准接口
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


class LegacyStrategyAdapter(BaseStrategy):
    """
    遗留策略适配器
    
    将原有的参数配置转换为标准策略接口
    支持以下策略类型：
    - trend_following
    - mean_reversion
    - breakout
    - conservative
    - scalping
    - momentum
    - grid_trading
    - news_trading
    - swing_trading
    - hedging
    - multi_factor_combo
    """
    
    def __init__(self, strategy_id: str, config: Dict):
        """
        初始化适配器
        
        Args:
            strategy_id: 策略ID
            config: 策略配置字典（来自原strategy_library）
        """
        super().__init__(
            strategy_id=strategy_id,
            name=config.get('name', strategy_id)
        )
        
        self.config = config
        self.params = config.get('params', {})
        self.best_regime = config.get('best_regime', 'all_regimes')
        self.description = config.get('description', '')
        
        # 策略元数据
        self.metadata = {
            'name': self.name,
            'description': self.description,
            'best_market_state': self._map_regime_to_states(self.best_regime),
            'params': self.params,
            'version': '1.0.0'
        }
        
        logger.info(f"✅ LegacyStrategyAdapter初始化: {self.name}")
    
    def generate_signal(self, market_data: Dict) -> Dict:
        """生成交易信号"""
        try:
            # 获取市场数据
            df = self._get_market_data(market_data)
            
            if df is None or len(df) < 20:
                return self._create_hold_signal("数据不足")
            
            # 根据策略类型生成信号
            signal = self._generate_signal_by_type(df)
            
            return signal
            
        except Exception as e:
            logger.error(f"❌ {self.name}执行失败: {e}")
            return self._create_error_signal(str(e))
    
    def get_metadata(self) -> Dict:
        """获取策略元数据"""
        return self.metadata
    
    def _get_market_data(self, market_data: Dict) -> Optional[pd.DataFrame]:
        """获取市场数据 - 支持多种格式"""
        
        # 情况1: dict格式（包含多个时间框架）
        if isinstance(market_data, dict):
            # 优先使用H1
            if 'H1' in market_data:
                df = market_data['H1']
                if isinstance(df, pd.DataFrame):
                    return df
            
            # 其次使用5M
            if '5M' in market_data:
                df = market_data['5M']
                if isinstance(df, pd.DataFrame):
                    return df
            
            # 尝试从records字段构建
            if 'records' in market_data:
                return pd.DataFrame(market_data['records'])
        
        # 情况2: list格式（直接是K线数据列表）
        if isinstance(market_data, list):
            if len(market_data) > 0:
                return pd.DataFrame(market_data)
        
        # 情况3: DataFrame格式
        if isinstance(market_data, pd.DataFrame):
            return market_data
        
        # 情况4: 尝试从MT5获取实时数据
        if mt5 is not None:
            try:
                rates = mt5.copy_rates_from_pos('XAUUSD', mt5.TIMEFRAME_H1, 0, 100)
                if rates is not None and len(rates) > 0:
                    return pd.DataFrame(rates)
            except Exception as e:
                logger.warning(f"⚠️ MT5数据获取失败: {e}")
        
        return None
    
    def _generate_signal_by_type(self, df: pd.DataFrame) -> Dict:
        """根据策略类型生成信号"""
        
        strategy_type = self.strategy_id
        
        # 趋势跟踪策略
        if strategy_type == 'trend_following':
            return self._trend_following_signal(df)
        
        # 均值回归策略
        elif strategy_type == 'mean_reversion':
            return self._mean_reversion_signal(df)
        
        # 突破策略
        elif strategy_type == 'breakout':
            return self._breakout_signal(df)
        
        # 保守策略
        elif strategy_type == 'conservative':
            return self._conservative_signal(df)
        
        # 剥头皮策略
        elif strategy_type == 'scalping':
            return self._scalping_signal(df)
        
        # 动量策略
        elif strategy_type == 'momentum':
            return self._momentum_signal(df)
        
        # 网格交易策略
        elif strategy_type == 'grid_trading':
            return self._grid_trading_signal(df)
        
        # 新闻交易策略
        elif strategy_type == 'news_trading':
            return self._news_trading_signal(df)
        
        # 波段交易策略
        elif strategy_type == 'swing_trading':
            return self._swing_trading_signal(df)
        
        # 对冲策略
        elif strategy_type == 'hedging':
            return self._hedging_signal(df)
        
        # 多因子组合策略
        elif strategy_type == 'multi_factor_combo':
            return self._multi_factor_combo_signal(df)
        
        else:
            return self._create_hold_signal(f"未知策略类型: {strategy_type}")
    
    def _trend_following_signal(self, df: pd.DataFrame) -> Dict:
        """趋势跟踪信号"""
        close = df['close']
        ema_fast = close.ewm(span=9).mean()
        ema_slow = close.ewm(span=21).mean()
        
        current_price = close.iloc[-1]
        
        if ema_fast.iloc[-1] > ema_slow.iloc[-1]:
            return self._create_buy_signal(
                current_price,
                f"EMA金叉，趋势向上"
            )
        elif ema_fast.iloc[-1] < ema_slow.iloc[-1]:
            return self._create_sell_signal(
                current_price,
                f"EMA死叉，趋势向下"
            )
        else:
            return self._create_hold_signal("均线纠缠，无明确趋势")
    
    def _mean_reversion_signal(self, df: pd.DataFrame) -> Dict:
        """均值回归信号"""
        close = df['close']
        sma = close.rolling(window=20).mean()
        std = close.rolling(window=20).std()
        
        upper_band = sma + 2 * std
        lower_band = sma - 2 * std
        
        current_price = close.iloc[-1]
        
        if current_price < lower_band.iloc[-1]:
            return self._create_buy_signal(
                current_price,
                f"价格低于下轨，超卖回归"
            )
        elif current_price > upper_band.iloc[-1]:
            return self._create_sell_signal(
                current_price,
                f"价格高于上轨，超买回归"
            )
        else:
            return self._create_hold_signal("价格在正常区间")
    
    def _breakout_signal(self, df: pd.DataFrame) -> Dict:
        """突破信号"""
        high = df['high'].rolling(window=20).max()
        low = df['low'].rolling(window=20).min()
        
        current_price = df['close'].iloc[-1]
        
        if current_price > high.iloc[-1]:
            return self._create_buy_signal(
                current_price,
                f"突破20周期高点"
            )
        elif current_price < low.iloc[-1]:
            return self._create_sell_signal(
                current_price,
                f"跌破20周期低点"
            )
        else:
            return self._create_hold_signal("价格在区间内")
    
    def _conservative_signal(self, df: pd.DataFrame) -> Dict:
        """保守策略信号"""
        # 保守策略通常观望为主
        return self._create_hold_signal("保守策略：等待高确定性机会")
    
    def _scalping_signal(self, df: pd.DataFrame) -> Dict:
        """剥头皮信号"""
        close = df['close']
        rsi = self._calculate_rsi(close, period=7)
        
        current_price = close.iloc[-1]
        
        if rsi.iloc[-1] < 30:
            return self._create_buy_signal(
                current_price,
                f"RSI超卖({rsi.iloc[-1]:.1f})，快速反弹"
            )
        elif rsi.iloc[-1] > 70:
            return self._create_sell_signal(
                current_price,
                f"RSI超买({rsi.iloc[-1]:.1f})，快速回调"
            )
        else:
            return self._create_hold_signal(f"RSI中性({rsi.iloc[-1]:.1f})")
    
    def _momentum_signal(self, df: pd.DataFrame) -> Dict:
        """动量信号"""
        close = df['close']
        momentum = close.pct_change(periods=14) * 100
        
        current_price = close.iloc[-1]
        
        if momentum.iloc[-1] > 2:
            return self._create_buy_signal(
                current_price,
                f"强劲上涨动量({momentum.iloc[-1]:.2f}%)"
            )
        elif momentum.iloc[-1] < -2:
            return self._create_sell_signal(
                current_price,
                f"强劲下跌动量({momentum.iloc[-1]:.2f}%)"
            )
        else:
            return self._create_hold_signal(f"动量中性({momentum.iloc[-1]:.2f}%)")
    
    def _grid_trading_signal(self, df: pd.DataFrame) -> Dict:
        """网格交易信号"""
        close = df['close']
        sma = close.rolling(window=20).mean()
        
        current_price = close.iloc[-1]
        deviation = (current_price - sma.iloc[-1]) / sma.iloc[-1] * 100
        
        if deviation < -2:
            return self._create_buy_signal(
                current_price,
                f"价格偏离均线{deviation:.2f}%，网格买入"
            )
        elif deviation > 2:
            return self._create_sell_signal(
                current_price,
                f"价格偏离均线{deviation:.2f}%，网格卖出"
            )
        else:
            return self._create_hold_signal(f"价格接近均线(偏离{deviation:.2f}%)")
    
    def _news_trading_signal(self, df: pd.DataFrame) -> Dict:
        """新闻交易信号"""
        # 简化版：检测高波动
        close = df['close']
        returns = close.pct_change()
        volatility = returns.rolling(window=5).std()
        
        current_price = close.iloc[-1]
        
        if volatility.iloc[-1] > 0.005:  # 高波动
            return self._create_buy_signal(
                current_price,
                f"检测到高波动({volatility.iloc[-1]*100:.2f}%)，新闻驱动"
            )
        else:
            return self._create_hold_signal("波动率正常，无新闻事件")
    
    def _swing_trading_signal(self, df: pd.DataFrame) -> Dict:
        """波段交易信号"""
        close = df['close']
        macd = self._calculate_macd(close)
        
        current_price = close.iloc[-1]
        
        if macd['macd'].iloc[-1] > macd['signal'].iloc[-1]:
            return self._create_buy_signal(
                current_price,
                "MACD金叉，中期波段向上"
            )
        elif macd['macd'].iloc[-1] < macd['signal'].iloc[-1]:
            return self._create_sell_signal(
                current_price,
                "MACD死叉，中期波段向下"
            )
        else:
            return self._create_hold_signal("MACD中性")
    
    def _hedging_signal(self, df: pd.DataFrame) -> Dict:
        """对冲策略信号"""
        # 对冲策略通常同时持有多空，这里简化为观望
        return self._create_hold_signal("对冲策略：需要多空配对交易")
    
    def _multi_factor_combo_signal(self, df: pd.DataFrame) -> Dict:
        """多因子组合信号"""
        close = df['close']
        
        # 计算4大因子
        momentum_score = self._calculate_momentum_factor(close)
        trend_score = self._calculate_trend_factor(close)
        volatility_score = self._calculate_volatility_factor(df)
        mean_rev_score = self._calculate_mean_reversion_factor(close)
        
        # 加权综合评分
        weights = self.params.get('momentum_weight', 0.30)
        trend_weight = self.params.get('trend_weight', 0.30)
        vol_weight = self.params.get('volatility_weight', 0.25)
        mr_weight = self.params.get('mean_reversion_weight', 0.15)
        
        combined_score = (
            momentum_score * weights +
            trend_score * trend_weight +
            volatility_score * vol_weight +
            mean_rev_score * mr_weight
        )
        
        current_price = close.iloc[-1]
        
        if combined_score > 0.6:
            return self._create_buy_signal(
                current_price,
                f"多因子综合评分{combined_score:.2f}，强烈看多"
            )
        elif combined_score < -0.6:
            return self._create_sell_signal(
                current_price,
                f"多因子综合评分{combined_score:.2f}，强烈看空"
            )
        else:
            return self._create_hold_signal(f"多因子综合评分{combined_score:.2f}，中性")
    
    def _calculate_momentum_factor(self, close: pd.Series) -> float:
        """计算动量因子"""
        roc_14 = close.pct_change(periods=14)
        return float(roc_14.iloc[-1]) if not pd.isna(roc_14.iloc[-1]) else 0.0
    
    def _calculate_trend_factor(self, close: pd.Series) -> float:
        """计算趋势因子"""
        ema_20 = close.ewm(span=20).mean()
        ema_50 = close.ewm(span=50).mean()
        trend = (ema_20.iloc[-1] - ema_50.iloc[-1]) / ema_50.iloc[-1]
        return float(trend) if not pd.isna(trend) else 0.0
    
    def _calculate_volatility_factor(self, df: pd.DataFrame) -> float:
        """计算波动率因子"""
        high = df['high']
        low = df['low']
        close = df['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        atr = tr.ewm(alpha=1/14).mean()
        atr_pct = atr / close
        
        # 波动率越高，因子值越大
        return float(atr_pct.iloc[-1] * 100) if not pd.isna(atr_pct.iloc[-1]) else 0.0
    
    def _calculate_mean_reversion_factor(self, close: pd.Series) -> float:
        """计算均值回归因子"""
        sma_20 = close.rolling(window=20).mean()
        std_20 = close.rolling(window=20).std()
        
        z_score = (close.iloc[-1] - sma_20.iloc[-1]) / std_20.iloc[-1]
        
        # Z-score负值表示超卖（买入信号），正值表示超买（卖出信号）
        return float(-z_score) if not pd.isna(z_score) else 0.0
    
    def _calculate_rsi(self, close: pd.Series, period: int = 14) -> pd.Series:
        """计算RSI"""
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    def _calculate_macd(self, close: pd.Series) -> Dict:
        """计算MACD"""
        ema_12 = close.ewm(span=12).mean()
        ema_26 = close.ewm(span=26).mean()
        
        macd_line = ema_12 - ema_26
        signal_line = macd_line.ewm(span=9).mean()
        
        return {
            'macd': macd_line,
            'signal': signal_line
        }
    
    def _create_buy_signal(self, price: float, reasoning: str) -> Dict:
        """创建BUY信号"""
        sl_points = self.params.get('stop_loss_points', 100)
        tp_points = self.params.get('take_profit_points', 200)
        position_size = self.params.get('position_size', 0.05)
        
        point = 0.01  # XAUUSD
        sl = price - (sl_points * point)
        tp = price + (tp_points * point)
        
        return {
            'strategy_id': self.strategy_id,
            'signal_type': 'BUY',
            'confidence': 0.65,
            'suggested_position': position_size,
            'reasoning': reasoning,
            'metadata': {
                'strategy_name': self.name,
                'entry_price': float(price),
                'stop_loss': float(sl),
                'take_profit': float(tp),
                'params': self.params
            }
        }
    
    def _create_sell_signal(self, price: float, reasoning: str) -> Dict:
        """创建SELL信号"""
        sl_points = self.params.get('stop_loss_points', 100)
        tp_points = self.params.get('take_profit_points', 200)
        position_size = self.params.get('position_size', 0.05)
        
        point = 0.01  # XAUUSD
        sl = price + (sl_points * point)
        tp = price - (tp_points * point)
        
        return {
            'strategy_id': self.strategy_id,
            'signal_type': 'SELL',
            'confidence': 0.65,
            'suggested_position': position_size,
            'reasoning': reasoning,
            'metadata': {
                'strategy_name': self.name,
                'entry_price': float(price),
                'stop_loss': float(sl),
                'take_profit': float(tp),
                'params': self.params
            }
        }
    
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
    
    def _map_regime_to_states(self, regime: str) -> list:
        """映射regime到market states"""
        mapping = {
            'trending_market': ['trending_up', 'trending_down'],
            'ranging_market': ['ranging_low_vol', 'ranging_high_vol'],
            'high_volatility': ['ranging_high_vol', 'volatile'],
            'low_volatility': ['ranging_low_vol'],
            'all_regimes': ['trending_up', 'trending_down', 'ranging_low_vol', 'ranging_high_vol', 'volatile']
        }
        return mapping.get(regime, ['trending_up', 'trending_down', 'ranging_low_vol', 'ranging_high_vol'])
