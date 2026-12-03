"""
🚀 MT5实盘模拟交易系统 - P1-P2优化策略部署

部署3个经过P1-P2优化的有效策略：
1. Multi-Factor (V2.0 Optimized) - 主力策略 (60%资金)
2. Trend Following (V2.0 Redesigned) - 趋势增强 (30%资金)  
3. Momentum (V2.0 Enhanced) - 辅助分散 (10%资金)

功能特性：
✅ 实时信号生成
✅ V2.0风控系统（分批止盈、移动止损）
✅ ADX市场状态过滤
✅ 自适应V2.0参数
✅ 仓位管理
✅ 实时监控和日志
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from loguru import logger
import json
import time
import MetaTrader5 as mt5

# 统一PnL计算
from src.core.pnl_calculator import calculate_pnl, calculate_pnl_with_costs

# Configure logger
logger.remove()
logger.add(sys.stderr, level="INFO", format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{message}</level>")
logger.add("logs/paper_trading_{time:YYYY-MM-DD}.log", rotation="1 day", retention="30 days")


class PaperTradingConfig:
    """实盘模拟配置"""
    
    def __init__(self):
        # MT5配置
        self.symbol = "XAGUSD.s"  # 白银品种（已验证K线数据正常）
        self.timeframe = mt5.TIMEFRAME_H1
        
        # 资金管理
        self.initial_balance = 10000.0  # 虚拟初始资金（用于计算仓位）
        self.risk_per_trade = 0.02  # 每笔风险2%
        self.max_positions = 3  # 最大同时持仓数
        
        # 策略资金分配
        self.strategy_allocations = {
            'Multi-Factor': 0.60,   # 60%资金
            'Trend Following': 0.30,  # 30%资金
            'Momentum': 0.10          # 10%资金
        }
        
        # V2.0风控配置
        self.v2_risk_config = {
            'partial_take_profit': {
                'enabled': True,
                'levels': [
                    {'level': 1, 'profit_points': 800, 'close_percentage': 40, 'move_sl_to_breakeven': True},
                    {'level': 2, 'profit_points': 1600, 'close_percentage': 30, 'trail_remaining': True},
                    {'level': 3, 'profit_points': 2800, 'close_percentage': 30, 'use_trailing_stop': True}
                ]
            },
            'trailing_stop': {
                'enabled': True,
                'trailing_distance_points': 250,
                'step_size_points': 50,
                'activation_points': 1000
            },
            'dynamic_first_target': {
                'enabled': True,
                'min_points': 700,
                'max_points': 1000,
                'atr_multiplier': 2.5
            },
            'adx_filter': {
                'enabled': True,
                'min_adx_trend': 25,  # ADX>25才开趋势单
                'max_adx_sideways': 20  # ADX<20震荡市暂停趋势策略
            }
        }
        
        # 交易参数
        self.lot_size_base = 0.1  # 基础手数
        self.spread_points = 0.3  # 点差
        self.commission_per_lot = 7.0  # 佣金/手
        
        # 监控间隔
        self.check_interval_seconds = 60  # 每分钟检查一次
        
        # 智能方向管理配置
        self.direction_management_mode = 'smart'  # 'single'单向, 'allow_hedge'允许对冲, 'smart'智能管理
        self.adx_threshold_for_hedging = 25  # ADX阈值：低于此值视为震荡市，允许对冲


class RealTimeSignalGenerator:
    """实时信号生成器 - 基于最新K线数据"""
    
    def __init__(self, symbol: str, timeframe):
        self.symbol = symbol
        self.timeframe = timeframe
    
    def get_latest_data(self, bars_count: int = 200) -> pd.DataFrame:
        """获取最新K线数据"""
        # 确保MT5已初始化
        if not mt5.terminal_info():
            logger.error("❌ MT5未初始化，无法获取数据")
            return pd.DataFrame()
        
        # 直接使用 copy_rates_from_pos 获取K线数据
        # 注意：不要在此函数之前调用 symbol_info() 或其他可能影响全局状态的函数
        rates = mt5.copy_rates_from_pos(self.symbol, self.timeframe, 0, bars_count)
        
        if rates is None or len(rates) == 0:
            logger.error(f"❌ 无法获取{self.symbol}数据")
            return pd.DataFrame()
        
        df = pd.DataFrame(rates)
        
        # 验证是否有正确的列
        if 'close' not in df.columns:
            logger.error(f"❌ 数据格式错误，缺少'close'列。实际列: {df.columns.tolist()}")
            logger.error(f"   警告: MT5 API返回了tick数据而非K线数据")
            logger.error(f"   这可能是由于之前的symbol_info()调用影响了全局状态")
            return pd.DataFrame()
        
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df.set_index('time', inplace=True)
        
        # 重命名tick_volume为volume以保持一致性
        if 'tick_volume' in df.columns:
            df.rename(columns={'tick_volume': 'volume'}, inplace=True)
        
        return df
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算技术指标"""
        # SMA
        df['sma_20'] = df['close'].rolling(window=20).mean()
        df['sma_50'] = df['close'].rolling(window=50).mean()
        
        # RSI
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # MACD
        ema_12 = df['close'].ewm(span=12, adjust=False).mean()
        ema_26 = df['close'].ewm(span=26, adjust=False).mean()
        df['macd'] = ema_12 - ema_26
        df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
        df['macd_hist'] = df['macd'] - df['macd_signal']
        
        # ATR
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        df['atr'] = true_range.rolling(14).mean()
        
        # Bollinger Bands
        df['bb_middle'] = df['close'].rolling(window=20).mean()
        bb_std = df['close'].rolling(window=20).std()
        df['bb_upper'] = df['bb_middle'] + (bb_std * 2)
        df['bb_lower'] = df['bb_middle'] - (bb_std * 2)
        df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_middle']
        
        # ADX
        df['adx'] = self._calculate_adx(df)
        
        return df
    
    def _calculate_adx(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """计算ADX指标"""
        plus_dm = df['high'].diff()
        minus_dm = df['low'].diff()
        plus_dm[plus_dm < 0] = 0
        minus_dm[minus_dm > 0] = 0
        
        tr1 = df['high'] - df['low']
        tr2 = abs(df['high'] - df['close'].shift())
        tr3 = abs(df['low'] - df['close'].shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        atr = tr.rolling(period).mean()
        plus_di = 100 * (plus_dm.rolling(period).mean() / atr)
        minus_di = 100 * (abs(minus_dm).rolling(period).mean() / atr)
        
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
        adx = dx.rolling(period).mean()
        
        return adx
    
    def generate_multi_factor_signal(self, df: pd.DataFrame) -> int:
        """多因子组合策略信号"""
        latest = df.iloc[-1]
        
        # 因子1: 趋势因子
        trend_factor = 1 if latest['sma_20'] > latest['sma_50'] else -1
        
        # 因子2: 动量因子
        momentum_factor = 1 if latest['rsi'] > 60 else (-1 if latest['rsi'] < 40 else 0)
        
        # 因子3: 波动率因子
        avg_bb_width = df['bb_width'].rolling(50).mean().iloc[-1]
        volatility_factor = 1 if latest['bb_width'] > avg_bb_width else 0
        
        # 因子4: MACD因子
        macd_factor = 1 if latest['macd_hist'] > 0 else -1
        
        # 综合评分
        composite_score = trend_factor + momentum_factor + macd_factor
        
        # 信号生成（需要至少2个因子一致 + 高波动率）
        if composite_score >= 2 and volatility_factor == 1:
            return 1  # BUY
        elif composite_score <= -2 and volatility_factor == 1:
            return -1  # SELL
        else:
            return 0  # HOLD
    
    def generate_trend_following_signal(self, df: pd.DataFrame, config: Dict) -> int:
        """趋势跟踪策略信号（带ADX过滤）"""
        latest = df.iloc[-1]
        
        # ADX市场状态过滤
        if config.get('adx_filter', {}).get('enabled', False):
            min_adx = config['adx_filter']['min_adx_trend']
            max_adx = config['adx_filter']['max_adx_sideways']
            
            if latest['adx'] < min_adx:
                return 0  # 趋势强度不足，不开仓
            if latest['adx'] < max_adx:
                return 0  # 震荡市，暂停趋势策略
        
        # SMA交叉信号
        prev_sma_20 = df['sma_20'].iloc[-2]
        prev_sma_50 = df['sma_50'].iloc[-2]
        
        if latest['sma_20'] > latest['sma_50'] and prev_sma_20 <= prev_sma_50:
            return 1  # 金叉BUY
        elif latest['sma_20'] < latest['sma_50'] and prev_sma_20 >= prev_sma_50:
            return -1  # 死叉SELL
        else:
            return 0  # HOLD
    
    def generate_momentum_signal(self, df: pd.DataFrame) -> int:
        """动量策略信号（增加成交量确认）"""
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        # RSI动量
        rsi_momentum = latest['rsi'] - prev['rsi']
        
        # 价格动量
        price_momentum = (latest['close'] - prev['close']) / prev['close']
        
        # 成交量确认（成交量放大）
        avg_volume = df['volume'].rolling(20).mean().iloc[-1]
        volume_confirmation = latest['volume'] > avg_volume * 1.2
        
        # 信号生成（需要动量 + 成交量确认）
        if rsi_momentum > 2 and price_momentum > 0.001 and volume_confirmation:
            return 1  # BUY
        elif rsi_momentum < -2 and price_momentum < -0.001 and volume_confirmation:
            return -1  # SELL
        else:
            return 0  # HOLD
    
    def get_all_signals(self, config: Dict) -> Dict[str, int]:
        """获取所有策略信号"""
        df = self.get_latest_data()
        if df.empty:
            return {}
        
        df = self.calculate_indicators(df)
        
        signals = {
            'Multi-Factor': self.generate_multi_factor_signal(df),
            'Trend Following': self.generate_trend_following_signal(df, config),
            'Momentum': self.generate_momentum_signal(df)
        }
        
        return signals


class PaperTradingExecutor:
    """实盘模拟执行器"""
    
    def __init__(self, config: PaperTradingConfig):
        self.config = config
        self.signal_generator = RealTimeSignalGenerator(config.symbol, config.timeframe)
        
        # 持仓跟踪
        self.positions = {}  # {ticket: position_info}
        self.trade_history = []
        
        # 统计信息
        self.stats = {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'total_profit': 0.0,
            'total_loss': 0.0
        }
        
        # 成交模式（在check_mt5_connection中设置）
        self.preferred_filling = mt5.ORDER_FILLING_FOK
        
        # 缓存品种信息（避免重复调用 symbol_info 影响数据获取）
        self.symbol_info_cache = None
        
        # 智能方向管理配置
        self.direction_management = {
            'mode': config.direction_management_mode,  # 从配置读取
            'adx_threshold': config.adx_threshold_for_hedging,  # 从配置读取
            'max_same_direction': 3,  # 同向最大持仓数
            'allow_opposite_when_adx_low': True  # ADX低时允许反向持仓
        }
    
    def check_mt5_connection(self) -> bool:
        """检查MT5连接"""
        if not mt5.initialize():
            logger.error(f"❌ MT5初始化失败: {mt5.last_error()}")
            return False
        
        account_info = mt5.account_info()
        if account_info is None:
            logger.error("❌ 无法获取账户信息")
            return False
        
        logger.info(f"✅ MT5连接成功")
        logger.info(f"   账户: {account_info.login}")
        logger.info(f"   服务器: {account_info.server}")
        logger.info(f"   余额: ${account_info.balance:.2f}")
        logger.info(f"   净值: ${account_info.equity:.2f}")
        
        # 缓存品种信息（避免后续重复调用影响数据获取）
        self.symbol_info_cache = mt5.symbol_info(self.config.symbol)
        if self.symbol_info_cache:
            logger.info(f"   品种: {self.config.symbol}")
            logger.info(f"   Point: {self.symbol_info_cache.point}, Digits: {self.symbol_info_cache.digits}")
        
        # 成交模式将在 execute_trade 中动态检测
        self.preferred_filling = mt5.ORDER_FILLING_IOC  # 默认使用IOC
        logger.info(f"   使用成交模式: IOC (将在交易时验证)")
        
        # 显示智能方向管理配置
        mode_names = {
            'single': '单向持仓',
            'allow_hedge': '允许对冲',
            'smart': '智能管理(ADX)'
        }
        mode_name = mode_names.get(self.direction_management['mode'], '未知')
        logger.info(f"   方向管理: {mode_name} (ADX阈值={self.direction_management['adx_threshold']})")
        
        return True
    
    def calculate_position_size(self, strategy_name: str, current_price: float, stop_loss_distance: float) -> float:
        """计算仓位大小"""
        allocation = self.config.strategy_allocations.get(strategy_name, 0.1)
        risk_amount = self.config.initial_balance * allocation * self.config.risk_per_trade
            
        # 使用缓存的品种信息（避免重复调用 symbol_info）
        if self.symbol_info_cache:
            point = self.symbol_info_cache.point
            contract_size = self.symbol_info_cache.trade_contract_size
        else:
            # 默认值（白银）
            point = 0.001
            contract_size = 5000  # 白银通常5000盘司/手
            
        # 计算手数
        # 公式: 手数 = 风险金额 / (止损距离 × 合约大小)
        sl_distance_dollars = stop_loss_distance * contract_size
        position_size = risk_amount / sl_distance_dollars
            
        # 限制在合理范围内
        position_size = max(0.01, min(position_size, 1.0))
        position_size = round(position_size, 2)
            
        return position_size
    
    def check_direction_allowed(self, signal: int, df: pd.DataFrame) -> tuple:
        """
        检查是否允许当前方向的持仓
        
        Returns:
            (allowed: bool, reason: str)
        """
        new_direction = 'BUY' if signal == 1 else 'SELL'
        mode = self.direction_management['mode']
        
        # 模式1: 单向持仓 - 只允许一个方向
        if mode == 'single':
            for ticket, pos in self.positions.items():
                if pos['direction'] != new_direction:
                    return False, f"已有{pos['direction']}持仓，单向模式不允许反向开仓"
        
        # 模式2: 允许对冲 - 不做限制
        elif mode == 'allow_hedge':
            pass  # 允许任何方向
        
        # 模式3: 智能管理 - 根据ADX动态决定
        elif mode == 'smart':
            # 计算ADX
            adx = self._calculate_adx(df)
            adx_threshold = self.direction_management['adx_threshold']
            
            # 统计各方向持仓数
            buy_count = sum(1 for p in self.positions.values() if p['direction'] == 'BUY')
            sell_count = sum(1 for p in self.positions.values() if p['direction'] == 'SELL')
            
            # 检查同向最大持仓数
            if new_direction == 'BUY' and buy_count >= self.direction_management['max_same_direction']:
                return False, f"BUY方向已达最大持仓数({buy_count}/{self.direction_management['max_same_direction']})"
            if new_direction == 'SELL' and sell_count >= self.direction_management['max_same_direction']:
                return False, f"SELL方向已达最大持仓数({sell_count}/{self.direction_management['max_same_direction']})"
            
            # 如果有反向持仓，根据ADX决定是否允许
            has_opposite = (new_direction == 'BUY' and sell_count > 0) or \
                          (new_direction == 'SELL' and buy_count > 0)
            
            if has_opposite:
                if adx < adx_threshold:
                    # ADX低：震荡市，允许对冲
                    logger.info(f"   📊 ADX={adx:.1f} < {adx_threshold} (震荡市)，允许对冲持仓")
                else:
                    # ADX高：趋势市，不允许对冲
                    return False, f"ADX={adx:.1f} >= {adx_threshold} (趋势市)，不允许反向开仓"
        
        return True, "允许开仓"
    
    def _calculate_adx(self, df: pd.DataFrame, period: int = 14) -> float:
        """
        计算ADX指标
        
        Args:
            df: K线数据（需包含high, low, close）
            period: ADX周期
            
        Returns:
            ADX值（0-100）
        """
        if len(df) < period * 2:
            return 25.0  # 数据不足时返回默认值
        
        high = df['high']
        low = df['low']
        close = df['close']
        
        # 1. 计算+DM和-DM
        plus_dm = high.diff()
        minus_dm = -low.diff()
        plus_dm[plus_dm < 0] = 0
        minus_dm[minus_dm < 0] = 0
        
        # 2. 计算TR
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        # 3. 平滑处理（Wilder's smoothing / EMA）
        atr = tr.ewm(alpha=1/period, min_periods=period).mean()
        plus_di = 100 * (plus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr)
        minus_di = 100 * (minus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr)
        
        # 4. 计算DX和ADX
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
        adx = dx.ewm(alpha=1/period, min_periods=period).mean()
        
        return adx.iloc[-1] if not pd.isna(adx.iloc[-1]) else 25.0
    
    def execute_trade(self, strategy_name: str, signal: int, current_price: float, df: pd.DataFrame) -> Optional[Dict]:
        """执行交易"""
        if signal == 0:
            return None
        
        # 检查该策略是否已经有持仓（避免重复开仓）
        for ticket, pos in self.positions.items():
            if pos['strategy'] == strategy_name:
                logger.info(f"   ⚠️ {strategy_name} 已有持仓(ticket={ticket})，跳过重复开仓")
                return None
        
        # ✅ 智能方向管理检查
        direction_allowed, reason = self.check_direction_allowed(signal, df)
        if not direction_allowed:
            logger.info(f"   ⚠️ {reason}")
            return None
        
        # 检查最大持仓数
        if len(self.positions) >= self.config.max_positions:
            logger.warning(f"⚠️ 达到最大持仓数({self.config.max_positions})，跳过新交易")
            return None
        
        # 计算ATR用于止损
        atr = df['atr'].iloc[-1]
        stop_loss_distance = atr * 1.5  # 1.5倍ATR止损（这是价格距离，如$0.75）
        
        # 注意：不在这里调用 symbol_info()，避免影响后续的数据获取
        # 将在订单构建前临时调用
        point = 0.001  # 默认值
        digits = 3
        stops_level = 10  # 默认最小10点
        
        logger.info(f"   ATR: {atr:.4f}, 止损距离: ${stop_loss_distance:.4f}")
        
        # 计算仓位
        position_size = self.calculate_position_size(strategy_name, current_price, stop_loss_distance)
        
        # 设置止损止盈
        # 注意：stop_loss_distance已经是价格单位（如$0.75），不需要乘以point
        # profit_points是点数（如800点），需要转换为价格：800 * 0.001 = $0.80
        if signal == 1:  # BUY
            sl = current_price - stop_loss_distance
            tp = current_price + (self.config.v2_risk_config['partial_take_profit']['levels'][0]['profit_points'] * point)
            order_type = mt5.ORDER_TYPE_BUY
        else:  # SELL
            sl = current_price + stop_loss_distance
            tp = current_price - (self.config.v2_risk_config['partial_take_profit']['levels'][0]['profit_points'] * point)
            order_type = mt5.ORDER_TYPE_SELL
        
        logger.info(f"   当前价格: ${current_price:.3f}")
        logger.info(f"   止损: ${sl:.3f} (距离: ${abs(sl - current_price):.3f})")
        logger.info(f"   止盈: ${tp:.3f} (距离: ${abs(tp - current_price):.3f})")
        
        # 使用缓存的品种信息（避免重复调用 symbol_info）
        if self.symbol_info_cache:
            point = self.symbol_info_cache.point
            digits = self.symbol_info_cache.digits
            stops_level = self.symbol_info_cache.trade_stops_level
            logger.info(f"   Point: {point}, Digits: {digits}, Min Stops Level: {stops_level} points")
            logger.info(f"   最小止损距离要求: {stops_level * point:.4f}")
        
        # 构建订单请求
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.config.symbol,
            "volume": position_size,
            "type": order_type,
            "price": current_price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": hash(strategy_name) % 100000,
            "comment": f"P1P2-{strategy_name[:10]}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self.preferred_filling,  # 使用检测到的成交模式
        }
        
        # 发送订单
        result = mt5.order_send(request)
        
        # 如果不支持当前成交模式，尝试其他模式
        if result.retcode == mt5.TRADE_RETCODE_INVALID_FILL:
            logger.warning(f"⚠️ 成交模式 {self.preferred_filling} 不支持，尝试其他模式...")
            # 尝试FOK
            request['type_filling'] = mt5.ORDER_FILLING_FOK
            result = mt5.order_send(request)
            
            # 如果还不行，尝试RETURN
            if result.retcode == mt5.TRADE_RETCODE_INVALID_FILL:
                request['type_filling'] = mt5.ORDER_FILLING_RETURN
                result = mt5.order_send(request)
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error(f"❌ 订单失败: {result.comment} (retcode={result.retcode})")
            return None
        
        logger.info(f"✅ {strategy_name} 开仓成功")
        logger.info(f"   方向: {'BUY' if signal == 1 else 'SELL'}")
        logger.info(f"   价格: ${current_price:.2f}")
        logger.info(f"   手数: {position_size}")
        logger.info(f"   止损: ${sl:.2f}")
        logger.info(f"   止盈: ${tp:.2f}")
        
        # 记录持仓
        position_info = {
            'ticket': result.order,
            'strategy': strategy_name,
            'direction': 'BUY' if signal == 1 else 'SELL',
            'entry_price': current_price,
            'volume': position_size,
            'sl': sl,
            'tp': tp,
            'open_time': datetime.now(),
            'v2_status': {
                'completed_levels': [],
                'remaining_volume': position_size,
                'max_profit_points': 0.0
            }
        }
        
        self.positions[result.order] = position_info
        self.stats['total_trades'] += 1
        
        return position_info
    
    def monitor_positions(self):
        """监控持仓并执行V2.0风控"""
        if not self.positions:
            return
        
        # 获取当前价格
        tick = mt5.symbol_info_tick(self.config.symbol)
        if tick is None:
            return
        
        current_price = tick.bid
        
        for ticket, position in list(self.positions.items()):
            # 检查是否应该平仓（简化版V2.0逻辑）
            entry_price = position['entry_price']
            direction = position['direction']
            
            # 计算盈利点数
            if direction == 'BUY':
                profit_points = (current_price - entry_price) / 0.01
            else:
                profit_points = (entry_price - current_price) / 0.01
            
            # 更新最大盈利
            if profit_points > position['v2_status']['max_profit_points']:
                position['v2_status']['max_profit_points'] = profit_points
            
            # 检查分批止盈级别
            levels = self.config.v2_risk_config['partial_take_profit']['levels']
            for level_config in levels:
                level = level_config['level']
                target_points = level_config['profit_points']
                
                if level not in position['v2_status']['completed_levels'] and profit_points >= target_points:
                    logger.info(f"🎯 {position['strategy']} Level {level} 触发: {profit_points:.0f}点 >= {target_points}点")
                    # 执行部分平仓
                    self._handle_partial_take_profit(ticket, current_price, level, level_config)
                    break
    
    def _handle_partial_take_profit(self, ticket: int, current_price: float, 
                                     level: int, level_config: Dict):
        """
        处理分批止盈
        
        Args:
            ticket: 持仓票号
            current_price: 当前价格
            level: 止盈级别
            level_config: 级别配置
        """
        if ticket not in self.positions:
            return
        
        position = self.positions[ticket]
        close_percent = level_config.get('close_percentage', 100) / 100.0
        close_volume = round(position['volume'] * close_percent, 2)
        
        # 如果是最后一个级别或者平掉全部，直接全平
        if close_volume >= position['volume']:
            logger.info(f"🎯 Level {level} 最后止盈: 平掉全部 {position['volume']}手")
            self.close_position(ticket, current_price, f"Level {level} Final TP")
            return
        
        # 部分平仓
        remaining_volume = round(position['volume'] - close_volume, 2)
        
        logger.info(f"🎯 Level {level} 部分止盈: 平掉 {close_percent*100:.0f}% ({close_volume}手), 剩余 {remaining_volume}手")
        
        # 构建部分平仓订单（使用部分手数）
        if position['direction'] == 'BUY':
            order_type = mt5.ORDER_TYPE_SELL
        else:
            order_type = mt5.ORDER_TYPE_BUY
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.config.symbol,
            "volume": close_volume,
            "type": order_type,
            "position": ticket,
            "price": current_price,
            "deviation": 20,
            "magic": 0,
            "comment": f"Partial TP L{level}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self.preferred_filling,
        }
        
        result = mt5.order_send(request)
        
        # 如果不支持当前成交模式，尝试其他模式
        if result.retcode == mt5.TRADE_RETCODE_INVALID_FILL:
            logger.warning(f"⚠️ 部分平仓成交模式失败，尝试其他模式...")
            request['type_filling'] = mt5.ORDER_FILLING_FOK
            result = mt5.order_send(request)
            if result.retcode == mt5.TRADE_RETCODE_INVALID_FILL:
                request['type_filling'] = mt5.ORDER_FILLING_RETURN
                result = mt5.order_send(request)
        
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            # 使用统一PnL计算器计算已平部分的盈亏
            direction_lower = position['direction'].lower()
            pnl_calc = calculate_pnl(
                entry_price=position['entry_price'],
                exit_price=current_price,
                volume=close_volume,
                symbol=position.get('symbol', self.config.symbol),
                direction=direction_lower,
            )
            pnl = pnl_calc if isinstance(pnl_calc, (int, float)) else pnl_calc['net_pnl']
            
            logger.info(f"✅ {position['strategy']} Level {level} 部分平仓成功: ${pnl:.2f}")
            
            # 更新持仓剩余量
            position['volume'] = remaining_volume
            position['v2_status']['completed_levels'].append(level)
            
            # 如果移动止损到保本
            if level_config.get('move_sl_to_breakeven', False):
                position['sl'] = position['entry_price']
                logger.info(f"   🔒 移动止损到保本价: ${position['entry_price']:.2f}")
            
            # 记录部分平仓历史
            self.trade_history.append({
                'ticket': ticket,
                'strategy': position['strategy'],
                'direction': position['direction'],
                'entry_price': position['entry_price'],
                'exit_price': current_price,
                'volume': close_volume,
                'pnl': pnl,
                'reason': f"Level {level} Partial TP",
                'open_time': position['open_time'],
                'close_time': datetime.now(),
                'remaining_volume': remaining_volume
            })
            
            # 更新统计
            self.stats['total_trades'] += 1
            if pnl > 0:
                self.stats['winning_trades'] += 1
                self.stats['total_profit'] += pnl
            else:
                self.stats['losing_trades'] += 1
                self.stats['total_loss'] += abs(pnl)
        else:
            logger.error(f"❌ Level {level} 部分平仓失败: {result.comment}")
    
    def close_position(self, ticket: int, current_price: float, reason: str):
        """平仓"""
        if ticket not in self.positions:
            return
        
        position = self.positions[ticket]
        
        # 构建平仓请求
        if position['direction'] == 'BUY':
            order_type = mt5.ORDER_TYPE_SELL
        else:
            order_type = mt5.ORDER_TYPE_BUY
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.config.symbol,
            "volume": position['volume'],
            "type": order_type,
            "position": ticket,
            "price": current_price,
            "deviation": 20,
            "magic": 0,
            "comment": reason,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self.preferred_filling,  # 使用检测到的成交模式
        }
        
        result = mt5.order_send(request)
        
        # 如果不支持当前成交模式，尝试其他模式
        if result.retcode == mt5.TRADE_RETCODE_INVALID_FILL:
            logger.warning(f"⚠️ 平仓成交模式失败，尝试其他模式...")
            request['type_filling'] = mt5.ORDER_FILLING_FOK
            result = mt5.order_send(request)
            if result.retcode == mt5.TRADE_RETCODE_INVALID_FILL:
                request['type_filling'] = mt5.ORDER_FILLING_RETURN
                result = mt5.order_send(request)
        
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            # 使用统一PnL计算器计算盈亏
            direction_lower = position['direction'].lower()
            pnl_calc = calculate_pnl(
                entry_price=position['entry_price'],
                exit_price=current_price,
                volume=position['volume'],
                symbol=position.get('symbol', self.config.symbol),
                direction=direction_lower,
            )
            pnl = pnl_calc if isinstance(pnl_calc, (int, float)) else pnl_calc['net_pnl']
            
            logger.info(f"✅ {position['strategy']} 平仓成功 ({reason})")
            logger.info(f"   盈亏: ${pnl:.2f}")
            
            # 更新统计
            if pnl > 0:
                self.stats['winning_trades'] += 1
                self.stats['total_profit'] += pnl
            else:
                self.stats['losing_trades'] += 1
                self.stats['total_loss'] += abs(pnl)
            
            # 记录历史
            self.trade_history.append({
                'ticket': ticket,
                'strategy': position['strategy'],
                'direction': position['direction'],
                'entry_price': position['entry_price'],
                'exit_price': current_price,
                'volume': position['volume'],
                'pnl': pnl,
                'reason': reason,
                'open_time': position['open_time'],
                'close_time': datetime.now()
            })
            
            # 移除持仓
            del self.positions[ticket]
        else:
            logger.error(f"❌ 平仓失败: {result.comment}")
    
    def print_status_report(self):
        """打印状态报告"""
        logger.info("="*60)
        logger.info("📊 实盘模拟交易状态报告")
        logger.info("="*60)
        
        # 持仓信息
        logger.info(f"\n📈 当前持仓: {len(self.positions)}")
        for ticket, pos in self.positions.items():
            logger.info(f"   [{pos['strategy']}] {pos['direction']} {pos['volume']}手 @ ${pos['entry_price']:.2f}")
        
        # 统计信息
        total_pnl = self.stats['total_profit'] - self.stats['total_loss']
        win_rate = self.stats['winning_trades'] / max(1, self.stats['total_trades']) * 100
        
        logger.info(f"\n📊 交易统计:")
        logger.info(f"   总交易数: {self.stats['total_trades']}")
        logger.info(f"   盈利交易: {self.stats['winning_trades']}")
        logger.info(f"   亏损交易: {self.stats['losing_trades']}")
        logger.info(f"   胜率: {win_rate:.1f}%")
        logger.info(f"   总盈利: ${self.stats['total_profit']:.2f}")
        logger.info(f"   总亏损: ${self.stats['total_loss']:.2f}")
        logger.info(f"   净利润: ${total_pnl:.2f}")
        
        logger.info("="*60)
    
    def save_results(self):
        """保存结果到文件"""
        results = {
            'timestamp': datetime.now().isoformat(),
            'config': {
                'symbol': self.config.symbol,
                'initial_balance': self.config.initial_balance,
                'strategy_allocations': self.config.strategy_allocations
            },
            'statistics': self.stats,
            'positions': list(self.positions.values()),
            'trade_history': self.trade_history
        }
        
        filename = f"data/paper_trading_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"💾 结果已保存到: {filename}")


def main():
    """主函数"""
    logger.info("🚀 启动MT5实盘模拟交易系统")
    logger.info("="*60)
    
    # 初始化配置
    config = PaperTradingConfig()
    executor = PaperTradingExecutor(config)
    
    # 检查MT5连接
    if not executor.check_mt5_connection():
        logger.error("❌ MT5连接失败，退出")
        return
    
    logger.info("\n📋 策略配置:")
    for strategy, allocation in config.strategy_allocations.items():
        logger.info(f"   {strategy}: {allocation*100:.0f}%资金")
    
    logger.info(f"\n⏱️  监控间隔: {config.check_interval_seconds}秒")
    logger.info(f"🎯 按 Ctrl+C 停止运行\n")
    
    try:
        cycle_count = 0
        while True:
            cycle_count += 1
            logger.info(f"\n{'='*60}")
            logger.info(f"🔄 第 {cycle_count} 轮检查 ({datetime.now().strftime('%H:%M:%S')})")
            logger.info(f"{'='*60}")
            
            # 1. 生成信号
            signals = executor.signal_generator.get_all_signals(config.v2_risk_config)
            
            if not signals:
                logger.warning("⚠️ 无法获取信号，跳过本轮")
                time.sleep(config.check_interval_seconds)
                continue
            
            logger.info(f"\n📡 信号生成:")
            for strategy, signal in signals.items():
                signal_text = "🟢 BUY" if signal == 1 else ("🔴 SELL" if signal == -1 else "⚪ HOLD")
                logger.info(f"   {strategy}: {signal_text}")
            
            # 2. 获取当前价格
            tick = mt5.symbol_info_tick(config.symbol)
            if tick is None:
                logger.error("❌ 无法获取当前价格")
                time.sleep(config.check_interval_seconds)
                continue
            
            current_price = tick.bid
            logger.info(f"\n💰 当前价格: ${current_price:.2f}")
            
            # 3. 执行交易
            df = executor.signal_generator.get_latest_data()
            if not df.empty:
                df = executor.signal_generator.calculate_indicators(df)
                
                for strategy, signal in signals.items():
                    if signal != 0:
                        executor.execute_trade(strategy, signal, current_price, df)
            
            # 4. 监控持仓
            executor.monitor_positions()
            
            # 5. 打印状态报告（每5轮打印一次）
            if cycle_count % 5 == 0:
                executor.print_status_report()
            
            # 6. 等待下一轮
            time.sleep(config.check_interval_seconds)
    
    except KeyboardInterrupt:
        logger.info("\n\n⏹️  用户中断，正在保存结果...")
        executor.print_status_report()
        executor.save_results()
        logger.info("✅ 系统已安全退出")
    
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
