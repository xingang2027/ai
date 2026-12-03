"""
智能挂单管理器
负责管理挂单的有效期、自动删除过期订单、监控挂单状态
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta
import threading
import time
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

import MetaTrader5 as mt5


class PendingOrderTracker:
    """单个挂单的跟踪器"""
    
    def __init__(self, order_id: int, symbol: str, order_type: str, 
                 volume: float, price: float, created_time: datetime,
                 max_lifetime_minutes: int = 60):
        self.order_id = order_id
        self.symbol = symbol
        self.order_type = order_type  # 'BUY_LIMIT', 'SELL_LIMIT', etc.
        self.volume = volume
        self.price = price
        self.created_time = created_time
        self.max_lifetime_minutes = max_lifetime_minutes
        
        # 计算过期时间
        self.expiration_time = created_time + timedelta(minutes=max_lifetime_minutes)
        
        # 状态
        self.is_active = True
        self.is_filled = False
        self.is_cancelled = False
        
        # 最后检查时间
        self.last_check_time = created_time
    
    def is_expired(self) -> bool:
        """检查是否已过期"""
        return datetime.now() >= self.expiration_time
    
    def get_remaining_minutes(self) -> float:
        """获取剩余分钟数"""
        remaining = (self.expiration_time - datetime.now()).total_seconds() / 60
        return max(0, remaining)
    
    def mark_as_filled(self):
        """标记为已成交"""
        self.is_filled = True
        self.is_active = False
        logger.info(f"✅ 挂单 #{self.order_id} 已成交")
    
    def mark_as_cancelled(self):
        """标记为已取消"""
        self.is_cancelled = True
        self.is_active = False
        logger.info(f"❌ 挂单 #{self.order_id} 已取消")


class SmartPendingOrderManager:
    """智能挂单管理器"""
    
    def __init__(self, default_lifetime_minutes: int = 60, check_interval: int = 30):
        """
        初始化智能挂单管理器
        
        Args:
            default_lifetime_minutes: 默认挂单有效期（分钟）
            check_interval: 检查间隔（秒）
        """
        self.default_lifetime_minutes = default_lifetime_minutes
        self.check_interval = check_interval
        
        # 挂单跟踪字典 {order_id: PendingOrderTracker}
        self.pending_orders: Dict[int, PendingOrderTracker] = {}
        
        # 监控线程
        self.monitor_thread = None
        self.is_running = False
        
        # 统计信息
        self.stats = {
            'total_created': 0,
            'total_filled': 0,
            'total_cancelled': 0,
            'total_expired': 0
        }
        
        logger.info(f"✅ 智能挂单管理器初始化完成")
        logger.info(f"   默认有效期: {default_lifetime_minutes}分钟")
        logger.info(f"   检查间隔: {check_interval}秒")
    
    def track_order(self, order_id: int, symbol: str, order_type: str,
                   volume: float, price: float, lifetime_minutes: int = None) -> PendingOrderTracker:
        """
        跟踪一个新挂单
        
        Args:
            order_id: 订单ID
            symbol: 交易品种
            order_type: 订单类型
            volume: 手数
            price: 挂单价格
            lifetime_minutes: 有效期（分钟），None则使用默认值
            
        Returns:
            PendingOrderTracker: 挂单跟踪器
        """
        if lifetime_minutes is None:
            lifetime_minutes = self.default_lifetime_minutes
        
        tracker = PendingOrderTracker(
            order_id=order_id,
            symbol=symbol,
            order_type=order_type,
            volume=volume,
            price=price,
            created_time=datetime.now(),
            max_lifetime_minutes=lifetime_minutes
        )
        
        self.pending_orders[order_id] = tracker
        self.stats['total_created'] += 1
        
        logger.info(f"📋 开始跟踪挂单 #{order_id}: {symbol} {order_type} "
                   f"{volume}手 @ {price:.2f}, 有效期: {lifetime_minutes}分钟")
        
        return tracker
    
    def remove_order(self, order_id: int):
        """移除挂单跟踪"""
        if order_id in self.pending_orders:
            del self.pending_orders[order_id]
            logger.debug(f"🗑️ 移除挂单跟踪 #{order_id}")
    
    def start_monitoring(self):
        """启动监控线程"""
        if self.is_running:
            logger.warning("⚠️ 监控线程已在运行")
            return
        
        self.is_running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("🚀 智能挂单监控已启动")
    
    def stop_monitoring(self):
        """停止监控线程"""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("🛑 智能挂单监控已停止")
    
    def _monitor_loop(self):
        """监控循环"""
        logger.info("🔄 智能挂单监控循环启动")
        
        while self.is_running:
            try:
                self._check_all_pending_orders()
                time.sleep(self.check_interval)
            except Exception as e:
                logger.error(f"❌ 监控循环错误: {e}")
                time.sleep(self.check_interval)
    
    def _check_all_pending_orders(self):
        """检查所有挂单"""
        if not self.pending_orders:
            return
        
        logger.debug(f"🔍 检查 {len(self.pending_orders)} 个挂单...")
        
        for order_id, tracker in list(self.pending_orders.items()):
            if not tracker.is_active:
                continue
            
            try:
                self._check_single_order(tracker)
            except Exception as e:
                logger.error(f"❌ 检查挂单 #{order_id} 失败: {e}")
    
    def _check_single_order(self, tracker: PendingOrderTracker):
        """检查单个挂单"""
        # 检查是否已过期
        if tracker.is_expired():
            logger.warning(f"⏰ 挂单 #{tracker.order_id} 已过期 "
                          f"(存活: {tracker.get_remaining_minutes():.1f}分钟)")
            
            # 尝试取消订单
            success = self._cancel_order(tracker.order_id)
            
            if success:
                tracker.mark_as_cancelled()
                self.stats['total_expired'] += 1
                self.remove_order(tracker.order_id)
                logger.info(f"✅ 已自动删除过期挂单 #{tracker.order_id}")
            else:
                logger.error(f"❌ 删除过期挂单 #{tracker.order_id} 失败")
            
            return
        
        # 检查订单状态（是否已成交）
        orders = mt5.orders_get(ticket=tracker.order_id)
        
        if orders is None or len(orders) == 0:
            # 订单不存在，可能已成交或被取消
            # 检查是否有对应的持仓
            positions = mt5.positions_get(ticket=tracker.order_id)
            
            if positions and len(positions) > 0:
                # 已成交并转为持仓
                pos = positions[0]
                tracker.mark_as_filled()
                self.stats['total_filled'] += 1
                self.remove_order(tracker.order_id)
                logger.info(f"✅ 挂单 #{tracker.order_id} 已成交并转为持仓")
                
                # 🎯 关键修复: 将成交后的持仓添加到分批止盈跟踪
                try:
                    from src.core.position_manager import get_partial_tp_manager
                    tp_manager = get_partial_tp_manager()
                    
                    if tp_manager:
                        # 确定方向
                        direction = 'BUY' if pos.type == 0 else 'SELL'
                        
                        # 添加到分批止盈跟踪
                        tp_manager.add_position(
                            ticket=pos.ticket,
                            symbol=pos.symbol,
                            volume=pos.volume,
                            entry_price=pos.price_open,
                            direction=direction,
                            sl=pos.sl,
                            tp=pos.tp
                        )
                        
                        logger.info(f"✅ 持仓 #{pos.ticket} 已添加到分批止盈跟踪")
                    else:
                        logger.warning("⚠️ 分批止盈管理器未初始化，无法跟踪持仓")
                except Exception as e:
                    logger.error(f"❌ 添加持仓到分批止盈跟踪失败: {e}")
            else:
                # 订单被取消或删除
                tracker.mark_as_cancelled()
                self.stats['total_cancelled'] += 1
                self.remove_order(tracker.order_id)
                logger.info(f"ℹ️ 挂单 #{tracker.order_id} 已被取消或删除")
        else:
            # 订单仍然存在，更新最后检查时间
            tracker.last_check_time = datetime.now()
            
            # 可选：输出剩余时间警告
            remaining = tracker.get_remaining_minutes()
            if remaining < 10 and remaining > 0:
                logger.warning(f"⚠️ 挂单 #{tracker.order_id} 将在 {remaining:.1f}分钟后过期")
    
    def _cancel_order(self, order_id: int) -> bool:
        """
        取消挂单
        
        Args:
            order_id: 订单ID
            
        Returns:
            bool: 是否成功
        """
        try:
            request = {
                "action": mt5.TRADE_ACTION_REMOVE,
                "order": order_id
            }
            
            result = mt5.order_send(request)
            
            if result.retcode == mt5.TRADE_RETCODE_DONE:
                logger.info(f"✅ 挂单 #{order_id} 取消成功")
                return True
            else:
                logger.error(f"❌ 挂单 #{order_id} 取消失败: {result.comment} "
                           f"(代码: {result.retcode})")
                return False
        
        except Exception as e:
            logger.error(f"❌ 取消挂单异常: {e}")
            return False
    
    def get_status_report(self) -> Dict:
        """获取状态报告"""
        active_orders = [t for t in self.pending_orders.values() if t.is_active]
        
        return {
            'enabled': self.is_running,
            'total_tracked': len(self.pending_orders),
            'active_orders': len(active_orders),
            'default_lifetime_minutes': self.default_lifetime_minutes,
            'check_interval_seconds': self.check_interval,
            'statistics': self.stats.copy(),
            'orders': [
                {
                    'order_id': t.order_id,
                    'symbol': t.symbol,
                    'order_type': t.order_type,
                    'volume': t.volume,
                    'price': t.price,
                    'created_time': t.created_time.strftime('%Y-%m-%d %H:%M:%S'),
                    'expiration_time': t.expiration_time.strftime('%Y-%m-%d %H:%M:%S'),
                    'remaining_minutes': round(t.get_remaining_minutes(), 1),
                    'is_active': t.is_active
                }
                for t in active_orders
            ]
        }
    
    def manual_cancel_order(self, order_id: int) -> bool:
        """
        手动取消挂单
        
        Args:
            order_id: 订单ID
            
        Returns:
            bool: 是否成功
        """
        success = self._cancel_order(order_id)
        
        if success and order_id in self.pending_orders:
            tracker = self.pending_orders[order_id]
            tracker.mark_as_cancelled()
            self.stats['total_cancelled'] += 1
            self.remove_order(order_id)
        
        return success


# 全局实例
smart_pending_manager = None


def initialize_smart_pending_manager(default_lifetime_minutes: int = 60, 
                                     check_interval: int = 30) -> SmartPendingOrderManager:
    """初始化智能挂单管理器"""
    global smart_pending_manager
    smart_pending_manager = SmartPendingOrderManager(default_lifetime_minutes, check_interval)
    return smart_pending_manager
