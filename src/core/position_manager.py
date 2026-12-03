"""
持仓管理器 - 支持分批止盈和移动止损
负责跟踪所有持仓的状态，自动执行分批平仓
"""

from typing import Dict, List, Optional
from datetime import datetime
import threading
import time
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

import MetaTrader5 as mt5


class PositionTracker:
    """单个持仓的跟踪器"""
    
    def __init__(self, ticket: int, symbol: str, volume: float, 
                 entry_price: float, direction: str, sl: float, tp: float):
        self.ticket = ticket
        self.symbol = symbol
        self.initial_volume = volume
        self.remaining_volume = volume
        self.entry_price = entry_price
        self.direction = direction  # 'BUY' or 'SELL'
        self.current_sl = sl
        self.current_tp = tp
        
        # 分批止盈状态
        self.completed_levels = []  # 已完成的止盈级别
        self.is_closed = False
        
        # 时间戳
        self.open_time = datetime.now()
        self.last_update = datetime.now()
    
    def calculate_profit_points(self, current_price: float) -> float:
        """计算当前盈利点数"""
        if self.direction == 'BUY':
            return (current_price - self.entry_price) / 0.01
        else:  # SELL
            return (self.entry_price - current_price) / 0.01
    
    def update_state(self, remaining_volume: float, new_sl: float = None):
        """更新持仓状态"""
        self.remaining_volume = remaining_volume
        if new_sl:
            self.current_sl = new_sl
        self.last_update = datetime.now()
    
    def mark_level_completed(self, level: int):
        """标记某个止盈级别已完成"""
        if level not in self.completed_levels:
            self.completed_levels.append(level)
            logger.info(f"✅ 持仓 #{self.ticket} 完成第 {level} 级止盈")
    
    def close_position(self):
        """标记持仓已完全平仓"""
        self.is_closed = True
        self.remaining_volume = 0
        logger.info(f"🔒 持仓 #{self.ticket} 已完全平仓")


class PartialTakeProfitManager:
    """
    分批止盈管理器
    
    功能：
    - 监控所有持仓的盈利情况
    - 达到目标时自动部分平仓
    - 移动止损到保本或追踪
    """
    
    def __init__(self, config: Dict, mt5_connector=None, adaptive_manager=None):
        # 🎯 修复: 从 risk 配置中获取 partial_take_profit
        # config 现在是完整的 config_cache，包含 mt5, risk, strategy 键
        if isinstance(config, dict):
            risk_config = config.get('risk', {})
            self.config = risk_config.get('partial_take_profit', {}) if isinstance(risk_config, dict) else {}
            # 🎯 新增: 读取 trailing_stop 配置
            self.trailing_config = risk_config.get('trailing_stop', {}) if isinstance(risk_config, dict) else {}
            # 🎯 新增: 读取动态第一止盈目标配置
            self.dynamic_first_target_config = risk_config.get('partial_take_profit', {}).get('dynamic_first_target', {}) if isinstance(risk_config, dict) else {}
        else:
            self.config = {}
            self.trailing_config = {}
            self.dynamic_first_target_config = {}
        
        # 🎯 新增: 自适应策略管理器
        self.adaptive_manager = adaptive_manager

        # 🎯 风控控制器引用（用于记录交易结果）
        self._risk_controller = None
        
        self.enabled = self.config.get('enabled', True)
        self.check_interval = self.config.get('check_interval', 10)  # 秒
        
        # 分批止盈级别配置
        self.levels = self.config.get('levels', [])
        
        # 🎯 新增: 动态第一止盈目标配置
        self.dynamic_first_target_enabled = self.dynamic_first_target_config.get('enabled', True)
        self.dynamic_min_points = self.dynamic_first_target_config.get('min_points', 700)
        self.dynamic_max_points = self.dynamic_first_target_config.get('max_points', 1000)
        self.dynamic_atr_multiplier = self.dynamic_first_target_config.get('atr_multiplier', 2.5)
        
        # 🎯 新增: 从配置读取移动止损参数
        self.trailing_enabled = self.trailing_config.get('enabled', False)
        self.trailing_distance_points = self.trailing_config.get('trailing_distance_points', 250)
        self.trailing_step_size = self.trailing_config.get('step_size_points', 50)
        self.trailing_activation_points = self.trailing_config.get('activation_points', 1000)
        
        # MT5 连接器
        self.mt5_connector = mt5_connector
        
        # 持仓跟踪字典 {ticket: PositionTracker}
        self.positions: Dict[int, PositionTracker] = {}
        
        # 监控线程
        self.monitor_thread = None
        self.is_running = False
        
        logger.info(f"📊 分批止盈管理器初始化完成（{len(self.levels)}个级别）")
        logger.info(f"   配置: enabled={self.enabled}, check_interval={self.check_interval}秒")
        logger.info(f"   动态第一止盈: enabled={self.dynamic_first_target_enabled}, "
                   f"范围={self.dynamic_min_points}-{self.dynamic_max_points}点, ATR倍数={self.dynamic_atr_multiplier}x")
        logger.info(f"   移动止损: enabled={self.trailing_enabled}, distance={self.trailing_distance_points}点, "
                   f"step={self.trailing_step_size}点, activation={self.trailing_activation_points}点")
        
        if self.adaptive_manager:
            logger.info(f"   🤖 自适应策略管理: 已启用")
        # 🎯 注释掉级别详情打印，避免KeyError
        # if self.levels:
        #     try:
        #         for level in self.levels:
        #             logger.info(f"   级别{level['level']}: {level['profit_points']}点 -> 平仓{level['close_percentage']}%")
        #     except KeyError as e:
        #         logger.error(f"❌ 级别配置错误: 缺少键 {e}")
        #         logger.error(f"   当前级别配置: {self.levels}")
    
    def start_monitoring(self):
        """启动监控线程"""
        if not self.enabled:
            logger.warning("⚠️ 分批止盈已禁用")
            return
        
        if self.is_running:
            logger.warning("⚠️ 监控已在运行")
            return
        
        self.is_running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("🚀 分批止盈监控已启动")
    
    def stop_monitoring(self):
        """停止监控线程"""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("🛑 分批止盈监控已停止")
    
    def add_position(self, ticket: int, symbol: str, volume: float,
                     entry_price: float, direction: str, sl: float, tp: float):
        """添加新持仓到跟踪列表"""
        tracker = PositionTracker(ticket, symbol, volume, entry_price, direction, sl, tp)
        
        # 🎯 新增: 计算动态第一止盈目标
        if self.dynamic_first_target_enabled and len(self.levels) > 0:
            dynamic_target = self._calculate_dynamic_first_target(symbol)
            if dynamic_target:
                # 更新第一级别的止盈目标
                self.levels[0]['profit_points'] = dynamic_target
                logger.info(f"🎯 动态第一止盈目标: {dynamic_target}点 (基于波动率)")
        
        self.positions[ticket] = tracker
        logger.info(f"📝 开始跟踪持仓 #{ticket} ({symbol} {direction} {volume}手)")
    
    def remove_position(self, ticket: int):
        """移除已平仓的持仓"""
        if ticket in self.positions:
            del self.positions[ticket]
            logger.info(f"🗑️ 移除持仓跟踪 #{ticket}")
    
    def _calculate_dynamic_first_target(self, symbol: str) -> Optional[int]:
        """
        基于波动率计算动态第一止盈目标
        
        Args:
            symbol: 交易品种
            
        Returns:
            int: 动态计算的止盈点数，失败返回None
        """
        try:
            # 获取ATR值（使用14周期）
            import MetaTrader5 as mt5
            rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, 100)
            
            if rates is None or len(rates) < 14:
                logger.warning(f"⚠️ 无法获取 {symbol} 的历史数据计算ATR")
                return None
            
            # 计算TR (True Range)
            high = rates['high']
            low = rates['low']
            close = rates['close']
            
            tr_values = []
            for i in range(1, len(rates)):
                tr1 = high[i] - low[i]
                tr2 = abs(high[i] - close[i-1])
                tr3 = abs(low[i] - close[i-1])
                tr = max(tr1, tr2, tr3)
                tr_values.append(tr)
            
            # 计算ATR (14周期平均)
            atr = sum(tr_values[-14:]) / 14
            
            # 将ATR转换为点数
            point = mt5.symbol_info(symbol).point
            atr_points = atr / point
            
            # 基于ATR计算动态目标
            dynamic_target = int(atr_points * self.dynamic_atr_multiplier)
            
            # 限制在配置范围内
            dynamic_target = max(self.dynamic_min_points, min(dynamic_target, self.dynamic_max_points))
            
            logger.info(f"📊 ATR计算: ATR={atr:.2f} ({atr_points:.0f}点), "
                       f"倍数={self.dynamic_atr_multiplier}x, "
                       f"动态目标={dynamic_target}点 (范围: {self.dynamic_min_points}-{self.dynamic_max_points})")
            
            return dynamic_target
            
        except Exception as e:
            logger.error(f"❌ 计算动态第一止盈目标失败: {e}")
            return None
    
    def _monitor_loop(self):
        """监控循环（后台线程）"""
        logger.info("🔄 分批止盈监控循环启动")

        while self.is_running:
            try:
                # 🎯 新增: 检查并更新自适应策略
                if self.adaptive_manager:
                    switched = self.adaptive_manager.check_and_switch_strategy()
                    if switched:
                        # 策略切换后，重新加载配置
                        self._reload_config_from_adaptive()

                # 🎯 检测已平仓的持仓并记录交易结果
                self._check_closed_positions()

                self._check_all_positions()
                time.sleep(self.check_interval)
            except Exception as e:
                logger.error(f"❌ 监控循环错误: {e}")
                time.sleep(self.check_interval)
    
    def _reload_config_from_adaptive(self):
        """从自适应管理器重新加载配置"""
        if not self.adaptive_manager:
            return
        
        new_config = self.adaptive_manager.get_current_config()
        
        # 更新分批止盈配置
        self.config = new_config.get('partial_take_profit', {})
        self.levels = self.config.get('levels', [])
        self.check_interval = self.config.get('check_interval', 10)
        
        # 🎯 新增: 更新动态第一止盈配置
        self.dynamic_first_target_config = self.config.get('dynamic_first_target', {})
        self.dynamic_first_target_enabled = self.dynamic_first_target_config.get('enabled', True)
        self.dynamic_min_points = self.dynamic_first_target_config.get('min_points', 700)
        self.dynamic_max_points = self.dynamic_first_target_config.get('max_points', 1000)
        self.dynamic_atr_multiplier = self.dynamic_first_target_config.get('atr_multiplier', 2.5)
        
        # 更新移动止损配置
        self.trailing_config = new_config.get('trailing_stop', {})
        self.trailing_enabled = self.trailing_config.get('enabled', False)
        self.trailing_distance_points = self.trailing_config.get('trailing_distance_points', 250)
        self.trailing_step_size = self.trailing_config.get('step_size_points', 50)
        
        logger.info(f"✅ 配置已更新: {len(self.levels)}个级别, "
                   f"动态第一止盈={self.dynamic_first_target_enabled}, "
                   f"移动止损={self.trailing_distance_points}点")
    
    def _check_closed_positions(self):
        """🎯 检测已被 MT5 自动平仓（SL/TP）的持仓，记录交易结果到风控系统"""
        if not self.positions:
            return

        try:
            # 获取当前 MT5 活跃持仓
            active_positions = mt5.positions_get()
            if active_positions is None:
                # 查询失败不能等同于“无持仓”，否则会把在持仓位误判为已平仓
                logger.warning(f"⚠️ 查询券商持仓失败，跳过本轮平仓检测: {mt5.last_error()}")
                return

            active_tickets = {pos.ticket for pos in active_positions}

            # 检查我们跟踪的持仓是否还在 MT5 中
            for ticket, tracker in list(self.positions.items()):
                if tracker.is_closed:
                    # 已关闭的跟踪器直接清理，避免字典长期只增不减
                    self.remove_position(ticket)
                    continue

                if ticket not in active_tickets:
                    # 持仓已被 MT5 自动平仓（SL/TP 触发）
                    logger.info(f"📋 检测到持仓 #{ticket} 已被平仓")

                    # 从 MT5 历史记录中汇总净盈亏（含手续费与隔夜利息）
                    profit = 0.0
                    profit_known = False
                    try:
                        from datetime import datetime, timedelta
                        from_time = datetime.now() - timedelta(days=7)
                        deals = mt5.history_deals_get(from_time, datetime.now())
                        if deals:
                            for deal in deals:
                                if deal.position_id != ticket:
                                    continue
                                if getattr(deal, 'entry', None) == mt5.DEAL_ENTRY_IN:
                                    continue
                                profit += deal.profit + deal.commission + deal.swap
                                profit_known = True
                    except Exception as e:
                        logger.warning(f"⚠️ 获取平仓历史记录失败: {e}")

                    if not profit_known:
                        # 拿不到平仓明细时不臆断盈亏，避免污染连续亏损统计
                        logger.warning(f"⚠️ 持仓 #{ticket} 未取得平仓明细，跳过盈亏回传")
                    else:
                        is_profit = profit > 0
                        logger.info(f"📊 持仓 #{ticket} 平仓结果: {'盈利' if is_profit else '亏损'} ${profit:.2f}")

                        # 通知风控系统记录交易结果
                        if self._risk_controller and hasattr(self._risk_controller, 'record_trade_result'):
                            self._risk_controller.record_trade_result(is_profit=is_profit, profit_amount=profit)
                            logger.info(f"✅ 已通知风控系统记录交易结果 (连续亏损: {self._risk_controller.state.get('consecutive_losses', 0)})")

                    # 移出跟踪字典，避免字典只增不减
                    self.remove_position(ticket)

        except Exception as e:
            logger.error(f"❌ 检测平仓持仓失败: {e}")

    def _check_all_positions(self):
        """检查所有持仓的分批止盈条件"""
        if not self.positions:
            return
        
        logger.debug(f"🔍 检查 {len(self.positions)} 个持仓...")
        
        for ticket, tracker in list(self.positions.items()):
            if tracker.is_closed:
                continue
            
            try:
                self._check_single_position(tracker)
            except Exception as e:
                logger.error(f"❌ 检查持仓 #{ticket} 失败: {e}")
    
    def _check_single_position(self, tracker: PositionTracker):
        """检查单个持仓"""
        # 获取当前价格
        tick = mt5.symbol_info_tick(tracker.symbol)
        if not tick:
            logger.warning(f"⚠️ 无法获取 {tracker.symbol} 的价格信息")
            return
        
        current_price = tick.ask if tracker.direction == 'BUY' else tick.bid
        profit_points = tracker.calculate_profit_points(current_price)
        
        # 🎯 详细日志：每次检查都输出
        logger.info(f"💰 持仓 #{tracker.ticket}: 盈利={profit_points:.0f}点 "
                   f"(当前价{current_price:.2f}, 入场{tracker.entry_price:.2f})")
        
        # 首先检查是否需要移动止损（对于已完成部分止盈的持仓）
        if tracker.completed_levels:
            self._check_trailing_stop_for_active_position(tracker, current_price)
        
        # 检查每个止盈级别
        for level_config in self.levels:
            level = level_config['level']
            
            # 跳过已完成的级别
            if level in tracker.completed_levels:
                continue
            
            target_points = level_config.get('profit_points')
            if target_points is None:
                # 该级别未设点数目标（由移动止损接管剩余仓位），跳过
                continue
            
            # 检查是否达到目标
            if profit_points >= target_points:
                logger.info(f"🎯 持仓 #{tracker.ticket} 达到第 {level} 级止盈目标 "
                           f"(盈利: {profit_points:.0f}点, 目标: {target_points}点)")
                
                # 执行部分平仓
                self._execute_partial_close(tracker, level_config, current_price)
                
                # 标记级别完成
                tracker.mark_level_completed(level)
                
                # 如果这是最后一个级别，标记为完全平仓
                if level == self.levels[-1]['level']:
                    tracker.close_position()
            else:
                logger.debug(f"   ⏳ 级别{level}: {profit_points:.0f}/{target_points}点 "
                           f"(差{target_points - profit_points:.0f}点)")
    
    def _check_trailing_stop_for_active_position(self, tracker: PositionTracker, 
                                                  current_price: float):
        """对活跃持仓检查移动止损"""
        try:
            # 🎯 修复: 检查是否启用移动止损
            if not self.trailing_enabled:
                return
            
            # 只在有剩余仓位时检查
            if tracker.remaining_volume <= 0:
                return
            
            point = mt5.symbol_info(tracker.symbol).point
            
            # 🎯 根据已完成的级别决定追踪距离（从配置读取基础值）
            base_distance = self.trailing_distance_points * point
            step_size = self.trailing_step_size * point
            
            if tracker.completed_levels:
                max_level = max(tracker.completed_levels)
                
                # 🎯 根据完成级别调整追踪距离
                if max_level >= 3:
                    # 第三级后：紧密追踪（配置的75%）
                    trailing_distance = base_distance * 0.6
                elif max_level >= 2:
                    # 第二级后：正常追踪（配置的80%）
                    trailing_distance = base_distance * 0.8
                else:
                    # 第一级后：宽松追踪（配置的100%）
                    trailing_distance = base_distance
            else:
                # 🎯 新增: 未完成任何止盈级别时，使用较宽松的追踪距离(配置的2倍)
                # 这样可以保护大额利润，同时给价格波动留出空间
                trailing_distance = base_distance * 2.0
            
            # 计算新的止损价格
            if tracker.direction == 'BUY':
                new_sl = current_price - trailing_distance
                # 只向上移动，且至少移动一个步长
                if new_sl > tracker.current_sl + step_size:
                    success = self._modify_position_sl_tp(
                        tracker.ticket,
                        tracker.symbol,
                        new_sl,
                        tracker.current_tp
                    )
                    if success:
                        tracker.update_state(tracker.remaining_volume, new_sl)
                        logger.info(f"🔄 移动止损 (BUY): {tracker.current_sl:.2f} → {new_sl:.2f} "
                                   f"(距离: {trailing_distance/point:.0f}点, 级别:{len(tracker.completed_levels)})")
            else:  # SELL
                new_sl = current_price + trailing_distance
                # 只向下移动，且至少移动一个步长
                if new_sl < tracker.current_sl - step_size:
                    success = self._modify_position_sl_tp(
                        tracker.ticket,
                        tracker.symbol,
                        new_sl,
                        tracker.current_tp
                    )
                    if success:
                        tracker.update_state(tracker.remaining_volume, new_sl)
                        logger.info(f"🔄 移动止损 (SELL): {tracker.current_sl:.2f} → {new_sl:.2f} "
                                   f"(距离: {trailing_distance/point:.0f}点, 级别:{len(tracker.completed_levels)})")
        
        except Exception as e:
            logger.error(f"❌ 移动止损检查失败: {e}")
    
    def _execute_partial_close(self, tracker: PositionTracker, 
                               level_config: Dict, current_price: float):
        """执行部分平仓"""
        try:
            close_percentage = level_config['close_percentage'] / 100.0
            close_volume = round(tracker.remaining_volume * close_percentage, 2)
            
            logger.info(f"📤 准备部分平仓: 持仓 #{tracker.ticket}, "
                       f"剩余{tracker.remaining_volume}手, 平仓比例{close_percentage*100:.0f}%, "
                       f"平仓手数{close_volume}手")
            
            if close_volume < 0.01:
                logger.warning(f"⚠️ 平仓手数过小: {close_volume}")
                return
            
            logger.info(f"📤 执行部分平仓: 持仓 #{tracker.ticket}, "
                       f"平仓 {close_volume}手 ({close_percentage*100:.0f}%)")
            
            # 执行平仓订单
            result = self._close_partial_position(
                tracker.ticket,
                tracker.symbol,
                close_volume,
                tracker.direction,
                current_price
            )
            
            if result and result.get('success'):
                # 更新剩余仓位
                remaining = round(tracker.remaining_volume - close_volume, 2)
                tracker.update_state(remaining)
                
                logger.info(f"✅ 部分平仓成功: 剩余 {remaining}手")
                
                # 处理止损调整
                self._adjust_stop_loss(tracker, level_config, current_price)
            else:
                logger.error(f"❌ 部分平仓失败: {result}")
                logger.error(f"   持仓信息: #{tracker.ticket}, {tracker.symbol}, "
                           f"{tracker.direction}, {close_volume}手 @ {current_price:.2f}")
        
        except Exception as e:
            logger.error(f"❌ 执行部分平仓失败: {e}", exc_info=True)
    
    def _close_partial_position(self, ticket: int, symbol: str, 
                                volume: float, direction: str, 
                                current_price: float) -> Optional[Dict]:
        """执行部分平仓订单"""
        try:
            # 确定平仓方向（与开仓相反）
            if direction == 'BUY':
                order_type = mt5.ORDER_TYPE_SELL
                price = current_price
            else:  # SELL
                order_type = mt5.ORDER_TYPE_BUY
                price = current_price
            
            # 🎯 构建平仓请求
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": volume,
                "type": order_type,
                "position": ticket,
                "price": price,
                "deviation": 20,
                "magic": 0,
                "comment": f"Partial_TP_{datetime.now().strftime('%H%M%S')}",
                "type_time": mt5.ORDER_TIME_GTC,
            }
            
            # 🎯 尝试不同的填充模式（类似市价单和平仓的处理方式）
            filling_modes = [
                (mt5.ORDER_FILLING_FOK, "FOK"),
                (mt5.ORDER_FILLING_IOC, "IOC"),
                (mt5.ORDER_FILLING_RETURN, "RETURN")
            ]
            
            last_error = None
            for filling_mode, mode_name in filling_modes:
                request["type_filling"] = filling_mode
                logger.debug(f"🔄 尝试分批止盈填充模式: {mode_name}")
                
                result = mt5.order_send(request)
                
                if result.retcode == mt5.TRADE_RETCODE_DONE:
                    logger.info(f"✅ 部分平仓成功 (模式: {mode_name}) - Deal #{result.deal}")
                    return {'success': True, 'deal_id': result.deal}
                else:
                    last_error = result
                    logger.debug(f"⚠️ 模式 {mode_name} 失败: {result.comment} (代码: {result.retcode})")
            
            # 所有模式都失败
            logger.error(f"❌ 部分平仓失败: {last_error.comment} (代码: {last_error.retcode})")
            return {'success': False, 'error': last_error.comment, 'retcode': last_error.retcode}
        
        except Exception as e:
            logger.error(f"❌ 平仓订单异常: {e}")
            return {'success': False, 'error': str(e)}
    
    def _adjust_stop_loss(self, tracker: PositionTracker, 
                         level_config: Dict, current_price: float):
        """调整止损（移动到保本或启用移动止损）"""
        try:
            new_sl = None
            new_tp = tracker.current_tp
            
            # 第一级别：移动到保本
            if level_config.get('move_sl_to_breakeven'):
                point = mt5.symbol_info(tracker.symbol).point
                if tracker.direction == 'BUY':
                    new_sl = tracker.entry_price + 10 * point  # 略高于入场价（10点缓冲）
                else:
                    new_sl = tracker.entry_price - 10 * point  # 略低于入场价
                
                logger.info(f"🔄 移动止损到保本: {tracker.current_sl:.2f} → {new_sl:.2f}")
            
            # 后续级别：启用移动止损
            elif level_config.get('trail_remaining'):
                # 计算新的追踪止损
                point = mt5.symbol_info(tracker.symbol).point
                trailing_distance = 200 * point  # 200点追踪距离
                
                if tracker.direction == 'BUY':
                    new_sl = current_price - trailing_distance
                else:
                    new_sl = current_price + trailing_distance
                
                # 确保新止损比当前止损更有利
                if tracker.direction == 'BUY' and new_sl <= tracker.current_sl:
                    logger.debug(f"⚠️ 新止损不利，跳过更新")
                    return
                elif tracker.direction == 'SELL' and new_sl >= tracker.current_sl:
                    logger.debug(f"⚠️ 新止损不利，跳过更新")
                    return
                
                logger.info(f"🔄 启用移动止损: {tracker.current_sl:.2f} → {new_sl:.2f}")
            
            # 最后级别：完全使用移动止损
            elif level_config.get('use_trailing_stop'):
                point = mt5.symbol_info(tracker.symbol).point
                trailing_distance = 150 * point  # 150点追踪距离（更紧密）
                
                if tracker.direction == 'BUY':
                    new_sl = current_price - trailing_distance
                else:
                    new_sl = current_price + trailing_distance
                
                if tracker.direction == 'BUY' and new_sl <= tracker.current_sl:
                    return
                elif tracker.direction == 'SELL' and new_sl >= tracker.current_sl:
                    return
                
                logger.info(f"🔄 紧密追踪止损: {tracker.current_sl:.2f} → {new_sl:.2f}")
            
            # 执行止损修改
            if new_sl and abs(new_sl - tracker.current_sl) > 0.01:  # 变化超过0.01才修改
                success = self._modify_position_sl_tp(
                    tracker.ticket,
                    tracker.symbol,
                    new_sl,
                    new_tp
                )
                
                if success:
                    tracker.update_state(tracker.remaining_volume, new_sl)
                    logger.info(f"✅ 止损修改成功")
                else:
                    logger.error(f"❌ 止损修改失败")
            
        except Exception as e:
            logger.error(f"❌ 调整止损失败: {e}", exc_info=True)
    
    def _modify_position_sl_tp(self, ticket: int, symbol: str, 
                               new_sl: float, new_tp: float) -> bool:
        """
        修改持仓的止损和止盈
        
        Args:
            ticket: 持仓票据号
            symbol: 交易品种
            new_sl: 新止损价格
            new_tp: 新止盈价格
            
        Returns:
            bool: 是否成功
        """
        try:
            # 构建修改请求
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "symbol": symbol,
                "sl": new_sl,
                "tp": new_tp,
                "position": ticket,
            }
            
            # 发送修改请求
            result = mt5.order_send(request)
            
            if result.retcode == mt5.TRADE_RETCODE_DONE:
                logger.info(f"✅ 持仓 #{ticket} SL/TP 修改成功 - "
                           f"SL: {new_sl:.2f}, TP: {new_tp:.2f}")
                return True
            else:
                logger.error(f"❌ 持仓 #{ticket} SL/TP 修改失败: "
                            f"{result.comment} (代码: {result.retcode})")
                return False
        
        except Exception as e:
            logger.error(f"❌ 修改 SL/TP 异常: {e}")
            return False
    
    def get_status_report(self) -> Dict:
        """获取状态报告"""
        active_positions = [p for p in self.positions.values() if not p.is_closed]
        
        return {
            'enabled': self.enabled,
            'total_tracked': len(self.positions),
            'active_positions': len(active_positions),
            'completed_levels': sum(len(p.completed_levels) for p in active_positions),
            'positions': [
                {
                    'ticket': p.ticket,
                    'symbol': p.symbol,
                    'direction': p.direction,
                    'entry_price': p.entry_price,
                    'remaining_volume': p.remaining_volume,
                    'completed_levels': p.completed_levels,
                    'profit_points': 0  # 需要实时计算
                }
                for p in active_positions
            ]
        }


# 全局实例
partial_tp_manager = None


def initialize_partial_tp_manager(config: Dict, mt5_connector=None, adaptive_manager=None):
    """初始化分批止盈管理器"""
    global partial_tp_manager
    partial_tp_manager = PartialTakeProfitManager(config, mt5_connector, adaptive_manager)
    
    # 🎯 关键修复: 加载 MT5 中的现有持仓
    if mt5_connector:
        try:
            positions = mt5.positions_get()
            
            if positions:
                logger.info(f"📊 发现 {len(positions)} 个现有持仓，正在加载到监控系统...")
                
                loaded_count = 0
                for pos in positions:
                    try:
                        # 确定方向
                        direction = 'BUY' if pos.type == 0 else 'SELL'
                        
                        # 添加到监控
                        partial_tp_manager.add_position(
                            ticket=pos.ticket,
                            symbol=pos.symbol,
                            volume=pos.volume,
                            entry_price=pos.price_open,
                            direction=direction,
                            sl=pos.sl if pos.sl > 0 else 0,
                            tp=pos.tp if pos.tp > 0 else 0
                        )
                        loaded_count += 1
                        
                        logger.info(f"   ✅ 已加载持仓 #{pos.ticket}: {pos.symbol} {direction} "
                                  f"{pos.volume}手 @ {pos.price_open:.2f}")
                    except Exception as e:
                        logger.warning(f"   ⚠️ 加载持仓 #{pos.ticket} 失败: {e}")
                
                logger.info(f"✅ 成功加载 {loaded_count}/{len(positions)} 个现有持仓")
            else:
                logger.info("ℹ️ 当前无现有持仓")
        except Exception as e:
            logger.warning(f"⚠️ 加载现有持仓失败: {e}")
    
    return partial_tp_manager


def get_partial_tp_manager():
    """获取全局实例"""
    return partial_tp_manager
