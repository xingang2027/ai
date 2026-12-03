"""
入场点优化系统
结合支撑阻力、斐波那契、VWAP等寻找最优入场点
AI黄金交易系统 v3.0.0
"""

import logging
import numpy as np
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class EntryZone(Enum):
    """入场区域"""
    EXCELLENT = "excellent"         # 优秀入场点
    GOOD = "good"                   # 良好入场点
    ACCEPTABLE = "acceptable"      # 可接受入场点
    POOR = "poor"                  # 较差入场点


@dataclass
class EntryPoint:
    """入场点"""
    price: float
    zone: EntryZone
    score: float
    entry_type: str  # 'buy' or 'sell'
    reasons: List[str]
    confluence_factors: int  # 汇聚因素数量


@dataclass
class SupportResistance:
    """支撑阻力位"""
    price: float
    strength: float  # 0-1
    type: str  # 'support' or 'resistance'
    touches: int  # 被测试次数
    recent: bool  # 是否近期


class EntryPointOptimizer:
    """入场点优化器"""

    # 斐波那契回撤水平
    FIB_LEVELS = [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]

    def __init__(self):
        """初始化入场点优化器"""
        self.last_analysis_time = None
        logger.info("✅ EntryPointOptimizer 初始化完成")

    def find_optimal_entry(
        self,
        signal_type: str,  # 'buy' or 'sell'
        market_data: Dict,
        current_price: float,
        trend_direction: str = None
    ) -> EntryPoint:
        """
        寻找最优入场点

        Args:
            signal_type: 信号类型 ('buy' or 'sell')
            market_data: 市场数据 (包含OHLCV)
            current_price: 当前价格
            trend_direction: 趋势方向

        Returns:
            EntryPoint: 最优入场点
        """
        try:
            # 提取数据
            high = np.array(market_data.get('high', []))
            low = np.array(market_data.get('low', []))
            close = np.array(market_data.get('close', []))
            open_prices = np.array(market_data.get('open', []))
            volume = np.array(market_data.get('volume', []))

            if len(close) < 50:
                logger.warning("⚠️ 数据不足，使用当前价格作为入场点")
                return self._default_entry(current_price, signal_type)

            # 1. 查找支撑阻力位
            sr_levels = self.find_support_resistance(high, low, close, volume)
            logger.info(f"📊 找到 {len(sr_levels)} 个支撑阻力位")

            # 2. 计算斐波那契回撤位
            fib_levels = self.calculate_fibonacci_levels(high, low, close)
            logger.info(f"📊 计算了 {len(fib_levels)} 个斐波那契位")

            # 3. 计算VWAP
            vwap = self.calculate_vwap(close, volume)
            logger.info(f"📊 VWAP: {vwap:.2f}")

            # 4. 识别流动性区域
            liquidity_zones = self.identify_liquidity_zones(high, low, volume)
            logger.info(f"📊 找到 {len(liquidity_zones)} 个流动性区域")

            # 5. 查找订单区块
            order_blocks = self.identify_order_blocks(close, high, low, open_prices, volume)
            logger.info(f"📊 找到 {len(order_blocks)} 个订单区块")

            # 6. 综合评分找最优入场点
            entry = self.score_and_rank_entries(
                signal_type=signal_type,
                current_price=current_price,
                sr_levels=sr_levels,
                fib_levels=fib_levels,
                vwap=vwap,
                liquidity_zones=liquidity_zones,
                order_blocks=order_blocks,
                trend_direction=trend_direction
            )

            logger.info(
                f"🎯 最优入场点: {entry.price:.2f} "
                f"(评分: {entry.score:.1%}, 区域: {entry.zone.value})"
            )

            return entry

        except Exception as e:
            logger.error(f"❌ 入场点优化失败: {e}", exc_info=True)
            return self._default_entry(current_price, signal_type)

    def find_support_resistance(
        self,
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray,
        volume: np.ndarray,
        lookback: int = 100
    ) -> List[SupportResistance]:
        """
        查找支撑和阻力位

        方法:
        1. 局部极值法
        2. 成交量确认
        3. 多次测试确认强度
        """
        levels = []
        period = min(lookback, len(close))

        # 取最近的数据
        highs = high[-period:]
        lows = low[-period:]
        closes = close[-period:]
        volumes = volume[-period:]

        # 识别局部高点（阻力位）
        window = 5
        for i in range(window, len(highs) - window):
            # 检查是否是局部高点
            is_local_high = all(
                highs[i] >= highs[i - j] and highs[i] >= highs[i + j]
                for j in range(1, window + 1)
            )

            if is_local_high:
                # 计算被测试次数
                touches = self._count_touches(closes, highs[i], tolerance=0.001)

                # 计算强度（基于成交量）
                avg_volume = np.mean(volumes[max(0, i-10):i+10])
                recent_volume = volumes[i]
                volume_ratio = recent_volume / avg_volume if avg_volume > 0 else 1.0

                # 近期性权重
                recency_weight = (i - window) / (len(highs) - 2 * window)

                strength = min(1.0, (touches * 0.4 + volume_ratio * 0.3 + recency_weight * 0.3))

                levels.append(SupportResistance(
                    price=highs[i],
                    strength=strength,
                    type='resistance',
                    touches=touches,
                    recent=(i > len(highs) - 20)
                ))

        # 识别局部低点（支撑位）
        for i in range(window, len(lows) - window):
            is_local_low = all(
                lows[i] <= lows[i - j] and lows[i] <= lows[i + j]
                for j in range(1, window + 1)
            )

            if is_local_low:
                touches = self._count_touches(closes, lows[i], tolerance=0.001, direction='support')

                avg_volume = np.mean(volumes[max(0, i-10):i+10])
                recent_volume = volumes[i]
                volume_ratio = recent_volume / avg_volume if avg_volume > 0 else 1.0

                recency_weight = (i - window) / (len(lows) - 2 * window)

                strength = min(1.0, (touches * 0.4 + volume_ratio * 0.3 + recency_weight * 0.3))

                levels.append(SupportResistance(
                    price=lows[i],
                    strength=strength,
                    type='support',
                    touches=touches,
                    recent=(i > len(lows) - 20)
                ))

        # 按强度排序
        levels.sort(key=lambda x: x.strength, reverse=True)

        return levels[:20]  # 返回前20个最关键的位

    def _count_touches(
        self,
        prices: np.ndarray,
        level: float,
        tolerance: float = 0.001,
        direction: str = 'resistance'
    ) -> int:
        """计算价格触及某价位的次数"""
        touches = 0

        for price in prices:
            if direction == 'resistance':
                # 向上触及
                if price >= level * (1 - tolerance) and price <= level * (1 + tolerance):
                    touches += 1
            else:
                # 向下触及
                if price >= level * (1 - tolerance) and price <= level * (1 + tolerance):
                    touches += 1

        return touches

    def calculate_fibonacci_levels(
        self,
        high: np.ndarray,
        low: np.ndarray,
        close: np.ndarray
    ) -> Dict[float, Dict]:
        """
        计算斐波那契回撤和扩展位

        Returns:
            Dict: {价格: {level: 0.618, type: 'retracement' or 'extension'}}
        """
        # 找到最近的主要高点和低点
        period = min(100, len(close))

        recent_high = np.max(high[-period:])
        recent_low = np.min(low[-period:])
        swing_range = recent_high - recent_low

        fib_levels = {}

        # 回撤位
        for fib in [0.236, 0.382, 0.5, 0.618, 0.786]:
            retracement_price = recent_high - (swing_range * fib)
            fib_levels[retracement_price] = {
                'level': fib,
                'type': 'retracement',
                'direction': 'buy'  # 价格回升的位置
            }

        # 扩展位
        for fib in [1.272, 1.414, 1.618, 2.0]:
            extension_price = recent_high + (swing_range * fib)
            fib_levels[extension_price] = {
                'level': fib,
                'type': 'extension',
                'direction': 'sell'  # 价格可能继续上涨的位置
            }

        return fib_levels

    def calculate_vwap(
        self,
        close: np.ndarray,
        volume: np.ndarray,
        period: int = 20
    ) -> float:
        """
        计算成交量加权平均价格 (VWAP)

        VWAP是机构常用的参考线:
        - 价格在VWAP上方 = 偏多
        - 价格在VWAP下方 = 偏空
        """
        if len(close) < period or len(volume) < period:
            return np.mean(close)

        # 取最近period个数据
        recent_close = close[-period:]
        recent_volume = volume[-period:]

        # 计算VWAP
        vwap = np.sum(recent_close * recent_volume) / np.sum(recent_volume)

        return float(vwap)

    def identify_liquidity_zones(
        self,
        high: np.ndarray,
        low: np.ndarray,
        volume: np.ndarray,
        period: int = 50
    ) -> List[Dict]:
        """
        识别流动性区域

        流动性区域通常是:
        - 成交量集中的价格区间
        - 止损单堆积的区域
        - 机构订单执行的区域
        """
        zones = []

        period = min(period, len(volume))

        # 计算成交量分布
        price_range = np.max(high[-period:]) - np.min(low[-period:])
        bin_count = 20
        bin_size = price_range / bin_count

        # 创建价格区间
        bins = np.linspace(np.min(low[-period:]), np.max(high[-period:]), bin_count + 1)

        # 计算每个区间的成交量
        volume_profile = np.zeros(bin_count)

        for i in range(len(high[-period:])):
            price = (high[-period:][i] + low[-period:][i]) / 2
            for j in range(bin_count):
                if bins[j] <= price < bins[j + 1]:
                    volume_profile[j] += volume[-period:][i]
                    break

        # 找到成交量峰值区域
        threshold = np.mean(volume_profile) + np.std(volume_profile)

        for j in range(bin_count):
            if volume_profile[j] > threshold:
                zones.append({
                    'price_range': (bins[j], bins[j + 1]),
                    'volume': volume_profile[j],
                    'strength': volume_profile[j] / np.max(volume_profile),
                    'type': 'high_volume_zone'
                })

        return zones

    def identify_order_blocks(
        self,
        close: np.ndarray,
        high: np.ndarray,
        low: np.ndarray,
        open_prices: np.ndarray,
        volume: np.ndarray,
        period: int = 50
    ) -> List[Dict]:
        """
        识别订单区块 (Order Blocks)

        订单区块是机构大量买入/卖出后留下的区域
        通常是最后一根逆向K线的范围
        """
        blocks = []

        period = min(period, len(close))

        # 查找看涨订单区块 (下跌后的强势看涨K线)
        for i in range(5, period - 5):
            # 检查最近5根K线是否下跌
            recent_down = all(close[-period:][i+j] < close[-period:][i+j-1] for j in range(1, 5))

            # 检查当前K线是否是强势看涨K线
            current_bullish = (
                close[-period:][i] > open_prices[-period:][i] and
                close[-period:][i] > high[-period:][i-1] and
                volume[-period:][i] > np.mean(volume[-period:]) * 1.5
            )

            if recent_down and current_bullish:
                blocks.append({
                    'price_range': (low[-period:][i], high[-period:][i]),
                    'type': 'bullish_order_block',
                    'strength': volume[-period:][i] / np.mean(volume[-period:])
                })

        # 查找看跌订单区块 (上涨后的强势看跌K线)
        for i in range(5, period - 5):
            recent_up = all(close[-period:][i+j] > close[-period:][i+j-1] for j in range(1, 5))

            current_bearish = (
                close[-period:][i] < open_prices[-period:][i] and
                close[-period:][i] < low[-period:][i-1] and
                volume[-period:][i] > np.mean(volume[-period:]) * 1.5
            )

            if recent_up and current_bearish:
                blocks.append({
                    'price_range': (low[-period:][i], high[-period:][i]),
                    'type': 'bearish_order_block',
                    'strength': volume[-period:][i] / np.mean(volume[-period:])
                })

        return blocks

    def score_and_rank_entries(
        self,
        signal_type: str,
        current_price: float,
        sr_levels: List[SupportResistance],
        fib_levels: Dict,
        vwap: float,
        liquidity_zones: List[Dict],
        order_blocks: List[Dict],
        trend_direction: str = None
    ) -> EntryPoint:
        """
        综合评分并排名所有可能的入场点
        """
        candidates = []

        # 1. 评估支撑位买入机会
        if signal_type == 'buy':
            for sr in sr_levels:
                if sr.type == 'support':
                    # 🔧 修复: 买入信号只考虑低于或接近当前价格的支撑位
                    # 距离为正表示支撑位高于现价（不合理），距离为负表示低于现价
                    if sr.price > current_price * 1.001:
                        # 支撑位高于现价太多，跳过（对于BUY信号不合理）
                        continue
                    
                    # 计算距离（负值表示在现价下方）
                    distance_pct = (sr.price - current_price) / current_price
                    distance = abs(distance_pct)
                    
                    # 汇聚因素
                    confluence = 0
                    
                    reasons = [f"支撑位 (触及{sr.touches}次, 强度{sr.strength:.0%})"]
                    
                    # 检查是否接近斐波那契位
                    for fib_price, fib_info in fib_levels.items():
                        if abs(current_price - fib_price) / current_price < 0.002:
                            confluence += 1
                            reasons.append(f"斐波那契 {fib_info['level']:.1%}")
                    
                    # 检查是否接近VWAP
                    if abs(current_price - vwap) / current_price < 0.005:
                        confluence += 1
                        reasons.append(f"VWAP ({vwap:.2f})")
                    
                    # 检查流动性区域
                    for zone in liquidity_zones:
                        if zone['price_range'][0] <= current_price <= zone['price_range'][1]:
                            confluence += 1
                            reasons.append("流动性区域")
                    
                    # 检查订单区块
                    for block in order_blocks:
                        if block['type'] == 'bullish_order_block':
                            if block['price_range'][0] <= current_price <= block['price_range'][1]:
                                confluence += 1
                                reasons.append("看涨订单区块")
                    
                    # 🔧 修复: 综合得分，低于现价的支撑位加分
                    base_score = sr.strength
                    # 距离越近越好
                    distance_score = 1.0 - min(distance, 0.05) * 20
                    # 低于现价加分（买入更理想）
                    below_current_bonus = 0.15 if distance_pct < 0 else 0
                    # 刚好在现价附近或下方特别加分
                    near_bonus = 0.1 if abs(distance_pct) < 0.001 else 0
                    
                    confluence_score = min(confluence * 0.2, 0.4)
                    
                    total_score = (base_score * 0.4 + 
                                 distance_score * 0.25 + 
                                 confluence_score * 0.25 + 
                                 below_current_bonus + 
                                 near_bonus)
                    
                    # 判断入场区域
                    if confluence >= 3 and total_score > 0.7:
                        zone = EntryZone.EXCELLENT
                    elif confluence >= 2 and total_score > 0.5:
                        zone = EntryZone.GOOD
                    elif total_score > 0.3:
                        zone = EntryZone.ACCEPTABLE
                    else:
                        zone = EntryZone.POOR
                    
                    candidates.append({
                        'price': sr.price,
                        'zone': zone,
                        'score': total_score,
                        'entry_type': 'buy',
                        'reasons': reasons,
                        'confluence_factors': confluence,
                        'distance_pct': distance_pct
                    })

        # 2. 评估阻力位卖出机会
        elif signal_type == 'sell':
            for sr in sr_levels:
                if sr.type == 'resistance':
                    # 🔧 修复: 卖出信号只考虑高于或接近当前价格的阻力位
                    # 距离为负表示阻力位低于现价（不合理）
                    if sr.price < current_price * 0.999:
                        # 阻力位低于现价太多，跳过（对于SELL信号不合理）
                        continue
                    
                    distance_pct = (sr.price - current_price) / current_price
                    distance = abs(distance_pct)
                    
                    confluence = 0
                    reasons = [f"阻力位 (触及{sr.touches}次, 强度{sr.strength:.0%})"]
                    
                    # 检查斐波那契
                    for fib_price, fib_info in fib_levels.items():
                        if abs(current_price - fib_price) / current_price < 0.002:
                            confluence += 1
                            reasons.append(f"斐波那契 {fib_info['level']:.1%}")
                    
                    # 检查VWAP
                    if abs(current_price - vwap) / current_price < 0.005:
                        confluence += 1
                        reasons.append(f"VWAP ({vwap:.2f})")
                    
                    # 检查流动性
                    for zone in liquidity_zones:
                        if zone['price_range'][0] <= current_price <= zone['price_range'][1]:
                            confluence += 1
                            reasons.append("流动性区域")
                    
                    # 检查订单区块
                    for block in order_blocks:
                        if block['type'] == 'bearish_order_block':
                            if block['price_range'][0] <= current_price <= block['price_range'][1]:
                                confluence += 1
                                reasons.append("看跌订单区块")
                    
                    # 🔧 修复: 综合得分，高于现价的阻力位加分
                    base_score = sr.strength
                    # 距离越近越好
                    distance_score = 1.0 - min(distance, 0.05) * 20
                    # 高于现价加分（卖出更理想）
                    above_current_bonus = 0.15 if distance_pct > 0 else 0
                    # 刚好在现价附近或上方特别加分
                    near_bonus = 0.1 if abs(distance_pct) < 0.001 else 0
                    
                    confluence_score = min(confluence * 0.2, 0.4)
                    
                    total_score = (base_score * 0.4 + 
                                 distance_score * 0.25 + 
                                 confluence_score * 0.25 + 
                                 above_current_bonus + 
                                 near_bonus)
                    
                    # 判断区域
                    if confluence >= 3 and total_score > 0.7:
                        zone = EntryZone.EXCELLENT
                    elif confluence >= 2 and total_score > 0.5:
                        zone = EntryZone.GOOD
                    elif total_score > 0.3:
                        zone = EntryZone.ACCEPTABLE
                    else:
                        zone = EntryZone.POOR
                    
                    candidates.append({
                        'price': sr.price,
                        'zone': zone,
                        'score': total_score,
                        'entry_type': 'sell',
                        'reasons': reasons,
                        'confluence_factors': confluence,
                        'distance_pct': distance_pct
                    })

        # 3. 如果没有找到好的候选，使用斐波那契入场点
        if not candidates or all(c['zone'] == EntryZone.POOR for c in candidates):
            if signal_type == 'buy':
                # 使用斐波那契回撤位，但优先选择低于现价的
                best_fib = None
                best_fib_dist = float('inf')
                for fib_price, fib_info in fib_levels.items():
                    if fib_info['type'] == 'retracement':
                        # 找低于现价且最近的回撤位
                        dist = current_price - fib_price
                        if dist > 0 and dist < best_fib_dist:
                            best_fib = (fib_price, fib_info)
                            best_fib_dist = dist
                
                if best_fib:
                    candidates.append({
                        'price': best_fib[0],
                        'zone': EntryZone.GOOD,
                        'score': 0.6,
                        'entry_type': 'buy',
                        'reasons': [f"斐波那契 {best_fib[1]['level']:.1%} 回撤位"],
                        'confluence_factors': 1
                    })
                else:
                    # 找不到合适的斐波那契位，用当前价格
                    candidates.append({
                        'price': current_price,
                        'zone': EntryZone.GOOD,
                        'score': 0.55,
                        'entry_type': 'buy',
                        'reasons': ["当前价格入场（无合适支撑位）"],
                        'confluence_factors': 0
                    })
            else:
                # 卖出信号，使用斐波那契扩展位，优先选择高于现价的
                best_fib = None
                best_fib_dist = float('inf')
                for fib_price, fib_info in fib_levels.items():
                    if fib_info['type'] == 'extension':
                        # 找高于现价且最近的扩展位
                        dist = fib_price - current_price
                        if dist > 0 and dist < best_fib_dist:
                            best_fib = (fib_price, fib_info)
                            best_fib_dist = dist
                
                if best_fib:
                    candidates.append({
                        'price': best_fib[0],
                        'zone': EntryZone.GOOD,
                        'score': 0.6,
                        'entry_type': 'sell',
                        'reasons': [f"斐波那契 {best_fib[1]['level']:.1%} 扩展位"],
                        'confluence_factors': 1
                    })
                else:
                    # 找不到合适的斐波那契位，用当前价格
                    candidates.append({
                        'price': current_price,
                        'zone': EntryZone.GOOD,
                        'score': 0.55,
                        'entry_type': 'sell',
                        'reasons': ["当前价格入场（无合适阻力位）"],
                        'confluence_factors': 0
                    })

        # 4. 按得分排序，选择最佳
        if not candidates:
            # 兜底：使用当前价格
            return self._default_entry(current_price, signal_type)

        candidates.sort(key=lambda x: (x['score'], x['confluence_factors']), reverse=True)

        best = candidates[0]

        return EntryPoint(
            price=best['price'],
            zone=best['zone'],
            score=best['score'],
            entry_type=best['entry_type'],
            reasons=best['reasons'],
            confluence_factors=best['confluence_factors']
        )

    def _default_entry(self, price: float, signal_type: str) -> EntryPoint:
        """返回默认入场点"""
        return EntryPoint(
            price=price,
            zone=EntryZone.ACCEPTABLE,
            score=0.5,
            entry_type=signal_type,
            reasons=["默认入场点"],
            confluence_factors=0
        )

    def get_entry_summary(self, entry: EntryPoint) -> str:
        """生成入场点总结"""
        zone_names = {
            EntryZone.EXCELLENT: "🟢 优秀",
            EntryZone.GOOD: "🔵 良好",
            EntryZone.ACCEPTABLE: "🟡 可接受",
            EntryZone.POOR: "🔴 较差"
        }

        summary = f"""
入场点分析结果:
{'='*50}
价格: {entry.price:.2f}
区域: {zone_names.get(entry.zone, '未知')}
评分: {entry.score:.1%}
汇聚因素: {entry.confluence_factors}个

原因:
"""

        for i, reason in enumerate(entry.reasons, 1):
            summary += f"  {i}. {reason}\n"

        return summary


# 全局实例
entry_optimizer = None


def get_entry_optimizer() -> EntryPointOptimizer:
    """获取入场点优化器全局实例"""
    global entry_optimizer

    if entry_optimizer is None:
        entry_optimizer = EntryPointOptimizer()

    return entry_optimizer
