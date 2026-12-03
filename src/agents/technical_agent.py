"""
技术分析 Agent
基于多周期技术指标生成交易信号

职责:
- 4H 趋势判断（EMA, MACD, ADX）
- 1H 动量分析（RSI, Stochastic）
- 5M 入场信号（形态识别，支撑阻力）
"""

from typing import Dict, Optional, List
import pandas as pd
import numpy as np
import logging

# 日志兼容处理
try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

# 尝试导入 ta 库
import pandas as pd

try:
    from ta.trend import EMAIndicator, MACD, ADXIndicator
    from ta.momentum import RSIIndicator, StochasticOscillator
    from ta.volatility import AverageTrueRange
    TA_AVAILABLE = True
except ImportError:
    TA_AVAILABLE = False

def simple_ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def simple_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

from .base_agent import RuleBasedAgent
from .signal_types import TradingSignal, SignalType, create_signal


class TechnicalAgent(RuleBasedAgent):
    """
    技术分析智能体
    
    使用规则系统实现：
    1. 4H 周期判断主要趋势
    2. 1H 周期确认动量
    3. 5M 周期寻找入场点
    """
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__("TechnicalAgent", config)
        
        # 配置参数
        self.symbol = self.config.get('symbol', 'XAUUSD')
        self.timeframes = self.config.get('timeframes', ['4H', '1H', '5M'])
        
        # 🔧 方案D：自适应学习机制
        self.recent_signals = []  # 记录最近的信号和结果
        self.max_history = 50  # 最多保留50个历史记录
        self.adaptive_confidence_threshold = 0.5  # 初始置信度阈值
        
        # 初始化规则
        self._init_rules()
        
        logger.info(f"📊 TechnicalAgent 初始化完成 - 品种：{self.symbol}")
    
    def _init_rules(self):
        """初始化技术分析规则"""
        
        # ===== 4H 趋势判断规则 =====
        
        def check_ema_golden_cross(data_4h: Dict) -> bool:
            """规则 1: EMA 金叉（EMA20 > EMA50）"""
            if not data_4h or 'ema20' not in data_4h or 'ema50' not in data_4h:
                return False
            
            ema20 = data_4h['ema20']
            ema50 = data_4h['ema50']
            
            # 当前金叉
            if ema20[-1] > ema50[-1]:
                # 并且之前死叉或接近
                if ema20[-2] <= ema50[-2] or abs(ema20[-1] - ema50[-1]) < 0.5:
                    return True
            return False
        
        def check_ema_bearish_cross(data_4h: Dict) -> bool:
            """规则 2: EMA 死叉（EMA20 < EMA50）"""
            if not data_4h or 'ema20' not in data_4h or 'ema50' not in data_4h:
                return False
            
            ema20 = data_4h['ema20']
            ema50 = data_4h['ema50']
            
            if ema20[-1] < ema50[-1]:
                if ema20[-2] >= ema50[-2] or abs(ema20[-1] - ema50[-1]) < 0.5:
                    return True
            return False
        
        def check_price_above_ema(data_4h: Dict) -> bool:
            """规则 3: 价格在 EMA20 之上（看涨趋势）"""
            if not data_4h or 'close' not in data_4h or 'ema20' not in data_4h:
                logger.debug(f"   ❌ check_price_above_ema: 缺少数据")
                return False
            
            result = data_4h['close'][-1] > data_4h['ema20'][-1]
            if not result:
                logger.debug(f"   ❌ check_price_above_ema: close={data_4h['close'][-1]:.2f}, ema20={data_4h['ema20'][-1]:.2f}")
            return result
        
        def check_macd_positive(data_4h: Dict) -> bool:
            """规则 4: MACD 柱状图在零轴上方"""
            if not data_4h or 'macd_hist' not in data_4h:
                return False
            
            return data_4h['macd_hist'][-1] > 0
        
        def check_adx_strong_trend(data_4h: Dict) -> bool:
            """规则 5: ADX > 20（中等趋势，放宽阈值）"""
            if not data_4h or 'adx' not in data_4h:
                return False
            
            return data_4h['adx'][-1] > 20  # 从25降到20
        
        # 添加 4H 规则（调整权重）
        self.add_rule('4h_ema_golden_cross', check_ema_golden_cross, weight=2.0)
        self.add_rule('4h_ema_bearish_cross', check_ema_bearish_cross, weight=2.0)
        self.add_rule('4h_price_above_ema', check_price_above_ema, weight=1.8)  # 从1.5提升到1.8
        self.add_rule('4h_macd_positive', check_macd_positive, weight=1.8)  # 从1.5提升到1.8
        self.add_rule('4h_adx_strong', check_adx_strong_trend, weight=1.2)  # 从1.0提升到1.2
        
        # ===== 5M 入场信号规则 =====
        
        def check_rsi_oversold(data_5m: Dict) -> bool:
            """规则 6: RSI 超卖（< 35，放宽阈值）"""
            if not data_5m or 'rsi' not in data_5m:
                return False
            
            return data_5m['rsi'][-1] < 35  # 从30放宽到35
        
        def check_rsi_overbought(data_5m: Dict) -> bool:
            """规则 7: RSI 超买（> 65，放宽阈值）"""
            if not data_5m or 'rsi' not in data_5m:
                return False
            
            return data_5m['rsi'][-1] > 65  # 从70收紧到65
        
        def check_pin_bar_bullish(data_5m: Dict) -> bool:
            """规则 8: 看涨 Pin Bar 形态"""
            if not data_5m or 'high' not in data_5m or 'low' not in data_5m or 'close' not in data_5m:
                return False
            
            high = data_5m['high'][-1]
            low = data_5m['low'][-1]
            close = data_5m['close'][-1]
            open_price = data_5m['open'][-1]
            
            body = abs(close - open_price)
            upper_wick = high - max(open_price, close)
            lower_wick = min(open_price, close) - low
            total_range = high - low
            
            # Pin Bar 特征：长下影线，小实体（放宽条件）
            if total_range == 0:
                return False
            
            lower_ratio = lower_wick / total_range
            body_ratio = body / total_range
            
            return lower_ratio > 0.5 and body_ratio < 0.4  # 从0.6/0.3放宽到0.5/0.4
        
        def check_support_bounce(data_5m: Dict) -> bool:
            """规则 9: 支撑位反弹（看涨）"""
            if not data_5m:
                return False
            
            # 🎯 V2.0: 适配两种数据结构
            if 'support_levels' in data_5m:
                support_levels = data_5m['support_levels']
                # 如果是 Series，取最后一个值
                if hasattr(support_levels, 'iloc'):
                    support_levels = support_levels.iloc[-1] if len(support_levels) > 0 else []
            else:
                return False
            
            if not support_levels:
                return False
            
            current_price = data_5m['close'][-1]
            
            # 检查是否接近支撑位（±1%，放宽范围）
            for support in support_levels:
                if abs(current_price - support) / support < 0.01:  # 从0.005放宽到0.01
                    return True
            
            return False
        
        # ===== 新增看空规则 =====
        
        def check_price_below_ema(data_4h: Dict) -> bool:
            """规则 10: 价格在 EMA20 之下（看跌趋势）"""
            if not data_4h or 'close' not in data_4h or 'ema20' not in data_4h:
                return False
            
            return data_4h['close'][-1] < data_4h['ema20'][-1]
        
        def check_macd_negative(data_4h: Dict) -> bool:
            """规则 11: MACD 柱状图在零轴下方（看跌）"""
            if not data_4h or 'macd_hist' not in data_4h:
                return False
            
            return data_4h['macd_hist'][-1] < 0
        
        def check_pin_bar_bearish(data_5m: Dict) -> bool:
            """规则 12: 看跌 Pin Bar 形态"""
            if not data_5m or 'high' not in data_5m or 'low' not in data_5m or 'close' not in data_5m:
                return False
            
            high = data_5m['high'][-1]
            low = data_5m['low'][-1]
            close = data_5m['close'][-1]
            open_price = data_5m['open'][-1]
            
            body = abs(close - open_price)
            upper_wick = high - max(open_price, close)
            lower_wick = min(open_price, close) - low
            total_range = high - low
            
            # Pin Bar 特征：长上影线，小实体（放宽条件）
            if total_range == 0:
                return False
            
            upper_ratio = upper_wick / total_range
            body_ratio = body / total_range
            
            return upper_ratio > 0.5 and body_ratio < 0.4  # 从0.6/0.3放宽到0.5/0.4
        
        def check_resistance_rejection(data_5m: Dict) -> bool:
            """规则 13: 阻力位拒绝（看跌）"""
            if not data_5m:
                return False
            
            # 🎯 V2.0: 适配两种数据结构
            if 'resistance_levels' in data_5m:
                resistance_levels = data_5m['resistance_levels']
                # 如果是 Series，取最后一个值
                if hasattr(resistance_levels, 'iloc'):
                    resistance_levels = resistance_levels.iloc[-1] if len(resistance_levels) > 0 else []
            else:
                return False
            
            if not resistance_levels:
                return False
            
            current_price = data_5m['close'][-1]
            
            # 检查是否接近阻力位（±1%，放宽范围）
            for resistance in resistance_levels:
                if abs(current_price - resistance) / resistance < 0.01:  # 从0.005放宽到0.01
                    return True
            
            return False
        
        # ===== 新增规则：成交量和动量确认 =====
        
        def check_volume_spike(data_5m: Dict) -> bool:
            """规则 14: 成交量突增（确认信号强度）"""
            if not data_5m or 'volume' not in data_5m:
                return False
            
            volume_data = data_5m['volume']
            if len(volume_data) < 20:
                return False
            
            # 计算过去20根K线的平均成交量
            avg_volume = np.mean(volume_data[-20:-1])
            current_volume = volume_data[-1]
            
            # 成交量是平均的1.5倍以上视为突增
            return current_volume > avg_volume * 1.5
        
        def check_momentum_acceleration(data_4h: Dict) -> bool:
            """规则 15: 动量加速（价格变化率增加）"""
            if not data_4h or 'close' not in data_4h:
                return False
            
            close_data = data_4h['close']
            if len(close_data) < 6:
                return False
            
            # 最近3根K线的价格变化率
            recent_change = (close_data[-1] - close_data[-3]) / close_data[-3]
            # 之前3根K线的价格变化率
            prev_change = (close_data[-4] - close_data[-6]) / close_data[-6]
            
            # 动量加速：当前变化率绝对值是之前的1.5倍以上
            if abs(prev_change) < 0.001:  # 避免除以接近0的值
                return abs(recent_change) > 0.005
            
            return abs(recent_change) > abs(prev_change) * 1.5
        
        # 添加 5M 规则（调整权重）
        self.add_rule('5m_rsi_oversold', check_rsi_oversold, weight=1.8)  # 从1.5提升到1.8
        self.add_rule('5m_rsi_overbought', check_rsi_overbought, weight=1.8)  # 从1.5提升到1.8
        self.add_rule('5m_pin_bar_bullish', check_pin_bar_bullish, weight=2.0)
        self.add_rule('5m_support_bounce', check_support_bounce, weight=1.8)  # 从1.5提升到1.8
        
        # 添加新增的看空规则（调整权重）
        self.add_rule('4h_price_below_ema', check_price_below_ema, weight=1.8)  # 从1.5提升到1.8
        self.add_rule('4h_macd_negative', check_macd_negative, weight=1.8)  # 从1.5提升到1.8
        self.add_rule('5m_pin_bar_bearish', check_pin_bar_bearish, weight=2.0)
        self.add_rule('5m_resistance_rejection', check_resistance_rejection, weight=1.8)  # 从1.5提升到1.8
        
        # 添加新增规则：成交量和动量
        self.add_rule('5m_volume_spike', check_volume_spike, weight=1.5)  # 中等权重
        self.add_rule('4h_momentum_acceleration', check_momentum_acceleration, weight=1.5)  # 中等权重
        
        # ===== 🐉 神龙通道指标规则（1M周期）=====
        
        # 导入神龙通道指标
        try:
            from src.ai_models.shenlong_channel import ShenlongChannel
            self.shenlong_1m = ShenlongChannel(
                belt_period=20,
                belt_ema_period=90,
                xma_n=25,
                xma_n1=25
            )
            logger.info("✅ 神龙通道指标加载成功")
        except Exception as e:
            logger.warning(f"⚠️ 神龙通道指标加载失败: {e}")
            self.shenlong_1m = None
        
        if self.shenlong_1m:
            def check_shenlong_breakout_up(data_1m: Dict) -> bool:
                """规则: 1M 神龙通道突破上轨（强看涨）"""
                try:
                    if not data_1m or 'df' not in data_1m:
                        return False
                    
                    df_1m = data_1m['df']
                    df_with_channel = self.shenlong_1m.calculate(df_1m)
                    
                    if len(df_with_channel) < 100:
                        return False
                    
                    current = df_with_channel.iloc[-1]
                    signal = self.shenlong_1m.generate_signal(df_with_channel)
                    
                    # 只在强信号时触发（置信度 >= 0.7）
                    return signal['signal'] == 'BUY' and signal['confidence'] >= 0.7
                except Exception as e:
                    logger.debug(f"神龙通道突破上轨检查失败: {e}")
                    return False
            
            def check_shenlong_breakout_down(data_1m: Dict) -> bool:
                """规则: 1M 神龙通道突破下轨（强看跌）"""
                try:
                    if not data_1m or 'df' not in data_1m:
                        return False
                    
                    df_1m = data_1m['df']
                    df_with_channel = self.shenlong_1m.calculate(df_1m)
                    
                    if len(df_with_channel) < 100:
                        return False
                    
                    current = df_with_channel.iloc[-1]
                    signal = self.shenlong_1m.generate_signal(df_with_channel)
                    
                    # 只在强信号时触发（置信度 >= 0.7）
                    return signal['signal'] == 'SELL' and signal['confidence'] >= 0.7
                except Exception as e:
                    logger.debug(f"神龙通道突破下轨检查失败: {e}")
                    return False
            
            def check_shenlong_cross_up(data_1m: Dict) -> bool:
                """规则: 1M 神龙通道中轨向上穿越（中等看涨）"""
                try:
                    if not data_1m or 'df' not in data_1m:
                        return False
                    
                    df_1m = data_1m['df']
                    df_with_channel = self.shenlong_1m.calculate(df_1m)
                    
                    if len(df_with_channel) < 100:
                        return False
                    
                    signal = self.shenlong_1m.generate_signal(df_with_channel)
                    
                    # 中等置信度信号（0.6-0.7）
                    return (signal['signal'] == 'BUY' and 
                            0.6 <= signal['confidence'] < 0.7)
                except Exception as e:
                    logger.debug(f"神龙通道中轨向上穿越检查失败: {e}")
                    return False
            
            def check_shenlong_cross_down(data_1m: Dict) -> bool:
                """规则: 1M 神龙通道中轨向下穿越（中等看跌）"""
                try:
                    if not data_1m or 'df' not in data_1m:
                        return False
                    
                    df_1m = data_1m['df']
                    df_with_channel = self.shenlong_1m.calculate(df_1m)
                    
                    if len(df_with_channel) < 100:
                        return False
                    
                    signal = self.shenlong_1m.generate_signal(df_with_channel)
                    
                    # 中等置信度信号（0.6-0.7）
                    return (signal['signal'] == 'SELL' and 
                            0.6 <= signal['confidence'] < 0.7)
                except Exception as e:
                    logger.debug(f"神龙通道中轨向下穿越检查失败: {e}")
                    return False
            
            # 添加神龙通道规则
            self.add_rule('1m_shenlong_breakout_up', check_shenlong_breakout_up, weight=2.2)
            self.add_rule('1m_shenlong_breakout_down', check_shenlong_breakout_down, weight=2.2)
            self.add_rule('1m_shenlong_cross_up', check_shenlong_cross_up, weight=1.8)
            self.add_rule('1m_shenlong_cross_down', check_shenlong_cross_down, weight=1.8)
            
            logger.info("✅ 神龙通道规则添加完成（4条规则）")
        
        logger.debug("TechnicalAgent 规则初始化完成")
        logger.info(f"✅ TechnicalAgent 规则统计: {len(self.rules)} 个规则")
    
    def analyze(self, market_data: Dict) -> Optional[TradingSignal]:
        """
        分析市场数据并生成信号
        
        Args:
            market_data: 包含多周期数据的字典
                {
                    '4H': DataFrame with OHLCV + indicators,
                    '1H': DataFrame with OHLCV + indicators,
                    '5M': DataFrame with OHLCV + indicators
                }
        
        Returns:
            TradingSignal 或 None
        """
        try:
            if not market_data:
                logger.warning("⚠️ 无市场数据，无法分析")
                return None
            
            # 提取各周期数据
            data_4h = self._extract_indicators(market_data.get('4H'))
            data_1h = self._extract_indicators(market_data.get('1H'))
            data_5m = self._extract_indicators(market_data.get('5M'))
            
            # 🐉 提取 1M 数据（用于神龙通道）
            data_1m = None
            if '1M' in market_data and self.shenlong_1m:
                data_1m = {'df': market_data['1M']}  # 直接传递 DataFrame
            
            # 🔧 调试：输出提取的数据结构
            logger.debug(f"🔍 TechnicalAgent 数据提取:")
            logger.debug(f"   data_4h keys: {list(data_4h.keys()) if data_4h else None}")
            logger.debug(f"   data_4h close length: {len(data_4h['close']) if data_4h and 'close' in data_4h else 0}")
            logger.debug(f"   data_4h ema20 length: {len(data_4h['ema20']) if data_4h and 'ema20' in data_4h else 0}")
            
            # 评估 4H 趋势规则
            rule_results_4h = self.evaluate_rules(data_4h)
            
            # 过滤出 4H 规则
            rule_results_4h_filtered = {
                k: v for k, v in rule_results_4h.items() 
                if k.startswith('4h_')
            }
            
            # 判断 4H 趋势方向
            bullish_4h = sum(1 for v in rule_results_4h_filtered.values() if v)
            bearish_4h = len(rule_results_4h_filtered) - bullish_4h
            
            trend_4h = 'BULLISH' if bullish_4h > bearish_4h else ('BEARISH' if bearish_4h > bullish_4h else 'NEUTRAL')
            
            # 评估 5M 入场规则
            rule_results_5m = self.evaluate_rules(data_5m)
            
            # 过滤出 5M 规则
            rule_results_5m_filtered = {
                k: v for k, v in rule_results_5m.items()
                if k.startswith('5m_')
            }
            
            # 🐉 评估神龙通道规则（1M）
            rule_results_1m = {}
            if data_1m and self.shenlong_1m:
                rule_results_1m = self.evaluate_rules(data_1m)
                # 过滤出 1M 神龙通道规则
                rule_results_1m_filtered = {
                    k: v for k, v in rule_results_1m.items()
                    if k.startswith('1m_shenlong_')
                }
                logger.debug(f"   1M神龙通道规则: {rule_results_1m_filtered}")
            else:
                rule_results_1m_filtered = {}
            
            # 综合判断
            signal_type, confidence, reasoning = self._combine_signals(
                trend_4h, 
                rule_results_4h_filtered,
                rule_results_5m_filtered,
                data_5m,
                rule_results_1m_filtered  # 🐉 传递神龙通道规则结果
            )
            
            # 🔧 调试：输出规则结果
            logger.debug(f"🔍 TechnicalAgent 规则结果:")
            logger.debug(f"   4H趋势: {trend_4h}")
            logger.debug(f"   4H规则: {rule_results_4h_filtered}")
            logger.debug(f"   5M规则: {rule_results_5m_filtered}")
            logger.debug(f"   最终信号: {signal_type}, 置信度: {confidence}")
            
            # 🔧 方案D：自适应调整 - 根据历史表现动态调整阈值
            if confidence >= self.adaptive_confidence_threshold or signal_type == SignalType.HOLD:
                # 记录信号（简化版：仅记录信号类型和置信度）
                self.recent_signals.append({
                    'signal': signal_type.name if signal_type else 'NONE',
                    'confidence': confidence,
                    'timestamp': len(self.recent_signals)
                })
                
                # 保持历史记录在合理范围
                if len(self.recent_signals) > self.max_history:
                    self.recent_signals = self.recent_signals[-self.max_history:]
                
                # 简单自适应逻辑：如果最近10个信号中有>60%是高置信度(>0.8)，降低阈值
                if len(self.recent_signals) >= 10:
                    recent_high_conf = sum(1 for s in self.recent_signals[-10:] if s['confidence'] > 0.8)
                    if recent_high_conf > 6:
                        self.adaptive_confidence_threshold = max(0.4, self.adaptive_confidence_threshold - 0.05)
                        logger.debug(f"   📈 自适应调整：降低阈值到 {self.adaptive_confidence_threshold:.2f}")
                    elif recent_high_conf < 3:
                        self.adaptive_confidence_threshold = min(0.7, self.adaptive_confidence_threshold + 0.05)
                        logger.debug(f"   📉 自适应调整：提高阈值到 {self.adaptive_confidence_threshold:.2f}")
            
            # 🔧 修复: 即使信号不明确，也要返回 HOLD 信号并说明理由
            if signal_type == SignalType.HOLD or confidence < self.adaptive_confidence_threshold:
                logger.debug("🤔 信号不明确，返回 HOLD 信号")
                
                # 构建详细的观望理由
                hold_reasoning = f"技术面观望 - "
                
                if signal_type == SignalType.HOLD:
                    hold_reasoning += "多空信号平衡，无明显方向。"
                else:
                    hold_reasoning += f"置信度 {confidence:.2f} 低于阈值 {self.adaptive_confidence_threshold:.2f}。"
                
                # 添加具体规则触发情况
                if rule_results_5m_filtered:
                    triggered = list(rule_results_5m_filtered.keys())
                    hold_reasoning += f" 5分钟规则触发: {', '.join(triggered[:3])}。"
                else:
                    hold_reasoning += " 无5分钟规则触发。"
                
                if trend_4h:
                    hold_reasoning += f" 4小时趋势: {trend_4h}。"
                
                # 创建 HOLD 信号
                signal = create_signal(
                    agent_name=self.name,
                    signal='hold',
                    confidence=confidence,  # ✅ 保留真实置信度
                    reasoning=hold_reasoning,
                    metadata={
                        'trend_4h': trend_4h,
                        'bullish_4h_count': bullish_4h,
                        'bearish_4h_count': bearish_4h,
                        'triggered_rules': list(rule_results_5m_filtered.keys()),
                        'reason_for_hold': 'low_confidence' if confidence < self.adaptive_confidence_threshold else 'balanced_signals'
                    }
                )
                
                # 更新状态
                self.last_signal = signal
                self.last_analysis_time = pd.Timestamp.now().to_pydatetime()
                
                # 发布信号到消息总线
                from .message_bus import publish, Topics
                publish(Topics.TECHNICAL_SIGNAL, signal.to_dict(), sender=self.name)
                
                logger.info(f"🤔 TechnicalAgent: HOLD (conf={confidence:.2f})")
                return signal
            
            # 创建信号
            signal = create_signal(
                agent_name=self.name,
                signal=signal_type.name.lower(),
                confidence=confidence,
                reasoning=reasoning,
                metadata={
                    'trend_4h': trend_4h,
                    'bullish_4h_count': bullish_4h,
                    'bearish_4h_count': bearish_4h,
                    'triggered_rules': list(rule_results_5m_filtered.keys())
                }
            )
            
            # 更新状态
            self.last_signal = signal
            self.last_analysis_time = pd.Timestamp.now().to_pydatetime()
            
            # 发布信号到消息总线
            from .message_bus import publish, Topics
            publish(Topics.TECHNICAL_SIGNAL, signal.to_dict(), sender=self.name)
            
            logger.info(f"📊 {signal}")
            return signal
            
        except Exception as e:
            logger.error(f"TechnicalAgent 分析失败：{e}", exc_info=True)
            return None
    
    def _extract_indicators(self, df: Optional[pd.DataFrame]) -> Dict:
        """
        从 DataFrame 提取指标数据
        
        Args:
            df: 包含价格和指标的 DataFrame
        
        Returns:
            Dict: 指标字典
        """
        if df is None or df.empty:
            return {}
        
        result = {
            'close': df['close'].values if 'close' in df.columns else [],
            'high': df['high'].values if 'high' in df.columns else [],
            'low': df['low'].values if 'low' in df.columns else [],
            'open': df['open'].values if 'open' in df.columns else [],
        }
        
        # 添加常用指标
        if TA_AVAILABLE and not df.empty:
            try:
                # EMA
                if 'ema20' not in df.columns:
                    df['ema20'] = EMAIndicator(df['close'], window=20).ema_indicator()
                if 'ema50' not in df.columns:
                    df['ema50'] = EMAIndicator(df['close'], window=50).ema_indicator()
                
                # MACD
                macd = MACD(df['close'])
                if 'macd' not in df.columns:
                    df['macd'] = macd.macd()
                if 'macd_signal' not in df.columns:
                    df['macd_signal'] = macd.macd_signal()
                if 'macd_hist' not in df.columns:
                    df['macd_hist'] = macd.macd_diff()
                
                # RSI
                if 'rsi' not in df.columns:
                    df['rsi'] = RSIIndicator(df['close'], window=14).rsi()
                
                # ADX
                adx = ADXIndicator(df['high'], df['low'], df['close'], window=14)
                if 'adx' not in df.columns:
                    df['adx'] = adx.adx()
                
                # ATR
                if 'atr' not in df.columns:
                    df['atr'] = AverageTrueRange(df['high'], df['low'], df['close'], window=14).average_true_range()
                
                # 填充结果
                result.update({
                    'ema20': df['ema20'].fillna(method='ffill').values,
                    'ema50': df['ema50'].fillna(method='ffill').values,
                    'macd': df['macd'].fillna(method='ffill').values,
                    'macd_hist': df['macd_hist'].fillna(method='ffill').values,
                    'rsi': df['rsi'].fillna(method='ffill').values,
                    'adx': df['adx'].fillna(method='ffill').values,
                    'atr': df['atr'].fillna(method='ffill').values
                })
                
            except Exception as e:
                logger.warning(f"指标计算失败：{e}，使用简单方法")
                # Fallback 到简单计算
                close_series = pd.Series(result['close'])
                result['ema20'] = simple_ema(close_series, 20).values
                result['ema50'] = simple_ema(close_series, 50).values
                result['rsi'] = simple_rsi(close_series, 14).values
        else:
            # 没有 ta 库，使用简单计算
            if len(result['close']) > 0:
                close_series = pd.Series(result['close'])
                result['ema20'] = simple_ema(close_series, 20).values
                result['ema50'] = simple_ema(close_series, 50).values
                result['rsi'] = simple_rsi(close_series, 14).values
        
        return result
    
    def _combine_signals(
        self,
        trend_4h: str,
        rule_results_4h: Dict[str, bool],
        rule_results_5m: Dict[str, bool],
        data_5m: Dict,
        rule_results_1m_shenlong: Dict[str, bool] = None  # 🐉 新增：神龙通道规则结果
    ) -> tuple:
        """
        综合多周期信号（添加动态权重调整）
        
        Returns:
            (SignalType, confidence, reasoning)
        """
        # 🔧 方案B：动态权重调整 - 根据市场状态调整规则重要性
        market_volatility = 'HIGH' if data_5m and 'atr' in data_5m and data_5m['atr'][-1] > 50 else 'NORMAL'
        
        # 高波动时：提高RSI和Pin Bar权重，降低趋势指标权重
        if market_volatility == 'HIGH':
            logger.debug(f"   🌊 检测到高波动市场，调整规则权重")
            # 临时调整权重（仅用于本次决策）
            original_weights = dict(self.rule_weights)
            self.rule_weights['5m_rsi_oversold'] = 2.2
            self.rule_weights['5m_rsi_overbought'] = 2.2
            self.rule_weights['5m_pin_bar_bullish'] = 2.5
            self.rule_weights['5m_pin_bar_bearish'] = 2.5
            self.rule_weights['4h_ema_golden_cross'] = 1.5
            self.rule_weights['4h_ema_bearish_cross'] = 1.5
        else:
            original_weights = None
        # 如果 4H 趋势明确，优先考虑
        if trend_4h == 'BULLISH':
            # 🐉 检查神龙通道信号（1M）
            shenlong_bullish = False
            shenlong_confidence_boost = 0.0
            
            if rule_results_1m_shenlong:
                # 强突破信号
                if rule_results_1m_shenlong.get('1m_shenlong_breakout_up', False):
                    shenlong_bullish = True
                    shenlong_confidence_boost = 0.15
                    logger.debug("   🐉 神龙通道：强突破上轨信号")
                # 中等穿越信号
                elif rule_results_1m_shenlong.get('1m_shenlong_cross_up', False):
                    shenlong_bullish = True
                    shenlong_confidence_boost = 0.08
                    logger.debug("   🐉 神龙通道：中轨向上穿越信号")
            
            # 看涨规则
            bullish_rules = [
                '5m_rsi_oversold',
                '5m_pin_bar_bullish',
                '5m_support_bounce'
            ]
            bearish_rules = [
                '5m_rsi_overbought'
            ]
            
            signal, conf, reason = self.calculate_signal_from_rules(
                rule_results_5m,
                bullish_rules,
                bearish_rules
            )
            
            # 如果 4H 和 5M 同向，增强置信度
            if signal == SignalType.BUY:
                conf = min(1.0, conf * 1.2)
                reason += f" | 4H 趋势：{trend_4h}"
                
                # 🐉 神龙通道确认，进一步增强
                if shenlong_bullish:
                    conf = min(1.0, conf + shenlong_confidence_boost)
                    reason += " | 🐉 1M神龙通道确认"
            
            # 🔧 方案B：恢复原始权重
            if original_weights:
                self.rule_weights.update(original_weights)
            
            return signal, conf, reason
        
        elif trend_4h == 'BEARISH':
            # 🐉 检查神龙通道信号（1M）
            shenlong_bearish = False
            shenlong_confidence_boost = 0.0
            
            if rule_results_1m_shenlong:
                # 强突破信号
                if rule_results_1m_shenlong.get('1m_shenlong_breakout_down', False):
                    shenlong_bearish = True
                    shenlong_confidence_boost = 0.15
                    logger.debug("   🐉 神龙通道：强突破下轨信号")
                # 中等穿越信号
                elif rule_results_1m_shenlong.get('1m_shenlong_cross_down', False):
                    shenlong_bearish = True
                    shenlong_confidence_boost = 0.08
                    logger.debug("   🐉 神龙通道：中轨向下穿越信号")
            
            # 看跌规则
            bullish_rules = [
                '5m_rsi_oversold'
            ]
            bearish_rules = [
                '5m_rsi_overbought',
                '5m_pin_bar_bearish'  # 🔧 修复：使用看跌pin bar而非看涨
            ]
            
            signal, conf, reason = self.calculate_signal_from_rules(
                rule_results_5m,
                bullish_rules,
                bearish_rules
            )
            
            if signal == SignalType.SELL:
                conf = min(1.0, conf * 1.2)
                reason += f" | 4H 趋势：{trend_4h}"
                
                # 🐉 神龙通道确认，进一步增强
                if shenlong_bearish:
                    conf = min(1.0, conf + shenlong_confidence_boost)
                    reason += " | 🐉 1M神龙通道确认"
            
            # 🔧 方案B：恢复原始权重
            if original_weights:
                self.rule_weights.update(original_weights)
            
            return signal, conf, reason
        
        else:
            # 4H 趋势不明朗，仅依赖 5M 信号
            all_bullish = [
                '5m_rsi_oversold',
                '5m_pin_bar_bullish',
                '5m_support_bounce'
            ]
            all_bearish = [
                '5m_rsi_overbought'
            ]
            
            signal, conf, reason = self.calculate_signal_from_rules(
                rule_results_5m,
                all_bullish,
                all_bearish
            )
            
            reason += " | 4H 震荡"
            
            # 🔧 方案B：恢复原始权重
            if original_weights:
                self.rule_weights.update(original_weights)
                logger.debug(f"   ✅ 恢复原始权重")
            
            return signal, conf, reason
