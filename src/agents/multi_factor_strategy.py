"""
多因子组合策略引擎 (Multi-Factor Combo Strategy)

专为XAUUSD（黄金）设计的多因子量化交易策略

核心特性：
1. 四大因子智能组合：动量 + 趋势 + 波动率 + 均值回归
2. 动态权重分配：根据市场状态自动调整因子权重
3. XAUUSD专用优化：考虑黄金交易时段、新闻事件等
4. 风险控制：多层止损止盈机制
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from loguru import logger


class MultiFactorComboStrategy:
    """
    多因子组合策略
    
    适用于XAUUSD的量化交易系统
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化多因子组合策略
        
        Args:
            config: 策略配置参数
        """
        self.config = config or {}
        
        # 基础参数
        self.symbol = self.config.get('symbol', 'XAUUSD')
        self.timeframe = self.config.get('timeframe', 'H1')
        
        # 止损止盈
        self.stop_loss_points = self.config.get('stop_loss_points', 120)
        self.take_profit_points = self.config.get('take_profit_points', 280)
        self.position_size = self.config.get('position_size', 0.05)
        self.use_trailing_stop = self.config.get('trailing_stop', True)
        
        # 因子权重配置
        self.factor_weights = {
            'momentum': self.config.get('momentum_weight', 0.25),
            'trend': self.config.get('trend_weight', 0.30),
            'volatility': self.config.get('volatility_weight', 0.20),
            'mean_reversion': self.config.get('mean_reversion_weight', 0.25)
        }
        
        # 动态权重 (P2): 根据ADX市场状态自动调节
        self.dynamic_weights_enabled = self.config.get('dynamic_weights_enabled', True)
        self.market_regime_weights = {
            'strong_trend': {'momentum': 0.30, 'trend': 0.40, 'volatility': 0.15, 'mean_reversion': 0.15},
            'weak_trend':   {'momentum': 0.25, 'trend': 0.25, 'volatility': 0.25, 'mean_reversion': 0.25},
            'ranging':      {'momentum': 0.15, 'trend': 0.10, 'volatility': 0.30, 'mean_reversion': 0.45},
        }
        
        # 因子参数
        self.momentum_period = self.config.get('momentum_period', 14)
        self.trend_ma_fast = self.config.get('trend_ma_fast', 20)
        self.trend_ma_slow = self.config.get('trend_ma_slow', 50)
        self.volatility_atr_period = self.config.get('volatility_atr_period', 14)
        self.mean_reversion_z_threshold = self.config.get('mean_reversion_z_threshold', 2.0)
        
        # ATR风控参数 (P0: 从固定点数改为ATR动态)
        self.atr_sl_mult = self.config.get('atr_sl_mult', 2.5)    # 止损ATR倍数
        self.atr_tp_mult = self.config.get('atr_tp_mult', 12.0)   # 止盈ATR倍数
        
        # 自适应仓位参数 (P2)
        self.adaptive_sizing_enabled = self.config.get('adaptive_sizing_enabled', True)
        self.base_position = self.config.get('base_position', 0.1)
        self.min_position = self.config.get('min_position', 0.02)
        self.max_position = self.config.get('max_position', 0.25)
        self.consecutive_loss_count = 0
        
        # XAUUSD专用参数
        self.gold_session_filter = self.config.get('gold_session_filter', True)
        self.news_event_buffer_minutes = self.config.get('news_event_buffer_minutes', 30)
        self.min_confidence_score = self.config.get('min_confidence_score', 0.40)  # 优化: 0.65→0.40
        
        # 内部状态
        self.current_factors = {}
        self.combined_signal = 0
        self.signal_confidence = 0.0
        
        logger.info("✅ MultiFactorComboStrategy 初始化完成")
        logger.info(f"   品种: {self.symbol}")
        logger.info(f"   因子权重: {self.factor_weights}")
    
    def calculate_all_factors(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        计算所有因子得分
        
        Args:
            df: OHLCV数据（DataFrame格式）
        
        Returns:
            各因子得分字典
        """
        if len(df) < max(self.trend_ma_slow, self.momentum_period, self.volatility_atr_period):
            logger.warning(f"⚠️  数据不足，无法计算因子（需要{max(self.trend_ma_slow, self.momentum_period, self.volatility_atr_period)}条，当前{len(df)}条）")
            return {}
        
        factors = {}
        
        # 1. 动量因子
        factors['momentum'] = self._calculate_momentum_factor(df)
        
        # 2. 趋势因子
        factors['trend'] = self._calculate_trend_factor(df)
        
        # 3. 波动率因子
        factors['volatility'] = self._calculate_volatility_factor(df)
        
        # 4. 均值回归因子
        factors['mean_reversion'] = self._calculate_mean_reversion_factor(df)
        
        self.current_factors = factors
        
        logger.debug(f"📊 因子得分: {factors}")
        
        return factors
    
    def _calculate_momentum_factor(self, df: pd.DataFrame) -> float:
        """
        计算动量因子
        
        基于价格变化率和RSI指标
        
        Returns:
            动量得分 (-1到+1)
        """
        close = df['close']
        
        # 方法1: 价格变化率
        price_change = close.pct_change(periods=self.momentum_period).iloc[-1]
        
        # 方法2: RSI指标
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = -delta.where(delta < 0, 0).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs)).iloc[-1]
        
        # 标准化RSI到-1到+1范围
        rsi_normalized = (rsi - 50) / 50
        
        # 综合得分（价格变化率占60%，RSI占40%）
        momentum_score = 0.6 * np.tanh(price_change * 100) + 0.4 * rsi_normalized
        
        # 限制在-1到+1之间
        momentum_score = np.clip(momentum_score, -1, 1)
        
        return float(momentum_score)
    
    def _calculate_trend_factor(self, df: pd.DataFrame) -> float:
        """
        计算趋势因子
        
        基于双均线交叉和ADX指标
        
        Returns:
            趋势得分 (-1到+1)
        """
        close = df['close']
        
        # 双均线系统
        ma_fast = close.rolling(window=self.trend_ma_fast).mean()
        ma_slow = close.rolling(window=self.trend_ma_slow).mean()
        
        # 均线差值百分比
        ma_diff_pct = ((ma_fast - ma_slow) / ma_slow).iloc[-1]
        
        # ADX指标（趋势强度）
        high = df['high']
        low = df['low']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=14).mean()
        
        plus_dm = high.diff()
        minus_dm = -low.diff()
        plus_dm[plus_dm < 0] = 0
        minus_dm[minus_dm < 0] = 0
        
        plus_di = 100 * (plus_dm.rolling(window=14).mean() / atr)
        minus_di = 100 * (minus_dm.rolling(window=14).mean() / atr)
        
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
        adx = dx.rolling(window=14).mean().iloc[-1]
        
        # 趋势方向（均线差值）* 趋势强度（ADX归一化）
        trend_direction = np.sign(ma_diff_pct)
        trend_strength = min(adx / 50, 1.0)  # ADX>50视为强趋势
        
        trend_score = trend_direction * trend_strength
        
        return float(trend_score)
    
    def _calculate_volatility_factor(self, df: pd.DataFrame) -> float:
        """
        计算波动率因子
        
        基于ATR和布林带宽度
        
        Returns:
            波动率得分 (0到1，越高表示波动越大)
        """
        high = df['high']
        low = df['low']
        close = df['close']
        
        # ATR（平均真实波幅）
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=self.volatility_atr_period).mean().iloc[-1]
        
        # 布林带宽度
        bb_middle = close.rolling(window=20).mean()
        bb_std = close.rolling(window=20).std()
        bb_width = ((bb_middle + 2*bb_std) - (bb_middle - 2*bb_std)) / bb_middle
        bb_width_value = bb_width.iloc[-1]
        
        # 归一化ATR（相对于价格）
        atr_normalized = atr / close.iloc[-1]
        
        # 综合波动率得分
        volatility_score = 0.5 * (atr_normalized * 1000) + 0.5 * (bb_width_value * 100)
        volatility_score = np.clip(volatility_score, 0, 1)
        
        return float(volatility_score)
    
    def _calculate_mean_reversion_factor(self, df: pd.DataFrame) -> float:
        """
        计算均值回归因子
        
        基于Z-score和布林带位置
        
        Returns:
            均值回归得分 (-1到+1，负值表示超卖应买入，正值表示超买应卖出)
        """
        close = df['close']
        
        # 计算Z-score
        ma = close.rolling(window=20).mean()
        std = close.rolling(window=20).std()
        z_score = ((close - ma) / std).iloc[-1]
        
        # 布林带位置
        bb_upper = ma + 2 * std
        bb_lower = ma - 2 * std
        bb_position = (close.iloc[-1] - bb_lower.iloc[-1]) / (bb_upper.iloc[-1] - bb_lower.iloc[-1])
        
        # Z-score信号（超过阈值才触发）
        if abs(z_score) < self.mean_reversion_z_threshold:
            z_signal = 0
        else:
            z_signal = -np.sign(z_score) * min(abs(z_score) / 3, 1)  # 反向信号
        
        # 布林带位置信号
        bb_signal = 0.5 - bb_position  # 接近下轨=正值（买入），接近上轨=负值（卖出）
        
        # 综合得分
        mean_reversion_score = 0.7 * z_signal + 0.3 * bb_signal
        mean_reversion_score = np.clip(mean_reversion_score, -1, 1)
        
        return float(mean_reversion_score)
    
    def _detect_market_regime(self, df: pd.DataFrame) -> str:
        """检测市场状态，用于动态权重调节 (P2)"""
        try:
            high, low, close = df['high'], df['low'], df['close']
            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr = tr.rolling(window=14).mean()
            plus_dm = high.diff(); plus_dm[plus_dm < 0] = 0
            minus_dm = -low.diff(); minus_dm[minus_dm < 0] = 0
            plus_di = 100 * (plus_dm.rolling(14).mean() / atr)
            minus_di = 100 * (minus_dm.rolling(14).mean() / atr)
            dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di + 1e-10)
            adx = dx.rolling(14).mean().iloc[-1]
            
            if adx > 30:
                return 'strong_trend'
            elif adx < 20:
                return 'ranging'
            else:
                return 'weak_trend'
        except Exception:
            return 'weak_trend'
    
    def _get_volatility_direction(self, volatility: float) -> float:
        """波动率方向分量 (P0修复: 不再乘以0)"""
        if volatility > 0.7:
            return -0.2  # 高波动 → 偏空
        elif volatility < 0.3:
            return 0.15  # 低波动 → 偏多(趋势延续)
        return 0.0
    
    def combine_signals(self, factors: Dict[str, float], df: pd.DataFrame = None) -> Tuple[int, float]:
        """
        组合所有因子信号 (P0+P2优化版)
        
        P0修复: 波动率参与方向判断(不再*0)
        P2增强: 根据ADX自动调节因子权重
        """
        if not factors or len(factors) < 4:
            return 0, 0.0
        
        # 获取当前使用的权重
        weights = self.factor_weights
        if self.dynamic_weights_enabled and df is not None:
            regime = self._detect_market_regime(df)
            if regime in self.market_regime_weights:
                weights = self.market_regime_weights[regime]
                logger.debug(f"📊 市场状态: {regime}, 动态权重: {weights}")
        
        # 波动率方向分量 (P0: 改为有效参与方向)
        vol_direction = self._get_volatility_direction(factors.get('volatility', 0.5))
        
        # 加权组合 (P0: volatility * 0 已移除)
        combined_score = (
            factors.get('momentum', 0) * weights['momentum'] +
            factors.get('trend', 0) * weights['trend'] +
            vol_direction * weights['volatility'] +
            factors.get('mean_reversion', 0) * weights['mean_reversion']
        )
        
        # 波动率置信度调整：高波动压低所有信号置信度 (优化: 压制力度减半)
        raw_vol = factors.get('volatility', 0.5)
        confidence_adjust = 1.0 - raw_vol * 0.15  # 优化: 0.85~1.0 (原0.7~1.0)
        
        # 确定信号方向
        signal_threshold = 0.15
        if combined_score > signal_threshold:
            signal = 1
        elif combined_score < -signal_threshold:
            signal = -1
        else:
            signal = 0
        
        # 计算置信度
        confidence = min(abs(combined_score) / 0.5, 1.0) * confidence_adjust
        confidence = max(confidence, 0.0)
        
        # 最低置信度过滤
        if confidence < self.min_confidence_score:
            signal = 0
            confidence = 0.0
        
        self.combined_signal = signal
        self.signal_confidence = confidence
        
        logger.debug(f"🎯 组合信号: {signal}, 置信度: {confidence:.2f}, 综合得分: {combined_score:.3f}, 权重: {weights}")
        
        return signal, confidence
    
    def check_gold_session(self, current_time: datetime = None) -> bool:
        """
        检查是否在黄金交易活跃时段
        
        XAUUSD最佳交易时段：
        - 伦敦盘: 15:00-23:00 (UTC+8)
        - 纽约盘: 20:00-04:00 (UTC+8)
        - 重叠时段: 20:00-23:00 (最佳)
        
        Args:
            current_time: 当前时间
        
        Returns:
            是否为活跃交易时段
        """
        if not self.gold_session_filter:
            return True
        
        if current_time is None:
            current_time = datetime.now()
        
        hour = current_time.hour
        
        # 活跃时段（北京时间 UTC+8）
        active_hours = list(range(15, 24)) + list(range(0, 4))
        
        is_active = hour in active_hours
        
        if not is_active:
            logger.debug(f"⏰ 非黄金活跃时段 (当前: {hour}:00)，跳过交易")
        
        return is_active
    
    def generate_trade_signal(self, df: pd.DataFrame, current_time: datetime = None) -> Dict:
        """
        生成最终交易信号 (P0+P2优化版)
        
        P0: ATR动态SL/TP替代固定点数
        P2: 自适应仓位 + pass df给combine_signals
        """
        result = {
            'strategy_name': 'multi_factor_combo_optimized',
            'signal': 0,
            'confidence': 0.0,
            'factors': {},
            'reasoning': '',
            'timestamp': datetime.now().isoformat(),
            'atr': 0.0,
            'stop_loss': 0.0,
            'take_profit': 0.0,
            'position_size': 0.0,
        }
        
        try:
            # 1. 检查交易时段
            if not self.check_gold_session(current_time):
                result['reasoning'] = '非黄金活跃交易时段'
                return result
            
            # 2. 计算所有因子
            factors = self.calculate_all_factors(df)
            if not factors:
                result['reasoning'] = '因子计算失败（数据不足）'
                return result
            
            result['factors'] = factors
            
            # 3. 组合信号 (含P2动态权重)
            signal, confidence = self.combine_signals(factors, df)
            
            result['signal'] = signal
            result['confidence'] = confidence
            
            # 4. 计算ATR动态止损止盈 (P0: 替代固定点数)
            current_price = df['close'].iloc[-1]
            atr_value = self._get_current_atr(df)
            result['atr'] = round(atr_value, 4)
            
            if signal != 0:
                # ATR动态SL/TP
                sl_distance = atr_value * self.atr_sl_mult
                tp_distance = atr_value * self.atr_tp_mult
                
                if signal == 1:  # BUY
                    result['stop_loss'] = round(current_price - sl_distance, 2)
                    result['take_profit'] = round(current_price + tp_distance, 2)
                else:  # SELL
                    result['stop_loss'] = round(current_price + sl_distance, 2)
                    result['take_profit'] = round(current_price - tp_distance, 2)
                
                # P2: 自适应仓位
                result['position_size'] = self._calculate_adaptive_position(signal, factors, current_price, atr_value)
            
            # 5. 生成推理说明
            if signal == 1:
                result['reasoning'] = f"多因子看涨 | 置信度:{confidence:.0%} | " \
                    f"动量:{factors.get('momentum',0):+.2f} 趋势:{factors.get('trend',0):+.2f} " \
                    f"波动率:{factors.get('volatility',0):.2f} 均值回归:{factors.get('mean_reversion',0):+.2f} | " \
                    f"ATR SL:{result.get('stop_loss',0):.2f} TP:{result.get('take_profit',0):.2f}"
            elif signal == -1:
                result['reasoning'] = f"多因子看跌 | 置信度:{confidence:.0%} | " \
                    f"动量:{factors.get('momentum',0):+.2f} 趋势:{factors.get('trend',0):+.2f} " \
                    f"波动率:{factors.get('volatility',0):.2f} 均值回归:{factors.get('mean_reversion',0):+.2f} | " \
                    f"ATR SL:{result.get('stop_loss',0):.2f} TP:{result.get('take_profit',0):.2f}"
            else:
                result['reasoning'] = f"多因子观望 | 置信度:{confidence:.0%}<{self.min_confidence_score:.0%}"
            
            logger.info(f"✅ 多因子组合策略信号: {result['reasoning']}")
            
        except Exception as e:
            logger.error(f"❌ 多因子组合策略执行失败: {e}")
            import traceback
            traceback.print_exc()
            result['reasoning'] = f'策略执行错误: {str(e)}'
        
        return result
    
    def _get_current_atr(self, df: pd.DataFrame) -> float:
        """计算当前ATR值"""
        high, low, close = df['high'], df['low'], df['close']
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return float(tr.rolling(window=self.volatility_atr_period).mean().iloc[-1])
    
    def _calculate_adaptive_position(self, signal: int, factors: Dict, price: float, atr: float) -> float:
        """P2: 自适应仓位计算"""
        if not self.adaptive_sizing_enabled:
            return self.base_position
        
        # 基础仓位
        pos = self.base_position
        
        # 置信度调节 (0.5~1.5x)
        conf_mult = 0.5 + self.signal_confidence * 1.0
        pos *= conf_mult
        
        # 方向一致性调节: 动量/tend/均值回归方向一致 → 加仓
        directions = [
            np.sign(factors.get('momentum', 0)),
            np.sign(factors.get('trend', 0)),
            np.sign(factors.get('mean_reversion', 0)),
        ]
        agreement = sum(1 for d in directions if d == signal or d == 0)
        agreement_mult = 0.7 + agreement * 0.15  # 0.7~1.15
        pos *= agreement_mult
        
        # 波动率调节 (0.5~1.0x)
        vol = factors.get('volatility', 0.5)
        vol_mult = max(0.5, 1.0 - vol * 0.5)
        pos *= vol_mult
        
        # 连续亏损递减
        loss_mult = max(0.4, 1.0 - self.consecutive_loss_count * 0.15)
        pos *= loss_mult
        
        # 限制范围并舍入
        pos = max(self.min_position, min(pos, self.max_position))
        return round(pos, 2)
    
    def record_trade_result(self, profit: float):
        """记录交易结果，更新连续亏损计数"""
        if profit < 0:
            self.consecutive_loss_count += 1
        else:
            self.consecutive_loss_count = 0
    
    def get_strategy_info(self) -> Dict:
        """
        获取策略信息
        """
        return {
            'name': '多因子组合策略 (优化版)',
            'description': 'P0:波动率修复 P1:ATR风控 P2:动态权重+自适应仓位',
            'symbol': self.symbol,
            'timeframe': self.timeframe,
            'factor_weights': self.factor_weights,
            'dynamic_weights_enabled': self.dynamic_weights_enabled,
            'current_factors': self.current_factors,
            'last_signal': self.combined_signal,
            'last_confidence': self.signal_confidence,
            'parameters': {
                'atr_sl_mult': self.atr_sl_mult,
                'atr_tp_mult': self.atr_tp_mult,
                'dynamic_weights': self.market_regime_weights if self.dynamic_weights_enabled else 'disabled',
                'adaptive_position': {
                    'base': self.base_position,
                    'range': [self.min_position, self.max_position]
                },
                'min_confidence_score': self.min_confidence_score
            }
        }


# ==================== 测试代码 ====================
if __name__ == '__main__':
    print("=" * 80)
    print("多因子组合策略测试")
    print("=" * 80)
    
    # 创建模拟数据
    dates = pd.date_range(start='2024-01-01', periods=100, freq='h')
    np.random.seed(42)
    
    data = {
        'open': 2000 + np.cumsum(np.random.randn(100) * 2),
        'high': 2000 + np.cumsum(np.random.randn(100) * 2) + np.abs(np.random.randn(100) * 3),
        'low': 2000 + np.cumsum(np.random.randn(100) * 2) - np.abs(np.random.randn(100) * 3),
        'close': 2000 + np.cumsum(np.random.randn(100) * 2),
        'volume': np.random.randint(1000, 5000, 100)
    }
    
    df = pd.DataFrame(data, index=dates)
    
    # 创建策略实例
    strategy = MultiFactorComboStrategy()
    
    # 生成信号
    signal = strategy.generate_trade_signal(df)
    
    print("\n策略信息:")
    info = strategy.get_strategy_info()
    for key, value in info.items():
        if key not in ['current_factors']:
            print(f"  {key}: {value}")
    
    print(f"\n交易信号:")
    print(f"  信号: {signal['signal']} ({'买入' if signal['signal']==1 else '卖出' if signal['signal']==-1 else '观望'})")
    print(f"  置信度: {signal['confidence']:.2%}")
    print(f"  原因: {signal['reasoning']}")
    
    print("\n因子得分:")
    for factor_name, score in signal.get('factors', {}).items():
        print(f"  {factor_name}: {score:+.3f}")
    
    print("\n" + "=" * 80)
    print("测试完成!")
    print("=" * 80)
