"""
🎯 专业智能挂单系统 (Professional Smart Pending Order System)

功能特性:
1. 多级别支撑阻力位识别（强/中/弱）
2. 基于ATR的动态偏移计算
3. 挂单优先级智能排序
4. 失效条件实时监控
5. 分批挂单策略（金字塔建仓）
6. 市场状态自适应调整

作者: AI Trading System
版本: V1.0
日期: 2026-04-15
"""

import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import numpy as np

logger = logging.getLogger(__name__)


class SupportResistanceStrength(Enum):
    """支撑阻力位强度等级"""
    STRONG = "strong"      # 强支撑/阻力（多次测试、关键位置）
    MEDIUM = "medium"      # 中等强度
    WEAK = "weak"          # 弱支撑/阻力


class PendingOrderPriority(Enum):
    """挂单优先级"""
    HIGHEST = "highest"    # 最高优先级（强支撑/阻力 + 高置信度）
    HIGH = "high"          # 高优先级
    NORMAL = "normal"      # 普通优先级
    LOW = "low"            # 低优先级


@dataclass
class SupportResistanceLevel:
    """支撑/阻力位数据结构"""
    price: float                    # 价格
    strength: SupportResistanceStrength  # 强度
    test_count: int = 1            # 测试次数
    last_test_time: Optional[datetime] = None  # 最后测试时间
    type: str = "support"          # 'support' or 'resistance'
    confidence: float = 0.5        # 置信度 (0-1)
    
    def __str__(self):
        return f"{self.type.upper()} {self.price:.2f} ({self.strength.value}, {self.test_count}次测试)"


@dataclass
class SmartPendingOrder:
    """智能挂单配置"""
    symbol: str
    direction: str                  # 'BUY' or 'SELL'
    order_type: str                 # 'BUY_LIMIT', 'SELL_LIMIT', 'BUY_STOP', 'SELL_STOP'
    entry_price: float              # 挂单价格
    volume: float                   # 手数
    sl_price: float                 # 止损价格
    tp_price: float                 # 止盈价格
    
    # 智能参数
    priority: PendingOrderPriority  # 优先级
    level_info: Optional[SupportResistanceLevel] = None  # 关联的支撑/阻力位
    atr_multiplier: float = 1.5     # ATR倍数（用于动态偏移）
    offset_points: int = 0          # 偏移点数
    
    # 失效条件
    invalidation_price: Optional[float] = None  # 失效价格（突破此价格则取消）
    max_lifetime_minutes: int = 60  # 最大存活时间（分钟）
    
    # 元数据
    reasoning: str = ""             # 挂单理由
    created_at: datetime = field(default_factory=datetime.now)
    
    def __str__(self):
        return (f"SmartPendingOrder({self.direction} {self.order_type} @ {self.entry_price:.2f}, "
                f"Vol={self.volume}, Priority={self.priority.value})")


class SmartPendingOrderSystem:
    """
    🎯 专业智能挂单系统
    
    核心功能:
    1. 分析支撑阻力位强度和可靠性
    2. 基于ATR计算最优挂单偏移
    3. 生成多个候选挂单并排序
    4. 提供失效条件监控
    5. 支持分批挂单策略
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化智能挂单系统
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        
        # 默认配置
        self.default_atr_multiplier = self.config.get('atr_multiplier', 1.5)
        self.min_offset_points = self.config.get('min_offset_points', 10)   # 最小偏移10点
        self.max_offset_points = self.config.get('max_offset_points', 50)   # 最大偏移50点
        
        # 强度权重
        self.strength_weights = {
            SupportResistanceStrength.STRONG: 1.0,
            SupportResistanceStrength.MEDIUM: 0.7,
            SupportResistanceStrength.WEAK: 0.4
        }
        
        # 测试次数加分
        self.test_count_bonus = {
            1: 0.0,
            2: 0.05,
            3: 0.10,
            4: 0.15,
            5: 0.20
        }
        
        logger.info("✅ SmartPendingOrderSystem 初始化完成")
        logger.info(f"   默认ATR倍数: {self.default_atr_multiplier}")
        logger.info(f"   偏移范围: {self.min_offset_points}-{self.max_offset_points}点")
    
    def analyze_support_resistance(
        self,
        support_levels: List[float],
        resistance_levels: List[float],
        current_price: float,
        atr: float,
        df_history=None
    ) -> Tuple[List[SupportResistanceLevel], List[SupportResistanceLevel]]:
        """
        🎯 分析支撑阻力位强度
        
        Args:
            support_levels: 原始支撑位列表
            resistance_levels: 原始阻力位列表
            current_price: 当前价格
            atr: ATR值（平均真实波幅）
            df_history: 历史K线数据（用于计算测试次数）
        
        Returns:
            analyzed_supports: 分析后的支撑位（带强度信息）
            analyzed_resistances: 分析后的阻力位（带强度信息）
        """
        try:
            analyzed_supports = []
            analyzed_resistances = []
            
            # 分析支撑位
            for level in support_levels:
                strength, test_count, confidence = self._evaluate_level_strength(
                    level, current_price, atr, df_history, is_support=True
                )
                
                sr_level = SupportResistanceLevel(
                    price=level,
                    strength=strength,
                    test_count=test_count,
                    type='support',
                    confidence=confidence
                )
                analyzed_supports.append(sr_level)
            
            # 分析阻力位
            for level in resistance_levels:
                strength, test_count, confidence = self._evaluate_level_strength(
                    level, current_price, atr, df_history, is_support=False
                )
                
                sr_level = SupportResistanceLevel(
                    price=level,
                    strength=strength,
                    test_count=test_count,
                    type='resistance',
                    confidence=confidence
                )
                analyzed_resistances.append(sr_level)
            
            # 按置信度排序
            analyzed_supports.sort(key=lambda x: x.confidence, reverse=True)
            analyzed_resistances.sort(key=lambda x: x.confidence, reverse=True)
            
            logger.info(f"📊 支撑阻力位分析完成:")
            logger.info(f"   支撑位: {len(analyzed_supports)}个 (最强: {analyzed_supports[0].price if analyzed_supports else 'N/A':.2f})")
            logger.info(f"   阻力位: {len(analyzed_resistances)}个 (最强: {analyzed_resistances[0].price if analyzed_resistances else 'N/A':.2f})")
            
            return analyzed_supports, analyzed_resistances
            
        except Exception as e:
            logger.error(f"❌ 支撑阻力位分析失败: {e}")
            return [], []
    
    def _evaluate_level_strength(
        self,
        level: float,
        current_price: float,
        atr: float,
        df_history=None,
        is_support: bool = True
    ) -> Tuple[SupportResistanceStrength, int, float]:
        """
        评估支撑/阻力位强度
        
        Returns:
            strength: 强度等级
            test_count: 测试次数
            confidence: 置信度 (0-1)
        """
        try:
            # 1. 计算距离当前价格的距离（以ATR为单位）
            distance = abs(current_price - level)
            distance_atr = distance / atr if atr > 0 else 999
            
            # 2. 基础强度判断
            if distance_atr < 0.5:  # 距离 < 0.5 ATR
                base_strength = SupportResistanceStrength.STRONG
                base_confidence = 0.8
            elif distance_atr < 1.0:  # 距离 < 1.0 ATR
                base_strength = SupportResistanceStrength.MEDIUM
                base_confidence = 0.6
            else:
                base_strength = SupportResistanceStrength.WEAK
                base_confidence = 0.4
            
            # 3. 如果有历史数据，计算测试次数
            test_count = 1
            if df_history is not None and len(df_history) > 50:
                test_count = self._count_level_tests(df_history, level, is_support)
            
            # 4. 根据测试次数提升置信度
            test_bonus = self.test_count_bonus.get(min(test_count, 5), 0.2)
            final_confidence = min(base_confidence + test_bonus, 1.0)
            
            # 5. 如果测试次数>=3，提升强度等级
            if test_count >= 3 and base_strength == SupportResistanceStrength.WEAK:
                base_strength = SupportResistanceStrength.MEDIUM
            elif test_count >= 5 and base_strength == SupportResistanceStrength.MEDIUM:
                base_strength = SupportResistanceStrength.STRONG
            
            return base_strength, test_count, final_confidence
            
        except Exception as e:
            logger.warning(f"⚠️ 强度评估失败: {e}，使用默认值")
            return SupportResistanceStrength.WEAK, 1, 0.4
    
    def _count_level_tests(self, df, level: float, is_support: bool, tolerance_pct: float = 0.002) -> int:
        """
        计算价格测试某水平的次数
        
        Args:
            df: 历史K线数据
            level: 支撑/阻力位价格
            is_support: 是否为支撑位
            tolerance_pct: 容差百分比（0.2%）
        
        Returns:
            test_count: 测试次数
        """
        try:
            tolerance = level * tolerance_pct
            lower_bound = level - tolerance
            upper_bound = level + tolerance
            
            count = 0
            for _, row in df.iterrows():
                if is_support:
                    # 支撑位测试：最低价触及或跌破后收回
                    if row['low'] <= upper_bound and row['close'] > level:
                        count += 1
                else:
                    # 阻力位测试：最高价触及或突破后回落
                    if row['high'] >= lower_bound and row['close'] < level:
                        count += 1
            
            return count
            
        except Exception as e:
            logger.debug(f"测试次数计算失败: {e}")
            return 1
    
    def calculate_dynamic_offset(
        self,
        atr: float,
        point: float,
        volatility_factor: float = 1.0
    ) -> int:
        """
        🎯 基于ATR计算动态偏移点数
        
        Args:
            atr: ATR值
            point: 点值 (XAUUSD=0.01)
            volatility_factor: 波动率因子 (0.5-2.0)
        
        Returns:
            offset_points: 偏移点数
        """
        try:
            # 基础偏移 = ATR * 倍数 / 点值
            base_offset = (atr * self.default_atr_multiplier) / point
            
            # 应用波动率调整
            adjusted_offset = base_offset * volatility_factor
            
            # 限制在合理范围内
            offset_points = int(np.clip(adjusted_offset, self.min_offset_points, self.max_offset_points))
            
            logger.debug(f"📏 动态偏移计算: ATR={atr:.2f}, 基础={base_offset:.0f}点, "
                        f"调整后={adjusted_offset:.0f}点, 最终={offset_points}点")
            
            return offset_points
            
        except Exception as e:
            logger.warning(f"⚠️ 动态偏移计算失败: {e}，使用默认值20点")
            return 20
    
    def generate_pending_orders(
        self,
        symbol: str,
        direction: str,
        current_price: float,
        analyzed_levels: List[SupportResistanceLevel],
        atr: float,
        point: float,
        base_volume: float,
        market_data: Optional[Dict] = None
    ) -> List[SmartPendingOrder]:
        """
        🎯 生成智能挂单列表
        
        Args:
            symbol: 交易品种
            direction: 'BUY' or 'SELL'
            current_price: 当前价格
            analyzed_levels: 分析后的支撑/阻力位列表
            atr: ATR值
            point: 点值
            base_volume: 基础仓位
            market_data: 市场数据（可选）
        
        Returns:
            pending_orders: 智能挂单列表（按优先级排序）
        """
        try:
            pending_orders = []
            
            # 计算动态偏移
            volatility_factor = self._calculate_volatility_factor(market_data)
            offset_points = self.calculate_dynamic_offset(atr, point, volatility_factor)
            
            logger.info(f"🎯 生成{direction}挂单 - 动态偏移: {offset_points}点, "
                       f"波动率因子: {volatility_factor:.2f}")
            
            # 为每个支撑/阻力位生成挂单
            for i, level in enumerate(analyzed_levels[:3]):  # 最多取前3个最强的
                # 计算挂单价格
                if direction == 'BUY' and level.type == 'support':
                    # BUY: 在支撑位上方挂单
                    entry_price = level.price + offset_points * point
                    order_type = 'BUY_LIMIT'
                    
                    # 验证挂单价格合理性
                    if entry_price >= current_price:
                        logger.debug(f"⚠️ BUY挂单价格 {entry_price:.2f} >= 当前价 {current_price:.2f}，跳过")
                        continue
                
                elif direction == 'SELL' and level.type == 'resistance':
                    # SELL: 在阻力位下方挂单
                    entry_price = level.price - offset_points * point
                    order_type = 'SELL_LIMIT'
                    
                    # 验证挂单价格合理性
                    if entry_price <= current_price:
                        logger.debug(f"⚠️ SELL挂单价格 {entry_price:.2f} <= 当前价 {current_price:.2f}，跳过")
                        continue
                
                else:
                    # 方向不匹配，跳过
                    continue
                
                # 计算止损和止盈
                sl_distance_points = int(atr * 1.5 / point)  # 1.5倍ATR
                tp_distance_points = sl_distance_points * 2  # 1:2盈亏比
                
                if direction == 'BUY':
                    sl_price = entry_price - sl_distance_points * point
                    tp_price = entry_price + tp_distance_points * point
                    invalidation_price = level.price - 10 * point  # 跌破支撑位10点失效
                else:
                    sl_price = entry_price + sl_distance_points * point
                    tp_price = entry_price - tp_distance_points * point
                    invalidation_price = level.price + 10 * point  # 突破阻力位10点失效
                
                # 确定优先级
                priority = self._determine_priority(level, i)
                
                # 分批仓位（金字塔式）
                if i == 0:
                    volume = base_volume * 0.5  # 第一单50%
                elif i == 1:
                    volume = base_volume * 0.3  # 第二单30%
                else:
                    volume = base_volume * 0.2  # 第三单20%
                
                # 创建挂单对象
                order = SmartPendingOrder(
                    symbol=symbol,
                    direction=direction,
                    order_type=order_type,
                    entry_price=round(entry_price, 2),
                    volume=round(volume, 2),
                    sl_price=round(sl_price, 2),
                    tp_price=round(tp_price, 2),
                    priority=priority,
                    level_info=level,
                    atr_multiplier=self.default_atr_multiplier,
                    offset_points=offset_points,
                    invalidation_price=round(invalidation_price, 2),
                    max_lifetime_minutes=60 if i == 0 else 30,  # 第一单60分钟，其他30分钟
                    reasoning=f"{level.strength.value} {level.type} @ {level.price:.2f} "
                             f"(测试{level.test_count}次, 置信度{level.confidence:.0%})"
                )
                
                pending_orders.append(order)
                logger.info(f"   ✅ 挂单#{i+1}: {order}")
            
            # 按优先级排序
            priority_order = {
                PendingOrderPriority.HIGHEST: 0,
                PendingOrderPriority.HIGH: 1,
                PendingOrderPriority.NORMAL: 2,
                PendingOrderPriority.LOW: 3
            }
            pending_orders.sort(key=lambda x: priority_order[x.priority])
            
            logger.info(f"📋 共生成 {len(pending_orders)} 个智能挂单")
            
            return pending_orders
            
        except Exception as e:
            logger.error(f"❌ 生成智能挂单失败: {e}", exc_info=True)
            return []
    
    def _calculate_volatility_factor(self, market_data: Optional[Dict]) -> float:
        """
        计算波动率因子
        
        Returns:
            factor: 0.5-2.0
        """
        if not market_data:
            return 1.0
        
        try:
            # 可以从市场数据中提取波动率信息
            # 这里简化处理，返回默认值
            return 1.0
            
        except Exception:
            return 1.0
    
    def _determine_priority(
        self,
        level: SupportResistanceLevel,
        index: int
    ) -> PendingOrderPriority:
        """
        确定挂单优先级
        
        Args:
            level: 支撑/阻力位信息
            index: 索引（0=最强）
        
        Returns:
            priority: 优先级
        """
        if level.strength == SupportResistanceStrength.STRONG and level.test_count >= 3:
            return PendingOrderPriority.HIGHEST
        elif level.strength == SupportResistanceStrength.STRONG:
            return PendingOrderPriority.HIGH
        elif level.strength == SupportResistanceStrength.MEDIUM and index == 0:
            return PendingOrderPriority.HIGH
        elif level.strength == SupportResistanceStrength.MEDIUM:
            return PendingOrderPriority.NORMAL
        else:
            return PendingOrderPriority.LOW
    
    def check_order_validity(
        self,
        order: SmartPendingOrder,
        current_price: float,
        elapsed_minutes: float
    ) -> Tuple[bool, str]:
        """
        检查挂单是否仍然有效
        
        Args:
            order: 挂单对象
            current_price: 当前价格
            elapsed_minutes: 已过去的时间（分钟）
        
        Returns:
            is_valid: 是否有效
            reason: 原因说明
        """
        # 1. 检查是否超过最大存活时间
        if elapsed_minutes > order.max_lifetime_minutes:
            return False, f"超时 ({elapsed_minutes:.0f}/{order.max_lifetime_minutes}分钟)"
        
        # 2. 检查是否触发失效条件
        if order.invalidation_price:
            if order.direction == 'BUY' and current_price < order.invalidation_price:
                return False, f"跌破失效价 {order.invalidation_price:.2f}"
            elif order.direction == 'SELL' and current_price > order.invalidation_price:
                return False, f"突破失效价 {order.invalidation_price:.2f}"
        
        # 3. 检查价格是否已经穿越挂单价
        if order.direction == 'BUY' and current_price < order.entry_price:
            # 价格已经低于BUY挂单价，可能已经错过
            pass  # 仍然有效，等待反弹
        
        if order.direction == 'SELL' and current_price > order.entry_price:
            # 价格已经高于SELL挂单价，可能已经错过
            pass  # 仍然有效，等待回落
        
        return True, "有效"
    
    def get_best_order(
        self,
        pending_orders: List[SmartPendingOrder],
        current_price: float
    ) -> Optional[SmartPendingOrder]:
        """
        获取最优挂单（考虑价格和优先级）
        
        Args:
            pending_orders: 挂单列表
            current_price: 当前价格
        
        Returns:
            best_order: 最优挂单，如果没有则返回None
        """
        if not pending_orders:
            return None
        
        # 过滤掉无效的挂单
        valid_orders = []
        for order in pending_orders:
            is_valid, reason = self.check_order_validity(order, current_price, 0)
            if is_valid:
                valid_orders.append(order)
            else:
                logger.debug(f"⚠️ 挂单无效: {order} - {reason}")
        
        if not valid_orders:
            return None
        
        # 返回优先级最高的
        return valid_orders[0]


# 便捷函数
def create_smart_pending_system(config: Optional[Dict] = None) -> SmartPendingOrderSystem:
    """创建智能挂单系统实例"""
    return SmartPendingOrderSystem(config)
