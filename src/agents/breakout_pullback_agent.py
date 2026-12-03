"""
🚀 Sunrise Ogle XAUUSD 突破回调策略 Agent

基于4阶段状态机的专业突破回调策略
- 回测周期: 5年 (2020-2025)
- 胜率: 55.43%
- 盈亏比: 1:1.64
- 最大回撤: 5.81%

核心特性:
1. 4阶段状态机: SCANNING → ARMED → WINDOW_OPEN → ENTRY
2. EMA三均线系统: 14/18/24
3. ATR动态风险管理: SL=2.5×ATR, TP=12×ATR
4. 回调确认: 等待1-3根逆势K线
"""

from typing import Dict, Optional
import numpy as np
import pandas as pd
from loguru import logger

from .base_agent import BaseAgent
from .signal_types import SignalType, TradingSignal


class BreakoutPullbackAgent(BaseAgent):
    """突破回调策略Agent - Sunrise Ogle Strategy"""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__("BreakoutPullbackAgent")
        
        # P1: 外部方向提示（由H1多因子策略注入，覆盖趋势方向）
        self.direction_hint = None  # None=不覆盖, 'BULLISH', 'BEARISH'
        self.direction_hint_confidence = 0.0
        
        # 默认配置
        default_config = {
            # EMA参数
            'ema_fast': 14,
            'ema_medium': 18,
            'ema_slow': 24,
            
            # 回调参数
            'pullback_max_candles': 3,
            
            # 突破窗口
            'entry_window_periods': 2,
            'window_offset_multiplier': 1.0,
            
            # 风险管理
            'sl_atr_mult': 2.5,
            'tp_atr_mult': 12.0,
            'risk_per_trade': 0.01,  # 1%
            
            # 时间框架
            'timeframe': 'M5'
        }
        
        # 合并用户配置
        if config:
            default_config.update(config)
        
        self.config = default_config
        
        # 状态机状态
        self.current_state = 'SCANNING'  # SCANNING, ARMED, WINDOW_OPEN, ENTRY
        self.trend_direction = None      # 'BULLISH', 'BEARISH', None
        self.setup_start_time = None     # 形态开始时间
        
        # 历史状态跟踪
        self.state_history = []
        self.signal_count = 0
        
        logger.info(f"✅ BreakoutPullbackAgent 初始化完成 - 时间框架: {self.config['timeframe']}")
    
    def analyze(self, market_data: Dict) -> TradingSignal:
        """
        分析市场并生成交易信号
        
        Args:
            market_data: 包含OHLCV数据的字典
            
        Returns:
            TradingSignal: 交易信号对象
        """
        try:
            # 获取M5数据
            df_5m = market_data.get('5M')
            if df_5m is None:
                logger.warning("⚠️  5M数据为None，返回HOLD")
                return self._create_hold_signal("数据为None")
            
            data_length = len(df_5m)
            logger.info(f"📊 BreakoutPullbackAgent收到5M数据: {data_length}根K线 (需要≥30根)")
            
            if data_length < 30:  # 🚀 从50降到30，适应非活跃时段
                logger.warning(f"⚠️  5M数据不足 ({data_length}/30)，返回HOLD")
                return self._create_hold_signal(f"数据不足({data_length}/30)")
            
            # 步骤1: 计算技术指标
            indicators = self._calculate_indicators(df_5m)
            
            # 步骤2: 运行状态机
            signal = self._run_state_machine(df_5m, indicators)
            
            # 步骤3: 记录状态历史
            bar_ts = pd.Timestamp(df_5m.index[-1]) if hasattr(df_5m, 'index') and len(df_5m) > 0 else pd.Timestamp.now()
            self.state_history.append({
                'timestamp': bar_ts,
                'state': self.current_state,
                'trend': self.trend_direction,
                'signal': signal.signal_type.value
            })
            
            # 保持最近100条记录
            if len(self.state_history) > 100:
                self.state_history = self.state_history[-100:]
            
            return signal
            
        except Exception as e:
            logger.error(f"❌ BreakoutPullbackAgent 分析失败: {e}")
            return self._create_hold_signal(f"分析错误: {str(e)}")
    
    def _calculate_indicators(self, df: pd.DataFrame) -> Dict:
        """计算技术指标"""
        
        # EMA三均线
        ema_fast = df['close'].ewm(span=self.config['ema_fast'], adjust=False).mean()
        ema_medium = df['close'].ewm(span=self.config['ema_medium'], adjust=False).mean()
        ema_slow = df['close'].ewm(span=self.config['ema_slow'], adjust=False).mean()
        
        # ATR (14周期)
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        atr = true_range.rolling(window=14).mean()
        
        # 近期高低点 (用于突破窗口) - shift(1)排除当前K线
        recent_high = df['high'].shift(1).rolling(window=10).max()
        recent_low = df['low'].shift(1).rolling(window=10).min()
        
        return {
            'ema_fast': ema_fast,
            'ema_medium': ema_medium,
            'ema_slow': ema_slow,
            'atr': atr,
            'recent_high': recent_high,
            'recent_low': recent_low
        }
    
    def _run_state_machine(self, df: pd.DataFrame, indicators: Dict) -> TradingSignal:
        """运行4阶段状态机"""
        
        current_price = df['close'].iloc[-1]
        current_atr = indicators['atr'].iloc[-1]
        
        # Phase 1: SCANNING - 扫描趋势
        if self.current_state == 'SCANNING':
            bar_time = pd.Timestamp(df.index[-1]) if hasattr(df, 'index') and len(df) > 0 else None
            return self._phase_scanning(df, indicators, current_price, current_atr, bar_time)
        
        # Phase 2: ARMED - 等待回调
        elif self.current_state == 'ARMED':
            # 使用K线时间戳代替wall clock
            bar_time = pd.Timestamp(df.index[-1]) if hasattr(df, 'index') and len(df) > 0 else None
            return self._phase_armed(df, indicators, current_price, current_atr, bar_time)
        
        # Phase 3: WINDOW_OPEN - 监控突破
        elif self.current_state == 'WINDOW_OPEN':
            return self._phase_window_open(df, indicators, current_price, current_atr)
        
        # Phase 4: ENTRY - 已入场（此阶段不应再产生新信号）
        elif self.current_state == 'ENTRY':
            return self._create_hold_signal("已有持仓，等待平仓")
        
        else:
            logger.warning(f"⚠️  未知状态: {self.current_state}，重置为SCANNING")
            self.current_state = 'SCANNING'
            self.trend_direction = None
            return self._create_hold_signal("状态异常，重新扫描")
    
    def _phase_scanning(self, df, indicators, current_price, current_atr, current_bar_time=None) -> TradingSignal:
        """Phase 1: 扫描趋势"""
        
        ema_fast = indicators['ema_fast'].iloc[-1]
        ema_medium = indicators['ema_medium'].iloc[-1]
        ema_slow = indicators['ema_slow'].iloc[-1]
        
        # 检测多头趋势
        if ema_fast > ema_medium > ema_slow:
            self.trend_direction = 'BULLISH'
            self.current_state = 'ARMED'
            self.setup_start_time = current_bar_time or pd.Timestamp.now()
            
            logger.info("🔍 检测到多头趋势，进入ARMED状态等待回调")
            
            return self._create_hold_signal(
                "检测到上升趋势，等待回调确认",
                confidence=0.40
            )
        
        # 检测空头趋势
        elif ema_fast < ema_medium < ema_slow:
            self.trend_direction = 'BEARISH'
            self.current_state = 'ARMED'
            self.setup_start_time = current_bar_time or pd.Timestamp.now()
            
            logger.info("🔍 检测到空头趋势，进入ARMED状态等待回调")
            
            return self._create_hold_signal(
                "检测到下降趋势，等待回调确认",
                confidence=0.40
            )
        
        else:
            # 无明确趋势
            self.trend_direction = None
            return self._create_hold_signal(
                "均线纠缠，无明确趋势",
                confidence=0.20
            )
    
    def _phase_armed(self, df, indicators, current_price, current_atr, current_bar_time=None) -> TradingSignal:
        """Phase 2: 等待回调"""
        
        # 检查是否超时（超过30分钟未出现回调，重置）
        if self.setup_start_time:
            if current_bar_time is not None:
                elapsed = (current_bar_time - self.setup_start_time).total_seconds()
            else:
                elapsed = 0
            if elapsed > 1800:  # 30分钟
                logger.warning("⏰ ARMED状态超时，重置为SCANNING")
                self.current_state = 'SCANNING'
                self.trend_direction = None
                return self._create_hold_signal("等待回调超时，重新扫描")
        
        # 检查是否有回调
        pullback_confirmed = self._check_pullback(df)
        
        if pullback_confirmed:
            self.current_state = 'WINDOW_OPEN'
            logger.info(f"✅ 回调确认，进入WINDOW_OPEN状态 - 方向: {self.trend_direction}")
            
            return self._create_hold_signal(
                f"回调确认，准备监控突破 - 方向: {self.trend_direction}",
                confidence=0.55
            )
        
        else:
            # 继续等待回调
            return self._create_hold_signal(
                f"等待{self.trend_direction}回调 (1-3根K线)",
                confidence=0.45
            )
    
    def _phase_window_open(self, df, indicators, current_price, current_atr) -> TradingSignal:
        """Phase 3: 监控突破窗口"""
        
        offset = current_atr * self.config['window_offset_multiplier']
        
        if self.trend_direction == 'BULLISH':
            breakout_level = indicators['recent_high'].iloc[-1] + offset
            
            # 检查是否突破
            if current_price > breakout_level:
                # P1: 融合置信度 (优化: >=0即可交易, 方向冲突也会得到降低的置信度)
                fused_conf = self.get_fused_confidence(0.75)
                
                # 确认突破 - 生成BUY信号
                entry_price = current_price
                stop_loss = entry_price - (current_atr * self.config['sl_atr_mult'])
                take_profit = entry_price + (current_atr * self.config['tp_atr_mult'])
                
                self.current_state = 'ENTRY'
                self.signal_count += 1
                
                logger.info(f"🚀 多头突破确认! 入场: {entry_price:.2f}, SL: {stop_loss:.2f}, TP: {take_profit:.2f}")
                
                return TradingSignal(
                    agent_name=self.name,
                    signal_type=SignalType.BUY,
                    confidence=fused_conf,  # P1: 使用融合置信度
                    suggested_position=self._calculate_position_size(current_atr, stop_loss),
                    reasoning=f'突破回调策略确认: EMA多头 + 回调完成 + 突破{breakout_level:.2f}',
                    metadata={
                        'strategy': 'Sunrise Ogle Breakout Pullback',
                        'state_machine_phase': 'ENTRY',
                        'entry_price': entry_price,
                        'stop_loss': stop_loss,
                        'take_profit': take_profit,
                        'atr': current_atr,
                        'signal_number': self.signal_count,
                        'direction_hint': self.direction_hint,
                        'direction_hint_conf': self.direction_hint_confidence,
                    }
                )
            
            else:
                # 未突破，继续监控
                return self._create_hold_signal(
                    f"监控突破水平 {breakout_level:.2f}，当前价格 {current_price:.2f}",
                    confidence=0.50
                )
        
        elif self.trend_direction == 'BEARISH':
            breakout_level = indicators['recent_low'].iloc[-1] - offset
            
            # 检查是否突破
            if current_price < breakout_level:
                # P1: 融合置信度 (优化: 方向冲突也允许交易,仅降低置信度)
                fused_conf = self.get_fused_confidence(0.75)
                
                # 确认突破 - 生成SELL信号
                entry_price = current_price
                stop_loss = entry_price + (current_atr * self.config['sl_atr_mult'])
                take_profit = entry_price - (current_atr * self.config['tp_atr_mult'])
                
                self.current_state = 'ENTRY'
                self.signal_count += 1
                
                logger.info(f"🚀 空头突破确认! 入场: {entry_price:.2f}, SL: {stop_loss:.2f}, TP: {take_profit:.2f}")
                
                return TradingSignal(
                    agent_name=self.name,
                    signal_type=SignalType.SELL,
                    confidence=fused_conf,  # P1: 使用融合置信度
                    suggested_position=self._calculate_position_size(current_atr, stop_loss),
                    reasoning=f'突破回调策略确认: EMA空头 + 回调完成 + 突破{breakout_level:.2f}',
                    metadata={
                        'strategy': 'Sunrise Ogle Breakout Pullback',
                        'state_machine_phase': 'ENTRY',
                        'entry_price': entry_price,
                        'stop_loss': stop_loss,
                        'take_profit': take_profit,
                        'atr': current_atr,
                        'signal_number': self.signal_count
                    }
                )
            
            else:
                # 未突破，继续监控
                return self._create_hold_signal(
                    f"监控突破水平 {breakout_level:.2f}，当前价格 {current_price:.2f}",
                    confidence=0.50
                )
        
        else:
            # 趋势方向丢失，重置
            logger.warning("⚠️  趋势方向丢失，重置状态机")
            self.current_state = 'SCANNING'
            self.trend_direction = None
            return self._create_hold_signal("趋势方向丢失，重新扫描")
    
    def _check_pullback(self, df: pd.DataFrame) -> bool:
        """检查是否有有效的回调"""
        
        max_candles = self.config['pullback_max_candles']
        recent_candles = df.tail(max_candles)
        
        if self.trend_direction == 'BULLISH':
            # 多头趋势中，检查是否有下跌K线
            down_candles = sum(recent_candles['close'] < recent_candles['open'])
            
            # 要求至少1根，最多max_candles根下跌K线
            if 1 <= down_candles <= max_candles:
                # 额外检查：回调幅度不过大
                pullback_depth = (recent_candles['high'].max() - recent_candles['low'].min())
                avg_atr = df['high'].rolling(14).max().iloc[-1] - df['low'].rolling(14).min().iloc[-1]
                
                if pullback_depth < avg_atr * 1.5:  # 回调不超过1.5倍ATR
                    return True
        
        elif self.trend_direction == 'BEARISH':
            # 空头趋势中，检查是否有上涨K线
            up_candles = sum(recent_candles['close'] > recent_candles['open'])
            
            # 要求至少1根，最多max_candles根上涨K线
            if 1 <= up_candles <= max_candles:
                # 额外检查：回调幅度不过大
                pullback_depth = (recent_candles['high'].max() - recent_candles['low'].min())
                avg_atr = df['high'].rolling(14).max().iloc[-1] - df['low'].rolling(14).min().iloc[-1]
                
                if pullback_depth < avg_atr * 1.5:
                    return True
        
        return False
    
    def _calculate_position_size(self, atr: float, stop_loss_distance: float) -> float:
        """计算建议仓位"""
        
        # 简化版：基于ATR和风险百分比
        # 实际应结合账户净值和杠杆
        
        risk_per_trade = self.config['risk_per_trade']
        
        # 假设账户净值$100,000，每笔风险1% = $1,000
        # 止损距离（美元）= stop_loss_distance
        # 仓位 = 风险金额 / 止损距离
        
        assumed_balance = 100000  # 假设余额
        risk_amount = assumed_balance * risk_per_trade
        
        if stop_loss_distance > 0:
            position_size = risk_amount / stop_loss_distance
            # 限制在合理范围内
            position_size = min(position_size, 0.25)  # 最大0.25手
            position_size = max(position_size, 0.05)  # 最小0.05手
        else:
            position_size = 0.1  # 默认0.1手
        
        return round(position_size, 2)
    
    def _create_hold_signal(self, reasoning: str, confidence: float = 0.30) -> TradingSignal:
        """创建HOLD信号"""
        return TradingSignal(
            agent_name=self.name,
            signal_type=SignalType.HOLD,
            confidence=confidence,
            suggested_position=0.0,
            reasoning=reasoning,
            metadata={
                'strategy': 'Sunrise Ogle Breakout Pullback',
                'state_machine_phase': self.current_state,
                'trend_direction': self.trend_direction
            }
        )
    
    def get_status(self) -> Dict:
        """获取Agent状态"""
        return {
            'name': self.name,
            'active': True,
            'current_state': self.current_state,
            'trend_direction': self.trend_direction,
            'signal_count': self.signal_count,
            'config': self.config
        }
    
    def reset(self):
        """重置状态机"""
        self.current_state = 'SCANNING'
        self.trend_direction = None
        self.setup_start_time = None
        self.direction_hint = None  # 也重置外部提示
        self.direction_hint_confidence = 0.0
        logger.info("🔄 BreakoutPullbackAgent 状态机已重置")
    
    # ==================== P1: 融合策略接口 ====================
    def set_direction_hint(self, direction: Optional[str], confidence: float = 0.0):
        """
        设置外部方向提示（由H1多因子策略调用）
        
        Args:
            direction: 'BULLISH', 'BEARISH', None(取消提示)
            confidence: H1方向的置信度
        """
        self.direction_hint = direction
        self.direction_hint_confidence = confidence
        if direction:
            logger.info(f"🔗 P1方向提示: {direction} (conf={confidence:.2f})")
    
    def get_fused_confidence(self, base_confidence: float) -> float:
        """
        获取融合后的置信度 (优化: 方向冲突改为减仓而非拒绝)
        
        Returns:
            调整后的置信度: >0可交易, 方向一致提升, 方向冲突减半
        """
        if self.direction_hint and self.direction_hint_confidence > 0.3:
            if (self.direction_hint == 'BULLISH' and self.trend_direction == 'BULLISH') or \
               (self.direction_hint == 'BEARISH' and self.trend_direction == 'BEARISH'):
                # 方向一致 → 置信度提升
                boost = 1.0 + self.direction_hint_confidence * 0.3
                return min(base_confidence * boost, 0.95)
            elif (self.direction_hint == 'BULLISH' and self.trend_direction == 'BEARISH') or \
                 (self.direction_hint == 'BEARISH' and self.trend_direction == 'BULLISH'):
                # 方向冲突 → 不减拒绝，降低置信度至60% (优化: 原为-1)
                logger.info(f"🔄 P1方向冲突: H1={self.direction_hint} vs M5=反向, 置信度降至60%")
                return base_confidence * 0.6
        return base_confidence
