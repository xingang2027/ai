"""
订单执行模块
负责 MT5 订单的执行、修改和平仓操作

作者：AI Trading System
创建日期：2026-04-03
"""

import MetaTrader5 as mt5
from datetime import datetime
from typing import Optional, Dict, List, Tuple
from enum import Enum

# 日志处理（兼容 loguru 和标准 logging）
try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class OrderType(Enum):
    """订单类型枚举"""
    BUY = mt5.ORDER_TYPE_BUY
    SELL = mt5.ORDER_TYPE_SELL
    BUY_LIMIT = mt5.ORDER_TYPE_BUY_LIMIT
    SELL_LIMIT = mt5.ORDER_TYPE_SELL_LIMIT
    BUY_STOP = mt5.ORDER_TYPE_BUY_STOP
    SELL_STOP = mt5.ORDER_TYPE_SELL_STOP


class OrderExecutor:
    """
    订单执行器类
    提供完整的订单管理功能
    """
    
    def __init__(self, mt5_connector, config: Dict = None, risk_controller=None, pending_manager=None):
        """
        初始化订单执行器
        
        Args:
            mt5_connector: MT5 连接器实例
            config: 订单配置字典
            risk_controller: 风控控制器实例（可选）
            pending_manager: 智能挂单管理器实例（可选）
        """
        self.connector = mt5_connector
        self.config = config or {}
        self.risk_controller = risk_controller  # 风控控制器
        self.pending_manager = pending_manager  # 🎯 新增：智能挂单管理器
        
        # 默认配置
        self.default_deviation = self.config.get('default_deviation', 20)
        self.default_magic = self.config.get('default_magic', 123456)
        self.default_comment = self.config.get('default_comment', 'AI_Bot')
        
        # 动态止损管理器
        from .risk_controller import DynamicStopLossManager
        self.stop_loss_manager = DynamicStopLossManager(self.config)
        
        logger.info("OrderExecutor 初始化完成" + 
                   (" - 已集成风控系统" if risk_controller else ""))
    
    def send_market_order(
        self,
        symbol: str,
        order_type: OrderType,
        volume: float,
        sl: float = 0.0,
        tp: float = 0.0,
        comment: str = None,
        magic: int = None,
        deviation: int = None
    ) -> Optional[Dict]:
        """
        发送市价单（基础版本，不包含风控检查）
        
        Args:
            symbol: 交易品种
            order_type: 订单类型（BUY/SELL）
            volume: 手数
            sl: 止损价格
            tp: 止盈价格
            comment: 订单备注
            magic: EA 标识符
            deviation: 允许的最大滑点（点数）
            
        Returns:
            Dict: 订单执行结果
        """
        try:
            # 获取最新价格
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                logger.error(f"无法获取 {symbol} 的实时价格")
                return None
            
            # 根据订单类型确定价格
            if order_type == OrderType.BUY:
                price = tick.ask
                action_name = "买入"
            elif order_type == OrderType.SELL:
                price = tick.bid
                action_name = "卖出"
            else:
                logger.error(f"不支持的订单类型：{order_type}")
                return None
            
            # 参数验证和修正
            sl = self._validate_stop_loss(order_type, price, sl, symbol)
            tp = self._validate_take_profit(order_type, price, tp, symbol)
            volume = self._validate_volume(volume, symbol)
            
            # 构建订单请求
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": volume,
                "type": order_type.value,
                "price": price,
                "sl": sl,
                "tp": tp,
                "deviation": deviation or self.default_deviation,
                "magic": magic or self.default_magic,
                "comment": comment or self.default_comment,
                "type_time": mt5.ORDER_TIME_GTC,
            }
            
            # 尝试不同的填充模式
            filling_modes = [
                (mt5.ORDER_FILLING_FOK, "FOK"),
                (mt5.ORDER_FILLING_IOC, "IOC"),
                (mt5.ORDER_FILLING_RETURN, "RETURN")
            ]
            
            last_error = None
            for filling_mode, mode_name in filling_modes:
                request["type_filling"] = filling_mode
                logger.debug(f"🔄 尝试填充模式: {mode_name}")
                
                result = mt5.order_send(request)

                # 结果未知时不再重发，避免在订单已被受理的情况下重复开仓
                if result is None:
                    error = mt5.last_error()
                    logger.error(f"❌ 订单发送无返回，放弃重试以避免重复开仓: {error}")
                    return {'success': False, 'error': f'order_send 无返回: {error}', 'retcode': None}

                if result.retcode == mt5.TRADE_RETCODE_DONE:
                    logger.info(f"✅ 订单执行成功 (模式: {mode_name}) - Deal #{result.deal}, Ticket #{result.order}, "
                               f"成交价：{result.price:.2f}")
                    
                    return {
                        'success': True,
                        'deal_id': result.deal,
                        'order_id': result.order,
                        'price': result.price,
                        'volume': volume,
                        'time': datetime.now()
                    }

                last_error = result

                # 只有“成交填充模式不被支持”才换模式重试；
                # 已受理、部分成交、超时等返回码重发会造成重复开仓
                if result.retcode != mt5.TRADE_RETCODE_INVALID_FILL:
                    logger.error(f"❌ 订单失败且不重试: {result.comment} (代码: {result.retcode})")
                    return {
                        'success': False,
                        'error': result.comment,
                        'retcode': result.retcode
                    }

                logger.debug(f"⚠️ 模式 {mode_name} 不被支持，尝试下一种: {result.comment}")
            
            # 所有模式都失败
            logger.error(f"❌ 订单失败：{last_error.comment} (代码：{last_error.retcode})")
            return {
                'success': False,
                'error': last_error.comment,
                'retcode': last_error.retcode
            }
            
        except Exception as e:
            logger.error(f"发送市价单时出错：{e}")
            return {'success': False, 'error': str(e)}
    
    def send_pending_order(
        self,
        symbol: str,
        order_type: OrderType,
        volume: float,
        price: float,
        sl: float = 0.0,
        tp: float = 0.0,
        expiration: datetime = None,
        comment: str = None,
        magic: int = None
    ) -> Optional[Dict]:
        """
        发送挂单（限价单/止损单）
        
        Args:
            symbol: 交易品种
            order_type: 订单类型（BUY_LIMIT/SELL_LIMIT/BUY_STOP/SELL_STOP）
            volume: 手数
            price: 挂单价格
            sl: 止损价格
            tp: 止盈价格
            expiration: 订单过期时间
            comment: 订单备注
            magic: EA 标识符
            
        Returns:
            Dict: 订单执行结果
        """
        try:
            # 验证订单类型
            valid_pending_types = [
                OrderType.BUY_LIMIT, OrderType.SELL_LIMIT,
                OrderType.BUY_STOP, OrderType.SELL_STOP
            ]
            
            if order_type not in valid_pending_types:
                logger.error(f"无效的挂单类型：{order_type}")
                return None
            
            # 参数验证
            volume = self._validate_volume(volume, symbol)
            
            # 构建订单请求
            request = {
                "action": mt5.TRADE_ACTION_PENDING,
                "symbol": symbol,
                "volume": volume,
                "type": order_type.value,
                "price": price,
                "sl": sl,
                "tp": tp,
                "deviation": self.default_deviation,
                "magic": magic or self.default_magic,
                "comment": comment or self.default_comment,
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_RETURN,
            }
            
            # 如果设置了过期时间
            if expiration:
                request["type_time"] = mt5.ORDER_TIME_SPECIFIED
                request["expiration"] = int(expiration.timestamp())
            
            logger.info(f"📤 发送挂单 - {symbol}: {volume}手，挂单价：{price:.2f}, "
                       f"类型：{order_type.name}")
            
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"❌ 挂单失败：{result.comment}")
                return {'success': False, 'error': result.comment}
            
            logger.info(f"✅ 挂单成功 - Order #{result.order}, 价格：{result.price:.2f}")
            
            # 🎯 新增: 如果启用了智能挂单管理器，自动跟踪订单
            if self.pending_manager and expiration is None:
                # 只有未设置过期时间的挂单才需要自动管理
                lifetime_minutes = self.config.get('pending_order_lifetime_minutes', 60)
                self.pending_manager.track_order(
                    order_id=result.order,
                    symbol=symbol,
                    order_type=order_type.name,
                    volume=volume,
                    price=price,
                    lifetime_minutes=lifetime_minutes
                )
                logger.info(f"🔍 已自动跟踪挂单 #{result.order}, 有效期: {lifetime_minutes}分钟")
            
            return {
                'success': True,
                'order_id': result.order,
                'price': result.price,
                'time': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"发送挂单时出错：{e}")
            return {'success': False, 'error': str(e)}
    
    def modify_order(
        self,
        ticket: int,
        sl: float = None,
        tp: float = None,
        price: float = None
    ) -> Optional[Dict]:
        """
        修改现有订单
        
        Args:
            ticket: 订单票号
            sl: 新的止损价格
            tp: 新的止盈价格
            price: 新的价格（仅适用于挂单）
            
        Returns:
            Dict: 修改结果
        """
        try:
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "position": ticket,
            }
            
            if sl is not None:
                request["sl"] = sl
            if tp is not None:
                request["tp"] = tp
            if price is not None:
                request["price"] = price
            
            logger.info(f"✏️ 修改订单 #{ticket} - SL: {sl}, TP: {tp}")
            
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"❌ 修改订单失败：{result.comment}")
                return {'success': False, 'error': result.comment}
            
            logger.info(f"✅ 订单修改成功")
            
            return {'success': True}
            
        except Exception as e:
            logger.error(f"修改订单时出错：{e}")
            return {'success': False, 'error': str(e)}
    
    def close_position(
        self,
        ticket: int,
        volume: float = None,
        deviation: int = None
    ) -> Optional[Dict]:
        """
        平仓
        
        Args:
            ticket: 持仓票号
            volume: 平仓手数（None 表示全部平仓）
            deviation: 允许的滑点
            
        Returns:
            Dict: 平仓结果
        """
        try:
            # 🎯 使用 connector 获取持仓信息
            position = self.connector.get_position_by_ticket(ticket)
            if not position:
                logger.error(f"未找到持仓 #{ticket}")
                return {'success': False, 'error': 'Position not found'}
            
            # 确定平仓方向（与持仓相反）
            if position['type'] == 'BUY':
                close_type = OrderType.SELL
                tick = mt5.symbol_info_tick(position['symbol'])
                if not tick:
                    logger.error(f"无法获取 {position['symbol']} 的价格")
                    return {'success': False, 'error': 'Failed to get price'}
                price = tick.bid
            else:
                close_type = OrderType.BUY
                tick = mt5.symbol_info_tick(position['symbol'])
                if not tick:
                    logger.error(f"无法获取 {position['symbol']} 的价格")
                    return {'success': False, 'error': 'Failed to get price'}
                price = tick.ask
            
            # 如果未指定平仓量，则全部平仓
            if volume is None:
                volume = position['volume']
            
            # 🎯 构建平仓请求 - 必须包含所有必要字段
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": position['symbol'],
                "volume": volume,
                "type": close_type.value,
                "position": ticket,  # 🔑 关键字段：指定要平仓的持仓票号
                "price": price,
                "deviation": deviation or self.default_deviation,
                "magic": position.get('magic', self.default_magic),
                "comment": "Close by API",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,  # IOC: Immediate or Cancel
            }
            
            logger.info(f"📤 平仓 #{ticket} - {position['symbol']} {position['type']}, "
                       f"数量：{volume}手，价格：{price:.2f}")
            logger.debug(f"   请求参数: {request}")
            
            # 🎯 尝试不同的填充模式（类似市价单的处理方式）
            filling_modes = [
                (mt5.ORDER_FILLING_FOK, "FOK"),
                (mt5.ORDER_FILLING_IOC, "IOC"),
                (mt5.ORDER_FILLING_RETURN, "RETURN")
            ]
            
            last_error = None
            for filling_mode, mode_name in filling_modes:
                request["type_filling"] = filling_mode
                logger.debug(f"🔄 尝试平仓填充模式: {mode_name}")
                
                result = mt5.order_send(request)
                
                if result.retcode == mt5.TRADE_RETCODE_DONE:
                    logger.info(f"✅ 平仓成功 (模式: {mode_name}) - Deal #{result.deal}, Ticket #{result.order}")
                    return {
                        'success': True,
                        'deal_id': result.deal,
                        'order_id': result.order,
                        'profit': position.get('profit', 0.0)
                    }
                else:
                    last_error = result
                    logger.debug(f"⚠️ 模式 {mode_name} 失败: {result.comment} (代码: {result.retcode})")
            
            # 所有模式都失败
            logger.error(f"❌ 平仓失败：{last_error.comment} (代码: {last_error.retcode})")
            return {
                'success': False, 
                'error': last_error.comment,
                'retcode': last_error.retcode
            }
            
        except Exception as e:
            logger.error(f"平仓时出错：{e}", exc_info=True)
            return {'success': False, 'error': str(e)}
    
    def close_all_positions(self, symbol: str = None) -> List[Dict]:
        """
        平掉所有持仓
        
        Args:
            symbol: 可选，筛选特定品种
            
        Returns:
            List[Dict]: 各持仓的平仓结果
        """
        positions = self.connector.get_all_positions(symbol)
        
        if not positions:
            logger.info("当前无持仓")
            return []
        
        results = []
        logger.info(f"正在平掉 {len(positions)} 个持仓...")
        
        for pos in positions:
            result = self.close_position(pos['ticket'])
            results.append(result)
            
            if result and result.get('success'):
                logger.info(f"已平仓 #{pos['ticket']} ({pos['symbol']}), 盈亏：${pos['profit']:.2f}")
            else:
                logger.error(f"平仓失败 #{pos['ticket']}: {result.get('error', 'Unknown error')}")
        
        return results
    
    def partial_close(
        self,
        ticket: int,
        close_percentage: float
    ) -> Optional[Dict]:
        """
        部分平仓
        
        Args:
            ticket: 持仓票号
            close_percentage: 平仓比例（0-1）
            
        Returns:
            Dict: 平仓结果
        """
        position = self.connector.get_position_by_ticket(ticket)
        
        if not position:
            logger.error(f"未找到持仓 #{ticket}")
            return None
        
        close_volume = position['volume'] * close_percentage
        
        # 确保不小于最小交易量
        symbol_info = self.connector.get_symbol_info(position['symbol'])
        if symbol_info and close_volume < symbol_info['volume_min']:
            logger.warning(f"平仓量过小，调整为最小交易量：{symbol_info['volume_min']}")
            close_volume = symbol_info['volume_min']
        
        return self.close_position(ticket, close_volume)
    
    # ============================================
    # 辅助方法
    # ============================================
    
    def _validate_stop_loss(
        self,
        order_type: OrderType,
        price: float,
        sl: float,
        symbol: str
    ) -> float:
        """
        验证并修正止损价格
        
        Args:
            order_type: 订单类型
            price: 入场价格
            sl: 原始止损价格
            symbol: 交易品种
            
        Returns:
            float: 修正后的止损价格
        """
        if sl <= 0:
            return 0.0
        
        symbol_info = self.connector.get_symbol_info(symbol)
        if not symbol_info:
            return sl
        
        point = symbol_info['point']
        digits = symbol_info['digits']
        min_sl_distance = 10 * point  # 最小止损距离 10 点
        
        if order_type == OrderType.BUY:
            # 多单止损必须低于入场价
            if sl >= price:
                sl = price - min_sl_distance
        else:
            # 空单止损必须高于入场价
            if sl <= price:
                sl = price + min_sl_distance
        
        # 四舍五入到正确的精度
        sl = round(sl, digits)
        
        return sl
    
    def _validate_take_profit(
        self,
        order_type: OrderType,
        price: float,
        tp: float,
        symbol: str
    ) -> float:
        """
        验证并修正止盈价格
        
        Args:
            order_type: 订单类型
            price: 入场价格
            tp: 原始止盈价格
            symbol: 交易品种
            
        Returns:
            float: 修正后的止盈价格
        """
        if tp <= 0:
            return 0.0
        
        symbol_info = self.connector.get_symbol_info(symbol)
        if not symbol_info:
            return tp
        
        point = symbol_info['point']
        digits = symbol_info['digits']
        min_tp_distance = 10 * point  # 最小止盈距离 10 点
        
        if order_type == OrderType.BUY:
            # 多单止盈必须高于入场价
            if tp <= price:
                tp = price + min_tp_distance
        else:
            # 空单止盈必须低于入场价
            if tp >= price:
                tp = price - min_tp_distance
        
        # 四舍五入到正确的精度
        tp = round(tp, digits)
        
        return tp
    
    def _validate_volume(self, volume: float, symbol: str) -> float:
        """
        验证并修正交易量
        
        Args:
            volume: 原始交易量
            symbol: 交易品种
            
        Returns:
            float: 修正后的交易量
        """
        symbol_info = self.connector.get_symbol_info(symbol)
        if not symbol_info:
            return volume
        
        min_vol = symbol_info['volume_min']
        max_vol = symbol_info['volume_max']
        step = symbol_info['volume_step']
        
        # 限制在最小和最大之间
        volume = max(min_vol, min(volume, max_vol))
        
        # 调整为步长的整数倍
        volume = round(volume / step) * step
        
        logger.debug(f"修正后的交易量：{volume}手（min={min_vol}, max={max_vol}, step={step}）")
        
        return volume
    
    def calculate_risk_reward_ratio(
        self,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        order_type: OrderType
    ) -> float:
        """
        计算盈亏比
        
        Args:
            entry_price: 入场价格
            sl_price: 止损价格
            tp_price: 止盈价格
            order_type: 订单类型
            
        Returns:
            float: 盈亏比
        """
        if order_type == OrderType.BUY:
            risk = entry_price - sl_price
            reward = tp_price - entry_price
        else:
            risk = sl_price - entry_price
            reward = entry_price - tp_price
        
        if risk <= 0 or reward <= 0:
            return 0.0
        
        return reward / risk
    
    # ============================================
    # 高级集成方法（带风控检查）
    # ============================================
    
    def open_position_with_risk_control(
        self,
        symbol: str,
        order_type: OrderType,
        entry_price: float = None,
        stop_loss_price: float = None,
        take_profit_price: float = None,
        risk_percent: float = None,
        comment: str = None
    ) -> Optional[Dict]:
        """
        开仓（集成风控系统的高级方法）
        
        Args:
            symbol: 交易品种
            order_type: 订单类型（BUY/SELL）
            entry_price: 入场价格（可选，默认使用市价）
            stop_loss_price: 止损价格
            take_profit_price: 止盈价格
            risk_percent: 风险百分比（可选，默认使用配置值）
            comment: 订单备注
            
        Returns:
            Dict: 订单执行结果
        """
        try:
            # 1. 风控检查
            if self.risk_controller:
                current_equity = self.connector.get_account_info()['equity']
                allowed, reason = self.risk_controller.check_trading_permission(current_equity)
                
                if not allowed:
                    logger.error(f"❌ 风控禁止开仓：{reason}")
                    return {
                        'success': False,
                        'error': f'Risk control blocked: {reason}',
                        'blocked_by_risk': True
                    }
            
            # 2. 获取账户信息
            account_info = self.connector.get_account_info()
            if not account_info:
                logger.error("无法获取账户信息")
                return {'success': False, 'error': 'Failed to get account info'}
            
            balance = account_info['balance']
            
            # 3. 计算建议仓位（如果有止损）
            if stop_loss_price and self.risk_controller:
                volume = self.risk_controller.calculate_suggested_position(
                    account_balance=balance,
                    entry_price=entry_price or (self.connector.get_current_prices([symbol])[symbol]['ask'] if order_type == OrderType.BUY else self.connector.get_current_prices([symbol])[symbol]['bid']),
                    stop_loss_price=stop_loss_price
                )
                logger.info(f"📊 基于风控计算的仓位：{volume:.2f}手")
            else:
                # 使用固定手数（需要外部提供）
                volume = self.config.get('default_volume', 0.01)
                logger.warning(f"⚠️ 未提供止损或使用固定手数：{volume:.2f}手")
            
            # 4. 验证止损止盈
            if entry_price:
                sl = self._validate_stop_loss(order_type, entry_price, stop_loss_price or 0.0, symbol)
                tp = self._validate_take_profit(order_type, entry_price, take_profit_price or 0.0, symbol)
            else:
                sl = stop_loss_price or 0.0
                tp = take_profit_price or 0.0
            
            # 5. 发送订单
            result = self.send_market_order(
                symbol=symbol,
                order_type=order_type,
                volume=volume,
                sl=sl,
                tp=tp,
                comment=comment or f"AI_Trade_{datetime.now().strftime('%H%M%S')}"
            )
            
            # 6. 如果成功，增加交易计数
            if result and result.get('success') and self.risk_controller:
                self.risk_controller.increment_trade_count()
                logger.info(f"✅ 交易计数 +1 = {self.risk_controller.state['trade_count']}")
            
            return result
            
        except Exception as e:
            logger.error(f"开仓时出错：{e}")
            return {'success': False, 'error': str(e)}
    
    def update_trailing_stop(self, ticket: int) -> Optional[Dict]:
        """
        更新移动止损
        
        Args:
            ticket: 持仓票号
            
        Returns:
            Dict: 更新结果
        """
        try:
            position = self.connector.get_position_by_ticket(ticket)
            if not position:
                logger.error(f"未找到持仓 #{ticket}")
                return None
            
            symbol = position['symbol']
            position_type = position['type']
            entry_price = position['price_open']
            current_price = position['price_current']
            
            # 获取 ATR
            atr = None
            try:
                # 这里可以添加 ATR 计算逻辑
                # 暂时简化处理
                pass
            except:
                pass
            
            # 计算动态止损
            new_sl = self.stop_loss_manager.calculate_stop_loss(
                position_type=position_type,
                entry_price=entry_price,
                current_price=current_price,
                atr=atr,
                highest_price=current_price,  # 简化处理
                lowest_price=current_price
            )
            
            if new_sl:
                # 检查是否需要更新
                should_update = False
                
                if position_type == 'BUY':
                    # 多单：新止损应该高于旧止损
                    if position['sl'] <= 0 or new_sl > position['sl']:
                        should_update = True
                else:
                    # 空单：新止损应该低于旧止损
                    if position['sl'] <= 0 or new_sl < position['sl']:
                        should_update = True
                
                if should_update:
                    result = self.modify_order(ticket, sl=new_sl)
                    if result and result.get('success'):
                        logger.info(f"✅ 移动止损已更新 #{ticket}: SL={new_sl:.2f}")
                        return result
                    else:
                        logger.warning(f"⚠️ 移动止损更新失败 #{ticket}")
                else:
                    logger.debug(f"ℹ️ 无需更新移动止损 #{ticket}")
            
            return None
            
        except Exception as e:
            logger.error(f"更新移动止损时出错：{e}")
            return None
    
    def close_position_with_pnl_check(
        self,
        ticket: int,
        min_profit: float = 0.0
    ) -> Optional[Dict]:
        """
        平仓并检查盈亏
        
        Args:
            ticket: 持仓票号
            min_profit: 最小盈利要求（负数表示可接受亏损）
            
        Returns:
            Dict: 平仓结果
        """
        position = self.connector.get_position_by_ticket(ticket)
        if not position:
            logger.error(f"未找到持仓 #{ticket}")
            return None
        
        # 检查当前盈亏
        current_profit = position.get('profit', 0.0)
        
        if current_profit < min_profit:
            logger.warning(f"⚠️ 当前盈亏 ${current_profit:.2f} 未达到最小要求 ${min_profit:.2f}")
            return {
                'success': False,
                'error': f'Profit ${current_profit:.2f} < required ${min_profit:.2f}',
                'current_profit': current_profit
            }
        
        # 执行平仓
        result = self.close_position(ticket)
        
        if result and result.get('success'):
            logger.info(f"✅ 平仓成功 #{ticket}, 盈亏：${result.get('profit', 0.0):.2f}")
        
        return result
