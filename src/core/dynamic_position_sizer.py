"""
动态仓位管理系统
根据置信度、市场状态和风险参数动态调整交易仓位
AI黄金交易系统 v3.0.0
"""

import logging
from typing import Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import numpy as np

logger = logging.getLogger(__name__)


class PositionSizeMethod(Enum):
    """仓位计算方法"""
    FIXED = "fixed"                           # 固定仓位
    KELLY = "kelly"                          # Kelly公式
    FIXED_RISK = "fixed_risk"                # 固定风险比例
    CONFIDENCE_ADJUSTED = "confidence"      # 置信度调整
    VOLATILITY_ADJUSTED = "volatility"      # 波动率调整
    ADAPTIVE = "adaptive"                   # 自适应综合


@dataclass
class PositionSizeConfig:
    """仓位配置"""
    method: PositionSizeMethod = PositionSizeMethod.ADAPTIVE
    base_lot_size: float = 0.01             # 基础仓位
    max_lot_size: float = 0.1              # 最大仓位
    min_lot_size: float = 0.01              # 最小仓位
    max_risk_per_trade: float = 0.02        # 单笔最大风险 (2%)
    max_daily_risk: float = 0.05             # 每日最大风险 (5%)


@dataclass
class PositionSizeResult:
    """仓位计算结果"""
    lot_size: float
    risk_amount: float
    risk_percentage: float
    adjustment_factors: Dict
    final_confidence: float
    reason: str


class DynamicPositionSizer:
    """动态仓位管理器"""

    def __init__(self, config: Optional[PositionSizeConfig] = None):
        """
        初始化仓位管理器

        Args:
            config: 仓位配置
        """
        self.config = config or PositionSizeConfig()
        self.daily_trades = 0
        self.daily_risk_used = 0.0
        self.last_reset_date = None

        logger.info(f"✅ DynamicPositionSizer 初始化完成, 方法: {self.config.method.value}")

    def calculate_position_size(
        self,
        confidence: float,
        market_data: Dict,
        entry_price: float,
        stop_loss: float,
        account_balance: float,
        market_regime: str = None,
        signal_strength: float = 1.0
    ) -> PositionSizeResult:
        """
        计算最优仓位大小

        Args:
            confidence: 信号置信度 (0-1)
            market_data: 市场数据
            entry_price: 入场价格
            stop_loss: 止损价格
            account_balance: 账户余额
            market_regime: 市场状态
            signal_strength: 信号强度 (0-1)

        Returns:
            PositionSizeResult: 仓位计算结果
        """
        try:
            # 1. 计算基础风险
            risk_per_pip = abs(stop_loss - entry_price)
            risk_amount = risk_per_pip * self.config.base_lot_size * 100  # XAUUSD每手100盎司

            if risk_amount <= 0:
                logger.warning("⚠️ 风险计算失败，使用默认仓位")
                return self._default_result()

            # 2. 计算风险比例
            risk_percentage = risk_amount / account_balance

            # 3. 应用多重调整因子
            adjustment_factors = {}

            # 因子1: 置信度调整
            confidence_factor = self._calculate_confidence_factor(confidence)
            adjustment_factors['confidence'] = confidence_factor

            # 因子2: 市场状态调整
            regime_factor = self._calculate_regime_factor(market_regime)
            adjustment_factors['market_regime'] = regime_factor

            # 因子3: 信号强度调整
            signal_factor = self._calculate_signal_factor(signal_strength)
            adjustment_factors['signal_strength'] = signal_factor

            # 因子4: 波动率调整
            volatility_factor = self._calculate_volatility_factor(market_data, entry_price)
            adjustment_factors['volatility'] = volatility_factor

            # 因子5: 风险平价调整
            risk_parity_factor = self._calculate_risk_parity_factor(risk_percentage)
            adjustment_factors['risk_parity'] = risk_parity_factor

            # 4. 计算综合调整因子
            if self.config.method == PositionSizeMethod.FIXED:
                final_factor = 1.0
            elif self.config.method == PositionSizeMethod.CONFIDENCE_ADJUSTED:
                final_factor = confidence_factor
            elif self.config.method == PositionSizeMethod.VOLATILITY_ADJUSTED:
                final_factor = volatility_factor
            elif self.config.method == PositionSizeMethod.ADAPTIVE:
                # 综合所有因子，权重分配
                weights = {
                    'confidence': 0.35,
                    'market_regime': 0.20,
                    'signal_strength': 0.15,
                    'volatility': 0.15,
                    'risk_parity': 0.15
                }
                final_factor = sum(
                    adjustment_factors[k] * weights[k]
                    for k in weights
                )
            else:
                final_factor = 1.0

            # 5. 应用每日风险限制
            daily_factor = self._calculate_daily_risk_factor()
            final_factor *= daily_factor
            adjustment_factors['daily_risk_limit'] = daily_factor

            # 6. 计算最终仓位
            raw_lot_size = self.config.base_lot_size * final_factor

            # 7. 应用仓位限制
            lot_size = max(
                self.config.min_lot_size,
                min(raw_lot_size, self.config.max_lot_size)
            )

            # 8. 验证风险限制
            final_risk_amount = risk_per_pip * lot_size * 100
            final_risk_percentage = final_risk_amount / account_balance

            if final_risk_percentage > self.config.max_risk_per_trade:
                # 超过单笔风险限制，降低仓位
                lot_size = (self.config.max_risk_per_trade * account_balance) / (risk_per_pip * 100)
                lot_size = max(self.config.min_lot_size, lot_size)
                final_risk_percentage = self.config.max_risk_per_trade
                adjustment_factors['risk_limit_applied'] = True

            # 9. 更新每日统计
            self._update_daily_stats(final_risk_percentage)

            # 10. 计算最终置信度
            final_confidence = confidence * confidence_factor * regime_factor

            result = PositionSizeResult(
                lot_size=round(lot_size, 2),
                risk_amount=round(final_risk_amount, 2),
                risk_percentage=round(final_risk_percentage, 4),
                adjustment_factors=adjustment_factors,
                final_confidence=round(final_confidence, 3),
                reason=self._generate_reason(adjustment_factors, confidence)
            )

            logger.info(
                f"📊 仓位计算: 置信度={confidence:.1%}, "
                f"调整因子={final_factor:.2f}, "
                f"最终仓位={lot_size:.2f}手, "
                f"风险={final_risk_percentage:.2%}"
            )

            return result

        except Exception as e:
            logger.error(f"❌ 仓位计算失败: {e}", exc_info=True)
            return self._default_result()

    def _calculate_confidence_factor(self, confidence: float) -> float:
        """
        计算置信度因子

        逻辑:
        - 高置信度 (>0.7): 正常或增加仓位
        - 中置信度 (0.5-0.7): 降低仓位
        - 低置信度 (<0.5): 大幅降低仓位
        """
        if confidence >= 0.75:
            # 高置信度，可以适当加仓
            return 1.0 + (confidence - 0.75) * 0.5  # 1.0 - 1.125
        elif confidence >= 0.6:
            # 中高置信度，正常仓位
            return 1.0
        elif confidence >= 0.5:
            # 中置信度，降低仓位
            return 0.7 + (confidence - 0.5) * 1.5  # 0.7 - 0.85
        else:
            # 低置信度，大幅降低仓位
            return max(0.3, confidence * 0.6)

    def _calculate_regime_factor(self, regime: str) -> float:
        """
        计算市场状态因子

        逻辑:
        - 趋势明确: 增加仓位
        - 震荡市场: 降低仓位
        """
        if not regime:
            return 1.0

        regime_factors = {
            'strong_uptrend': 1.15,      # 强势趋势，增加仓位
            'strong_downtrend': 1.15,    # 强势下跌，增加仓位
            'weak_uptrend': 1.0,         # 弱势趋势，正常仓位
            'weak_downtrend': 1.0,       # 弱势下跌，正常仓位
            'sideways': 0.7,             # 震荡市场，降低仓位
            'high_volatility': 0.6,      # 高波动，大幅降低仓位
            'low_volatility': 0.85       # 低波动，略微降低仓位
        }

        return regime_factors.get(regime, 1.0)

    def _calculate_signal_factor(self, signal_strength: float) -> float:
        """
        计算信号强度因子

        基于:
        - 多指标一致性
        - 形态有效性
        """
        if signal_strength >= 0.8:
            return 1.1
        elif signal_strength >= 0.6:
            return 1.0
        else:
            return 0.8

    def _calculate_volatility_factor(
        self,
        market_data: Dict,
        entry_price: float
    ) -> float:
        """
        计算波动率因子

        逻辑:
        - 高波动: 降低仓位（扩大止损）
        - 低波动: 可以增加仓位（缩小止损）
        """
        try:
            if 'atr' in market_data:
                atr = market_data['atr']
            else:
                # 简化计算ATR
                high = np.array(market_data.get('high', []))
                low = np.array(market_data.get('low', []))
                close = np.array(market_data.get('close', []))

                if len(high) < 15:
                    return 1.0

                tr1 = high - low
                tr2 = np.abs(high - np.roll(close, 1))
                tr3 = np.abs(low - np.roll(close, 1))
                true_range = np.maximum(tr1, np.maximum(tr2, tr3))
                atr = np.mean(true_range[-14:])

            # 波动率 = ATR / 价格
            volatility_ratio = atr / entry_price if entry_price > 0 else 0.005

            # 标准化波动率因子
            # 波动率高 (ratio > 0.01) -> 降低仓位
            # 波动率低 (ratio < 0.003) -> 增加仓位
            if volatility_ratio > 0.015:
                factor = 0.6
            elif volatility_ratio > 0.01:
                factor = 0.75
            elif volatility_ratio > 0.005:
                factor = 1.0
            elif volatility_ratio > 0.003:
                factor = 1.1
            else:
                factor = 1.2

            return factor

        except Exception:
            return 1.0

    def _calculate_risk_parity_factor(self, risk_percentage: float) -> float:
        """
        计算风险平价因子

        确保单笔交易风险在可控范围内
        """
        max_risk = self.config.max_risk_per_trade

        if risk_percentage > max_risk:
            return max_risk / risk_percentage
        elif risk_percentage > max_risk * 0.8:
            return 0.9
        else:
            return 1.0

    def _calculate_daily_risk_factor(self) -> float:
        """计算每日风险限制因子"""
        max_daily = self.config.max_daily_risk

        if self.daily_risk_used >= max_daily:
            logger.warning("⚠️ 每日风险额度已用完，禁止开仓")
            return 0.0
        elif self.daily_risk_used > max_daily * 0.8:
            # 风险额度接近上限
            remaining = max_daily - self.daily_risk_used
            return remaining / (max_daily * 0.2) * 0.5  # 降低50%
        else:
            return 1.0

    def _update_daily_stats(self, risk_percentage: float):
        """更新每日统计"""
        from datetime import datetime

        current_date = datetime.now().date()

        # 检查是否需要重置
        if self.last_reset_date != current_date:
            self.daily_trades = 0
            self.daily_risk_used = 0.0
            self.last_reset_date = current_date
            logger.info("📊 每日风险统计已重置")

        self.daily_trades += 1
        self.daily_risk_used += risk_percentage

    def _generate_reason(
        self,
        factors: Dict,
        base_confidence: float
    ) -> str:
        """生成仓位调整原因"""
        reasons = []

        if factors.get('confidence', 1.0) > 1.0:
            reasons.append(f"高置信度({base_confidence:.0%})适度加仓")
        elif factors.get('confidence', 1.0) < 0.8:
            reasons.append(f"置信度不足降低仓位")

        if factors.get('market_regime', 1.0) < 0.9:
            reasons.append("市场状态不利")

        if factors.get('volatility', 1.0) < 0.9:
            reasons.append("高波动降低仓位")

        if factors.get('daily_risk_limit', 1.0) < 1.0:
            reasons.append("接近每日风险限制")

        return "; ".join(reasons) if reasons else "标准仓位"

    def _default_result(self) -> PositionSizeResult:
        """返回默认结果"""
        return PositionSizeResult(
            lot_size=self.config.base_lot_size,
            risk_amount=0.0,
            risk_percentage=0.0,
            adjustment_factors={},
            final_confidence=0.5,
            reason="使用默认仓位"
        )

    def get_position_preview(
        self,
        confidence: float,
        entry_price: float,
        stop_loss: float,
        account_balance: float,
        market_regime: str = None
    ) -> Dict:
        """
        获取仓位预览

        显示不同置信度下的仓位变化
        """
        previews = []

        confidence_levels = [0.3, 0.5, 0.7, 0.9]

        for conf in confidence_levels:
            result = self.calculate_position_size(
                confidence=conf,
                market_data={},
                entry_price=entry_price,
                stop_loss=stop_loss,
                account_balance=account_balance,
                market_regime=market_regime
            )

            previews.append({
                'confidence': conf,
                'lot_size': result.lot_size,
                'risk_pct': result.risk_percentage
            })

        return {
            'current_confidence': confidence,
            'preview': previews,
            'daily_risk_remaining': self.config.max_daily_risk - self.daily_risk_used,
            'daily_trades_used': self.daily_trades
        }

    def reset_daily_stats(self):
        """重置每日统计"""
        self.daily_trades = 0
        self.daily_risk_used = 0.0
        self.last_reset_date = None
        logger.info("✅ 每日统计已重置")

    def update_config(self, **kwargs):
        """更新配置"""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
                logger.info(f"✅ 配置更新: {key} = {value}")


# 全局实例
position_sizer = None


def get_position_sizer() -> DynamicPositionSizer:
    """获取仓位管理器全局实例"""
    global position_sizer

    if position_sizer is None:
        position_sizer = DynamicPositionSizer()

    return position_sizer
