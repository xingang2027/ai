"""
市场状态识别系统 - 7种状态分类
AI黄金交易系统 v3.0.0
"""

import logging
import numpy as np
import pandas as pd
from enum import Enum
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class MarketRegime(Enum):
    """市场状态枚举"""
    STRONG_UPTREND = "strong_uptrend"           # 强势上涨
    WEAK_UPTREND = "weak_uptrend"             # 弱势上涨
    SIDEWAYS = "sideways"                     # 横盘整理
    WEAK_DOWNTREND = "weak_downtrend"         # 弱势下跌
    STRONG_DOWNTREND = "strong_downtrend"     # 强势下跌
    HIGH_VOLATILITY = "high_volatility"       # 高波动
    LOW_VOLATILITY = "low_volatility"         # 低波动


@dataclass
class MarketRegimeAnalysis:
    """市场状态分析结果"""
    regime: MarketRegime
    confidence: float
    trend_strength: float
    volatility: float
    momentum: float
    indicators: Dict
    summary: str


class MarketRegimeClassifier:
    """市场状态分类器"""

    def __init__(self):
        """初始化分类器"""
        self.regime_names = {
            MarketRegime.STRONG_UPTREND: "强势上涨",
            MarketRegime.WEAK_UPTREND: "弱势上涨",
            MarketRegime.SIDEWAYS: "横盘整理",
            MarketRegime.WEAK_DOWNTREND: "弱势下跌",
            MarketRegime.STRONG_DOWNTREND: "强势下跌",
            MarketRegime.HIGH_VOLATILITY: "高波动",
            MarketRegime.LOW_VOLATILITY: "低波动"
        }

        logger.info("✅ MarketRegimeClassifier 初始化完成")

    def classify(self, market_data: Dict) -> MarketRegimeAnalysis:
        """
        分类市场状态

        Args:
            market_data: 包含OHLCV数据的字典

        Returns:
            MarketRegimeAnalysis: 市场状态分析结果
        """
        try:
            # 提取数据
            close_prices = np.array(market_data.get('close', []))
            high_prices = np.array(market_data.get('high', []))
            low_prices = np.array(market_data.get('low', []))
            open_prices = np.array(market_data.get('open', []))
            volumes = np.array(market_data.get('volume', []))

            if len(close_prices) < 50:
                logger.warning("⚠️ 数据点不足，使用默认状态")
                return self._default_analysis()

            # 计算各种指标
            indicators = {}

            # 1. 趋势指标
            trend_strength = self._calculate_trend_strength(close_prices)
            indicators['trend_strength'] = trend_strength

            # 2. 波动率指标
            volatility = self._calculate_volatility(close_prices, high_prices, low_prices)
            indicators['volatility'] = volatility

            # 3. 动量指标
            momentum = self._calculate_momentum(close_prices)
            indicators['momentum'] = momentum

            # 4. ADX趋势强度
            adx = self._calculate_adx(close_prices, high_prices, low_prices)
            indicators['adx'] = adx

            # 5. 趋势方向
            trend_direction = self._calculate_trend_direction(close_prices)
            indicators['trend_direction'] = trend_direction

            # 6. 波动率分类
            volatility_level = self._classify_volatility_level(volatility, close_prices)
            indicators['volatility_level'] = volatility_level

            # 综合判断市场状态
            regime, confidence = self._determine_regime(
                trend_strength, volatility, momentum, adx, trend_direction, volatility_level
            )

            # 生成总结
            summary = self._generate_summary(regime, confidence, indicators)

            logger.info(f"📊 市场状态识别: {self.regime_names[regime]} (置信度: {confidence:.1%})")

            return MarketRegimeAnalysis(
                regime=regime,
                confidence=confidence,
                trend_strength=trend_strength,
                volatility=volatility,
                momentum=momentum,
                indicators=indicators,
                summary=summary
            )

        except Exception as e:
            logger.error(f"❌ 市场状态分类失败: {e}", exc_info=True)
            return self._default_analysis()

    def _calculate_trend_strength(self, prices: np.ndarray) -> float:
        """
        计算趋势强度 (0-1)

        基于:
        - EMA排列 (短期 > 长期 = 上涨趋势)
        - 价格与EMA的关系
        """
        try:
            # 计算EMA
            ema20 = self._ema(prices, 20)
            ema50 = self._ema(prices, 50)

            if len(ema20) < 2 or len(ema50) < 2:
                return 0.5

            # EMA排列评分
            ema_alignment = 0.5
            if ema20[-1] > ema50[-1] and ema20[-2] > ema50[-2]:
                ema_alignment = 0.8  # 上涨排列
            elif ema20[-1] < ema50[-1] and ema20[-2] < ema50[-2]:
                ema_alignment = 0.2  # 下跌排列

            # 价格与EMA关系
            price_above_ema = np.mean(prices[-10:] > ema20[-10:])

            # 综合评分
            trend_strength = ema_alignment * 0.6 + price_above_ema * 0.4

            return max(0.0, min(1.0, trend_strength))

        except Exception:
            return 0.5

    def _calculate_volatility(self, close: np.ndarray, high: np.ndarray, low: np.ndarray) -> float:
        """
        计算波动率 (0-1)

        基于ATR/价格
        """
        try:
            if len(close) < 15:
                return 0.5

            # 计算True Range
            tr1 = high - low
            tr2 = np.abs(high - np.roll(close, 1))
            tr3 = np.abs(low - np.roll(close, 1))

            true_range = np.maximum(tr1, np.maximum(tr2, tr3))
            atr = np.mean(true_range[-14:])

            # 波动率 = ATR / 价格
            current_price = close[-1]
            volatility_ratio = atr / current_price

            # 标准化到0-1 (假设波动率范围0.001-0.03)
            volatility = (volatility_ratio - 0.001) / (0.03 - 0.001)

            return max(0.0, min(1.0, volatility))

        except Exception:
            return 0.5

    def _calculate_momentum(self, prices: np.ndarray) -> float:
        """
        计算动量 (-1 to 1)

        基于MACD柱状图
        """
        try:
            if len(prices) < 35:
                return 0.0

            # 计算EMA
            ema12 = self._ema(prices, 12)
            ema26 = self._ema(prices, 26)

            macd = ema12 - ema26
            signal = self._ema(macd, 9)
            histogram = macd - signal

            # 动量 = 归一化的MACD柱状图
            momentum = np.mean(histogram[-10:]) / prices[-1]

            # 标准化到-1到1
            momentum = max(-1.0, min(1.0, momentum * 100))

            return momentum

        except Exception:
            return 0.0

    def _calculate_adx(self, close: np.ndarray, high: np.ndarray, low: np.ndarray) -> float:
        """
        计算ADX趋势强度指标 (0-100)

        ADX > 25 表示趋势较强
        ADX < 20 表示震荡市场
        """
        try:
            if len(close) < 28:
                return 25.0

            period = 14

            # 计算 +DM, -DM, TR
            tr1 = high - low
            tr2 = np.abs(high - np.roll(close, 1))
            tr3 = np.abs(low - np.roll(close, 1))
            tr = np.maximum(tr1, np.maximum(tr2, tr3))

            plus_dm = np.where(
                (high - np.roll(high, 1)) > (np.roll(low, 1) - low),
                np.maximum(high - np.roll(high, 1), 0),
                0
            )
            minus_dm = np.where(
                (np.roll(low, 1) - low) > (high - np.roll(high, 1)),
                np.maximum(np.roll(low, 1) - low, 0),
                0
            )

            # 平滑
            atr_smooth = np.mean(tr[-period:])
            plus_dm_smooth = np.mean(plus_dm[-period:])
            minus_dm_smooth = np.mean(minus_dm[-period:])

            # 计算DI
            plus_di = (plus_dm_smooth / atr_smooth) * 100 if atr_smooth > 0 else 0
            minus_di = (minus_dm_smooth / atr_smooth) * 100 if atr_smooth > 0 else 0

            # 计算DX
            di_sum = plus_di + minus_di
            dx = (abs(plus_di - minus_di) / di_sum * 100) if di_sum > 0 else 0

            # ADX是DX的平滑值
            adx = dx  # 简化版本

            # 归一化到0-1
            return max(0.0, min(1.0, adx / 50))

        except Exception:
            return 0.5

    def _calculate_trend_direction(self, prices: np.ndarray) -> float:
        """
        计算趋势方向 (-1 to 1)

        -1 = 强烈下跌
        0 = 中性
        1 = 强烈上涨
        """
        try:
            if len(prices) < 20:
                return 0.0

            # 计算最近N根K线的价格变化
            recent_change = (prices[-1] - prices[-20]) / prices[-20]

            # 转换为-1到1的范围
            # 假设变化范围是-5%到+5%
            trend_direction = recent_change / 0.05

            return max(-1.0, min(1.0, trend_direction))

        except Exception:
            return 0.0

    def _classify_volatility_level(self, volatility: float, prices: np.ndarray) -> str:
        """分类波动率水平"""
        if volatility > 0.7:
            return "high"
        elif volatility < 0.3:
            return "low"
        else:
            return "medium"

    def _determine_regime(
        self,
        trend_strength: float,
        volatility: float,
        momentum: float,
        adx: float,
        trend_direction: float,
        volatility_level: str
    ) -> Tuple[MarketRegime, float]:
        """
        综合判断市场状态

        🔧 修复: 波动率不再完全覆盖趋势状态，而是综合考虑

        判断逻辑:
        1. 先判断基础趋势状态（基于ADX和趋势方向）
        2. 然后根据波动率水平综合评估
        3. 极端波动率会覆盖趋势状态
        """
        try:
            # 🔧 修复: 极端波动率会覆盖趋势状态
            # 只有当趋势非常明确时才不会被波动率覆盖
            base_regime = None
            base_confidence = 0.5

            # 1. 首先判断趋势强度
            if adx > 0.5 and abs(trend_direction) > 0.3:
                # 强趋势
                if trend_direction > 0.3:
                    base_regime = MarketRegime.STRONG_UPTREND
                    base_confidence = adx * abs(trend_direction)
                else:
                    base_regime = MarketRegime.STRONG_DOWNTREND
                    base_confidence = adx * abs(trend_direction)
            elif adx > 0.35 and abs(trend_direction) > 0.1:
                # 中等趋势
                if trend_direction > 0.1:
                    base_regime = MarketRegime.WEAK_UPTREND
                    base_confidence = (adx + trend_strength) / 2
                else:
                    base_regime = MarketRegime.WEAK_DOWNTREND
                    base_confidence = (adx + abs(trend_direction)) / 2
            else:
                # 震荡市场
                base_regime = MarketRegime.SIDEWAYS
                base_confidence = 1.0 - adx

            # 2. 根据波动率调整
            # 🔧 修复: 高波动且趋势不强时，标记为高波动
            if volatility_level == "high":
                # 高波动环境下，只有强趋势才保持趋势判断
                if base_regime in [MarketRegime.STRONG_UPTREND, MarketRegime.STRONG_DOWNTREND]:
                    # 强趋势 + 高波动 = 调整置信度
                    confidence = base_confidence * 0.9  # 高波动削弱趋势置信度
                    logger.debug(f"   📊 高波动环境下的强趋势: {base_regime.value}, conf={confidence:.2f}")
                    return base_regime, max(0.3, confidence)
                else:
                    # 弱势趋势/震荡 + 高波动 = 高波动状态
                    confidence = volatility * 0.8
                    logger.debug(f"   📊 高波动环境: HIGH_VOLATILITY, conf={confidence:.2f}")
                    return MarketRegime.HIGH_VOLATILITY, max(0.4, confidence)

            elif volatility_level == "low":
                # 低波动环境下
                if base_regime == MarketRegime.SIDEWAYS:
                    # 震荡 + 低波动 = 低波动震荡
                    confidence = (1.0 - volatility) * 0.9
                    logger.debug(f"   📊 低波动震荡: LOW_VOLATILITY, conf={confidence:.2f}")
                    return MarketRegime.LOW_VOLATILITY, max(0.4, confidence)
                else:
                    # 有趋势 + 低波动 = 保持趋势但降低置信度
                    confidence = base_confidence * (1.0 - volatility) * 0.9
                    logger.debug(f"   📊 低波动趋势: {base_regime.value}, conf={confidence:.2f}")
                    return base_regime, max(0.3, confidence)

            # 3. 正常波动率环境
            confidence = base_confidence
            return base_regime, max(0.3, min(0.95, confidence))

        except Exception as e:
            logger.error(f"❌ 判断市场状态失败: {e}")
            return MarketRegime.SIDEWAYS, 0.5

    def _generate_summary(self, regime: MarketRegime, confidence: float, indicators: Dict) -> str:
        """生成市场状态总结"""
        regime_name = self.regime_names[regime]

        trend_strength = indicators.get('trend_strength', 0)
        adx = indicators.get('adx', 0)
        volatility_level = indicators.get('volatility_level', 'medium')

        summary_parts = [
            f"市场状态: {regime_name}",
            f"置信度: {confidence:.1%}",
            f"趋势强度: {trend_strength:.1%}",
            f"ADX指标: {adx:.1%}",
            f"波动率: {volatility_level}"
        ]

        return " | ".join(summary_parts)

    def _default_analysis(self) -> MarketRegimeAnalysis:
        """返回默认分析结果"""
        return MarketRegimeAnalysis(
            regime=MarketRegime.SIDEWAYS,
            confidence=0.5,
            trend_strength=0.5,
            volatility=0.5,
            momentum=0.0,
            indicators={},
            summary="默认状态 - 数据不足"
        )

    def _ema(self, prices: np.ndarray, period: int) -> np.ndarray:
        """计算指数移动平均"""
        if len(prices) < period:
            return prices

        ema = np.zeros_like(prices)
        ema[period - 1] = np.mean(prices[:period])

        multiplier = 2 / (period + 1)

        for i in range(period, len(prices)):
            ema[i] = (prices[i] - ema[i - 1]) * multiplier + ema[i - 1]

        return ema

    def get_recommended_strategy(self, regime: MarketRegime) -> str:
        """根据市场状态推荐策略"""
        strategy_map = {
            MarketRegime.STRONG_UPTREND: "trend_following",
            MarketRegime.WEAK_UPTREND: "momentum",
            MarketRegime.SIDEWAYS: "mean_reversion",
            MarketRegime.WEAK_DOWNTREND: "contrarian",
            MarketRegime.STRONG_DOWNTREND: "trend_following",
            MarketRegime.HIGH_VOLATILITY: "breakout",
            MarketRegime.LOW_VOLATILITY: "scalping"
        }

        return strategy_map.get(regime, "trend_following")

    def get_trading_hints(self, regime: MarketRegime, indicators: Dict) -> List[str]:
        """获取交易提示"""
        hints = []

        regime_name = self.regime_names[regime]

        # 基于状态的一般提示
        if regime == MarketRegime.STRONG_UPTREND:
            hints.append("顺势而为，回调时买入")
            hints.append("采用追踪止损保护利润")
        elif regime == MarketRegime.STRONG_DOWNTREND:
            hints.append("谨慎做空，顺势而为")
            hints.append("利用反弹机会建空仓")
        elif regime == MarketRegime.SIDEWAYS:
            hints.append("区间震荡，高抛低吸")
            hints.append("避免追涨杀跌")
        elif regime == MarketRegime.HIGH_VOLATILITY:
            hints.append("控制仓位，降低风险")
            hints.append("扩大止损范围")
        elif regime == MarketRegime.LOW_VOLATILITY:
            hints.append("缩小交易频率")
            hints.append("寻找突破机会")

        # 基于具体指标
        adx = indicators.get('adx', 0)
        if adx < 0.3:
            hints.append("趋势不明朗，减少交易")

        momentum = indicators.get('momentum', 0)
        if abs(momentum) > 0.5:
            hints.append("动量强劲，注意趋势可能的加速")

        return hints


# 全局分类器实例
market_regime_classifier = None


def get_market_regime_classifier() -> MarketRegimeClassifier:
    """获取市场状态分类器全局实例"""
    global market_regime_classifier

    if market_regime_classifier is None:
        market_regime_classifier = MarketRegimeClassifier()

    return market_regime_classifier
