"""
MT4 神龙通道指标 - Python 实现
用于 1M 周期趋势识别和杂音过滤

核心算法：
1. MHDMT_GRAY_BELT: 20周期加权高低点 + EMA(90)平滑
2. XMA: 自定义加权移动平均（N=25）
3. 趋势判断：基于多线位置关系
"""

import numpy as np
import pandas as pd
from typing import Dict, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class ShenlongChannel:
    """神龙通道指标"""
    
    def __init__(self, 
                 belt_period: int = 20,
                 belt_ema_period: int = 90,
                 xma_n: int = 25,
                 xma_n1: int = 25):
        """
        初始化神龙通道
        
        Args:
            belt_period: 带状线周期（默认20）
            belt_ema_period: 带状线EMA平滑周期（默认90）
            xma_n: XMA参数N（默认25）
            xma_n1: XMA参数N1（默认25）
        """
        self.belt_period = belt_period
        self.belt_ema_period = belt_ema_period
        self.xma_n = xma_n
        self.xma_n1 = xma_n1
    
    def _weighted_average(self, prices: np.ndarray, weights: np.ndarray) -> float:
        """计算加权平均"""
        return np.sum(prices * weights) / np.sum(weights)
    
    def _calculate_belt(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算 MHDMT_GRAY_BELT（灰色带状线）
        
        算法：
        1. 上轨 = 20周期加权最高价 / 210
        2. 下轨 = 20周期加权最低价 / 210
        3. EMA(90) 平滑
        """
        high = df['high'].values
        low = df['low'].values
        n = len(df)
        
        # 初始化数组
        belt_upper_raw = np.full(n, np.nan)
        belt_lower_raw = np.full(n, np.nan)
        
        # 计算加权高低点（20周期）
        weights = np.arange(20, 0, -1)  # [20, 19, 18, ..., 1]
        weight_sum = np.sum(weights)  # 210
        
        for i in range(19, n):  # 从索引19开始，需要20个数据点
            # 提取20个周期的数据
            high_slice = high[i-19:i+1]  # i-19 到 i 共20个点
            low_slice = low[i-19:i+1]
            
            # 加权平均
            belt_upper_raw[i] = np.sum(high_slice * weights) / weight_sum
            belt_lower_raw[i] = np.sum(low_slice * weights) / weight_sum
        
        # 调试：检查计算结果
        non_nan_count = np.sum(~np.isnan(belt_upper_raw))
        if non_nan_count == 0:
            import sys
            print(f"[DEBUG] belt_upper_raw 全部为 NaN! n={n}, high.shape={high.shape}", file=sys.stderr)
        
        # 转换为 Series 以便使用 EMA（保持原始索引）
        belt_upper_series = pd.Series(belt_upper_raw, index=df.index)
        belt_lower_series = pd.Series(belt_lower_raw, index=df.index)
        
        # EMA(90) 平滑
        df['belt_upper'] = belt_upper_series.ewm(span=self.belt_ema_period, adjust=False).mean()
        df['belt_lower'] = belt_lower_series.ewm(span=self.belt_ema_period, adjust=False).mean()
        
        # 计算带宽
        df['belt_width'] = df['belt_upper'] - df['belt_lower']
        
        return df
    
    def _xma(self, series: pd.Series, n: int, n1: int, mode: int) -> pd.Series:
        """
        计算 XMA（自定义加权移动平均）
        
        Args:
            series: 价格序列
            n: 周期参数
            n1: 周期参数1
            mode: 模式（2或3）
            
        Returns:
            XMA 结果
        """
        # 简化版 XMA 实现（使用加权移动平均近似）
        # 注意：完整的 XMA 包含未来函数修正，这里使用标准 WMA 替代
        
        weights = np.arange(1, n + 1)
        
        def weighted_ma(window):
            if len(window) < n:
                return np.nan
            return np.sum(window * weights[-len(window):]) / np.sum(weights[-len(window):])
        
        result = series.rolling(window=n, min_periods=n).apply(weighted_ma, raw=True)
        
        return result
    
    def _calculate_xma_lines(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算 XMA 线条
        
        根据 MT4 代码，需要计算多组 XMA
        """
        close = df['close']
        
        # XMA 25_25_3 (mode=3)
        df['xma_25_25_3_0'] = self._xma(close, self.xma_n, self.xma_n1, 3)
        df['xma_25_25_3_1'] = self._xma(df['xma_25_25_3_0'], self.xma_n, self.xma_n1, 3)
        
        # XMA 25_25_2 (mode=2)
        df['xma_25_25_2_0'] = self._xma(close, self.xma_n, self.xma_n1, 2)
        df['xma_25_25_2_1'] = self._xma(df['xma_25_25_2_0'], self.xma_n, self.xma_n1, 2)
        
        return df
    
    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算神龙通道完整指标
        
        Args:
            df: K线数据 DataFrame，必须包含 'open', 'high', 'low', 'close' 列
            
        Returns:
            添加了通道数据的 DataFrame
        """
        if len(df) < 100:
            logger.warning("数据不足，需要至少100根K线")
            return df
        
        df = df.copy()
        
        # Step 1: 计算带状线
        df = self._calculate_belt(df)
        
        # Step 2: 计算 XMA 线条
        df = self._calculate_xma_lines(df)
        
        # Step 3: 计算趋势状态
        df = self._determine_trend(df)
        
        # Step 4: 计算价格相对位置
        df = self._calculate_position(df)
        
        return df
    
    def _determine_trend(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        判断趋势状态（优化版）
        
        规则（多条件综合判断）：
        1. XMA 方向：中长期趋势
        2. 价格相对位置：短期动能
        3. 带宽变化：波动率确认
        """
        n = len(df)
        trend = np.full(n, 0)  # 0=横盘, 1=上升, -1=下降
        
        for i in range(100, n):  # 从第100根开始，确保有足够数据
            # 获取关键指标
            xma_curr = df['xma_25_25_3_1'].iloc[i]
            close = df['close'].iloc[i]
            belt_upper = df['belt_upper'].iloc[i]
            belt_lower = df['belt_lower'].iloc[i]
            
            # 检查是否有有效值
            if pd.isna(xma_curr) or pd.isna(belt_upper) or pd.isna(belt_lower):
                trend[i] = 0
                continue
            
            # 条件 1: XMA 方向（看过去 20 根K线）
            lookback = 20
            if i >= lookback:
                xma_prev = df['xma_25_25_3_1'].iloc[i-lookback]
                if pd.isna(xma_prev):
                    trend[i] = 0
                    continue
                
                # 修复：添加 epsilon 防止除零
                xma_change_pct = (xma_curr - xma_prev) / (abs(xma_prev) + 1e-10) * 100  # 百分比变化
            else:
                xma_change_pct = 0
            
            # 条件 2: 价格相对位置
            channel_range = belt_upper - belt_lower
            if channel_range > 0:
                price_position = (close - belt_lower) / channel_range  # 0-1之间
            else:
                price_position = 0.5
            
            # 条件 3: 带宽变化（看过去 10 根）
            bandwidth_lookback = 10
            if i >= bandwidth_lookback:
                prev_width = df['belt_width'].iloc[i-bandwidth_lookback]
                curr_width = df['belt_width'].iloc[i]
                if not pd.isna(prev_width) and prev_width > 0:
                    width_change_pct = (curr_width - prev_width) / (prev_width + 1e-10) * 100
                else:
                    width_change_pct = 0
            else:
                width_change_pct = 0
            
            # 综合判断逻辑
            bullish_score = 0  # 看涨得分
            bearish_score = 0  # 看跌得分
            
            # XMA 方向评分（降低阈值）
            if xma_change_pct > 0.03:  # 从 0.1 降低到 0.03
                bullish_score += 2
            elif xma_change_pct > 0.015:  # 从 0.05 降低到 0.015
                bullish_score += 1
            elif xma_change_pct < -0.03:
                bearish_score += 2
            elif xma_change_pct < -0.015:
                bearish_score += 1
            
            # 价格位置评分（添加边界检查）
            price_position = max(0, min(1, price_position))  # 限制在 0-1 之间
            if price_position > 0.7:  # 价格在上部 30%
                bullish_score += 1
            elif price_position < 0.3:  # 价格在下部 30%
                bearish_score += 1
            
            # 带宽扩张评分（波动率增加）
            if width_change_pct > 5:  # 带宽扩张超过 5%
                if bullish_score > bearish_score:
                    bullish_score += 1
                elif bearish_score > bullish_score:
                    bearish_score += 1
            
            # 最终判断
            if bullish_score >= 3:
                trend[i] = 1  # 上升趋势
            elif bearish_score >= 3:
                trend[i] = -1  # 下降趋势
            else:
                trend[i] = 0  # 横盘
        
        df['trend'] = trend
        
        return df
    
    def _calculate_position(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算价格在通道中的相对位置（0-1之间）
        
        0 = 在下轨
        0.5 = 在中轨
        1 = 在上轨
        """
        df['position'] = (df['close'] - df['belt_lower']) / \
                        (df['belt_upper'] - df['belt_lower'] + 1e-10)
        
        # 处理除零和异常值
        df['position'] = df['position'].clip(0, 1)
        df['position'] = df['position'].fillna(0.5)
        
        return df
    
    def generate_signal(self, df: pd.DataFrame) -> Dict:
        """
        生成交易信号
        
        Args:
            df: 包含通道数据的 DataFrame
            
        Returns:
            信号字典
        """
        if len(df) < 50:
            return {
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': '数据不足'
            }
        
        current = df.iloc[-1]
        previous = df.iloc[-2] if len(df) > 1 else current
        
        signal = 'HOLD'
        confidence = 0.0
        reason = ''
        
        # 获取关键指标
        trend = current['trend']
        position = current['position']
        belt_width = current['belt_width']
        
        prev_trend = previous['trend']
        prev_position = previous['position']
        
        # ===== 信号规则（优化版：降低触发阈值）=====
        
        # 规则 1: 趋势转上升 + 价格接近上轨 → 强烈看涨
        if trend == 1 and prev_trend <= 0 and current['close'] > current['belt_lower'] + (current['belt_upper'] - current['belt_lower']) * 0.8:
            signal = 'BUY'
            confidence = 0.85
            reason = f"趋势转上升 + 接近上轨 (带宽: {belt_width:.2f})"
        
        # 规则 2: 趋势转下降 + 价格接近下轨 → 强烈看跌
        elif trend == -1 and prev_trend >= 0 and current['close'] < current['belt_lower'] + (current['belt_upper'] - current['belt_lower']) * 0.2:
            signal = 'SELL'
            confidence = 0.85
            reason = f"趋势转下降 + 接近下轨 (带宽: {belt_width:.2f})"
        
        # 规则 3: 上升趋势中，价格从下方穿越中轨 → 看涨
        elif trend == 1 and prev_position < 0.5 and position >= 0.5:
            signal = 'BUY'
            confidence = 0.7
            reason = "上升趋势中穿越中轨向上"
        
        # 规则 4: 下降趋势中，价格从上方穿越中轨 → 看跌
        elif trend == -1 and prev_position > 0.5 and position <= 0.5:
            signal = 'SELL'
            confidence = 0.7
            reason = "下降趋势中穿越中轨向下"
        
        # 规则 5: 横盘震荡，价格在通道边缘 → 弱信号
        elif trend == 0:
            if position > 0.85:
                signal = 'BUY'
                confidence = 0.5
                reason = "横盘接近上轨（谨慎做多）"
            elif position < 0.15:
                signal = 'SELL'
                confidence = 0.5
                reason = "横盘接近下轨（谨慎做空）"
            else:
                signal = 'HOLD'
                confidence = 0.3
                reason = "横盘震荡，观望"
        
        # 规则 6: 趋势延续但无突破 → 中等信号
        elif trend == 1 and position > 0.7:
            signal = 'BUY'
            confidence = 0.65
            reason = "上升趋势延续"
        elif trend == -1 and position < 0.3:
            signal = 'SELL'
            confidence = 0.65
            reason = "下降趋势延续"
        
        return {
            'signal': signal,
            'confidence': confidence,
            'reason': reason,
            'trend': trend,
            'position': position,
            'belt_upper': current['belt_upper'],
            'belt_lower': current['belt_lower'],
            'belt_width': belt_width,
            'xma_value': current.get('xma_25_25_3_1', np.nan)
        }
    
    def get_trend_strength(self, df: pd.DataFrame, lookback: int = 10) -> float:
        """
        计算趋势强度
        
        Args:
            df: 包含通道数据的 DataFrame
            lookback: 回溯周期数
            
        Returns:
            趋势强度（0-1之间，越大越强）
        """
        if len(df) < lookback:
            return 0.0
        
        recent_trends = df['trend'].iloc[-lookback:]
        
        # 计算趋势一致性
        if recent_trends.mean() > 0:
            # 上升趋势
            strength = (recent_trends == 1).sum() / lookback
        elif recent_trends.mean() < 0:
            # 下降趋势
            strength = (recent_trends == -1).sum() / lookback
        else:
            # 横盘
            strength = 0.0
        
        return strength
