"""
风险管理系统核心模块
实现日内风险控制、动态止损和仓位管理

作者：AI Trading System
创建日期：2026-04-03
"""

from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple, List
from enum import Enum

# 日志处理（兼容 loguru 和标准 logging）
try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    """风险等级"""
    NORMAL = "NORMAL"              # 正常
    WARNING = "WARNING"            # 预警
    DANGER = "DANGER"              # 危险
    FORCED_LIQUIDATION = "FORCE_LIQUIDATION"  # 强制平仓


class DailyRiskController:
    """
    日内风险控制核心类
    实现日盈利目标、日最大回撤和强平机制
    """
    
    def __init__(self, config: Dict, initial_capital: float):
        """
        初始化日内风控控制器
        
        Args:
            config: 风控配置字典
            initial_capital: 初始资金
        """
        self.config = config
        # 兼容两种配置结构：参数既可放在配置顶层键，也可放在 daily 段
        daily_section = config.get('daily') if isinstance(config.get('daily'), dict) else {}

        def _get_param(key: str, default, *aliases):
            """优先读取 daily 段，其次读取配置顶层键"""
            for name in (key,) + aliases:
                if name in daily_section:
                    return daily_section[name]
                if name in config:
                    return config[name]
            return default

        def _as_ratio(value: float) -> float:
            """把 2.5 这类百分比数字与 0.025 这类小数统一成小数，避免二次除以 100"""
            return value / 100 if value > 1 else value
        self.initial_capital = initial_capital
        
        # 风控参数（支持两种格式：百分比数字如 2.5 或小数如 0.025）
        raw_profit_target = _get_param('profit_target', 2.5)
        raw_max_loss = _get_param('max_loss', 2.5)
        raw_forced_liquidation = _get_param('forced_liquidation_threshold', 2.5, 'forced_liquidation')
        raw_warning_drawdown = _get_param('warning_drawdown', 1.5)
        
        # 统一用 _as_ratio 归一化，百分比数字与小数两种写法都只除一次 100
        self.profit_target = _as_ratio(raw_profit_target)
        self.max_loss = _as_ratio(raw_max_loss)
        self.forced_liquidation_threshold = _as_ratio(raw_forced_liquidation)
        self.warning_drawdown = _as_ratio(raw_warning_drawdown)
        
        # 🎯 日内最大亏损百分比（基于今日开盘净值）
        self.max_daily_loss_percent = _as_ratio(_get_param('max_daily_loss_percent', 5.0))
        self.daily_loss_triggered = False  # 日内亏损触发标记
        self._force_close_done = False     # 当日强平是否已完成（幂等保护）
        
        # 状态追踪
        self.state = {
            'daily_pnl': 0.0,              # 当日盈亏比例
            'daily_pnl_amount': 0.0,       # 当日盈亏金额
            'peak_equity': initial_capital, # 历史峰值净值（用于累计回撤）
            'today_start_equity': None,     # 今日开盘净值
            'today_peak_equity': None,      # 今日峰值净值
            'current_drawdown': 0.0,       # 当前回撤（基于今日峰值）
            'trade_count': 0,              # 交易次数
            'trading_allowed': True,       # 是否允许交易
            'start_time': datetime.now(),  # 开始时间
            'last_equity_update': datetime.now(),  # 最后更新时间
            'last_reset_date': None,        # 上次重置日期
        }
        
        # 交易次数限制
        self.max_daily_trades = int(_get_param('max_daily_trades', 5))
        
        # 每笔交易风险控制
        self.risk_per_trade = _as_ratio(_get_param('risk_per_trade', 0.01))
        raw_per_trade_max_loss = _get_param('per_trade_max_loss', 0.015)
        # 该配置可能是金额（>1，如 3000 美元）或比例（<=1），金额按初始资金折算成比例
        if raw_per_trade_max_loss > 1 and initial_capital > 0:
            self.per_trade_max_loss = raw_per_trade_max_loss / initial_capital
        else:
            self.per_trade_max_loss = raw_per_trade_max_loss
        self.max_position_pct = _as_ratio(_get_param('max_position_pct', 15))
        
        # 🎯 V2.0: 连续亏损保护配置
        cl_config = config.get('consecutive_loss_protection', {})
        self.cl_enabled = cl_config.get('enabled', True)
        self.max_consecutive_losses = cl_config.get('max_consecutive_losses', 3)
        self.reduce_risk_after = cl_config.get('reduce_risk_after', 2)
        self.risk_reduction_factor = cl_config.get('risk_reduction_factor', 0.5)
        self.pause_trading_after = cl_config.get('pause_trading_after', 5)
        self.pause_duration_hours = cl_config.get('pause_duration_hours', 24)
        
        # 连续亏损状态
        self.state['consecutive_losses'] = 0
        self.state['last_loss_time'] = None
        self.state['trading_paused_until'] = None
        self.state['original_risk_per_trade'] = self.risk_per_trade  # 保存原始风险比例
        
        self.risk_level = RiskLevel.NORMAL
        
        logger.info(f"✅ 日内风控初始化完成 - 初始资金：${initial_capital:.2f}, "
                   f"盈利目标：{self.profit_target:.2%} (${initial_capital * self.profit_target:.2f}), "
                   f"最大回撤：{self.max_loss:.2%} (${initial_capital * self.max_loss:.2f})")
    
    def update_equity(self, current_equity: float) -> str:
        """
        更新账户净值并检查风控状态
        
        Args:
            current_equity: 当前净值
            
        Returns:
            str: 风控状态 ('ALLOWED', 'PROFIT_TARGET_REACHED', 'MAX_LOSS_REACHED', 'FORCE_LIQUIDATE')
        """
        self.state['last_equity_update'] = datetime.now()
        
        # 🎯 V2.6: 检查是否需要每日重置
        self._check_daily_reset(current_equity)
        
        # 🎯 V2.6: 初始化今日开盘净值（首次调用时）
        if self.state['today_start_equity'] is None:
            self.state['today_start_equity'] = current_equity
            logger.info(f"📅 今日开盘净值: ${current_equity:.2f}")
        
        # 🎯 V2.6: 初始化今日峰值净值
        if self.state['today_peak_equity'] is None:
            self.state['today_peak_equity'] = current_equity
        
        # 更新历史峰值（用于累计回撤计算）
        if current_equity > self.state['peak_equity']:
            old_peak = self.state['peak_equity']
            self.state['peak_equity'] = current_equity
            if current_equity > old_peak:
                logger.info(f"📈 净值创新高：${old_peak:.2f} → ${current_equity:.2f}")
        
        # 🎯 V2.6: 更新今日峰值
        if current_equity > self.state['today_peak_equity']:
            self.state['today_peak_equity'] = current_equity
        
        # 🎯 V2.6: 计算当日盈亏（基于今日开盘净值）
        daily_pnl_amount = current_equity - self.state['today_start_equity']
        self.state['daily_pnl_amount'] = daily_pnl_amount
        self.state['daily_pnl'] = daily_pnl_amount / self.state['today_start_equity'] if self.state['today_start_equity'] > 0 else 0.0
        
        # 🎯 V2.6: 计算当前回撤（基于今日峰值）
        self.state['current_drawdown'] = (
            self.state['today_peak_equity'] - current_equity
        ) / self.state['today_peak_equity'] if self.state['today_peak_equity'] > 0 else 0.0
        
        # 检查风控条件
        status = self._check_conditions()
        
        logger.debug(f"风控状态更新 - 净值：${current_equity:.2f}, "
                    f"今日开盘：${self.state['today_start_equity']:.2f}, "
                    f"当日盈亏：{self.state['daily_pnl']:.2%} (${daily_pnl_amount:+.2f}), "
                    f"今日峰值：${self.state['today_peak_equity']:.2f}, "
                    f"当前回撤：{self.state['current_drawdown']:.2%}, "
                    f"风险等级：{self.risk_level.value}")
        
        return status
    
    def _check_daily_reset(self, current_equity: float):
        """
        🎯 V2.6: 检查是否需要每日重置（北京时间6点）
        
        Args:
            current_equity: 当前净值
        """
        now = datetime.now()
        
        # 🎯 计算北京时间（UTC+8）
        beijing_time = now  # 假设系统已经是北京时间
        
        # 定义重置时间点：每天6:00
        reset_hour = 6
        reset_minute = 0
        
        # 计算今天的重置时间
        today_reset_time = beijing_time.replace(hour=reset_hour, minute=reset_minute, second=0, microsecond=0)
        
        # 如果当前时间还没到今天的6点，则使用昨天的重置时间
        if beijing_time < today_reset_time:
            yesterday = beijing_time - timedelta(days=1)
            last_reset_time = yesterday.replace(hour=reset_hour, minute=reset_minute, second=0, microsecond=0)
        else:
            last_reset_time = today_reset_time
        
        # 获取上次重置时间
        last_reset = self.state.get('last_reset_date')
        
        # 如果是首次调用或已经过了重置时间且尚未重置，执行重置
        should_reset = False
        
        if last_reset is None:
            # 首次调用，需要重置
            should_reset = True
        elif last_reset < last_reset_time:
            # 上次重置时间早于本次应该重置的时间
            should_reset = True
        
        if should_reset:
            logger.info(f"📅 检测到新交易日（北京时间6点），执行每日重置")
            logger.info(f"   上次重置: {last_reset}")
            logger.info(f"   本次重置时间: {last_reset_time}")
            logger.info(f"   当前时间: {beijing_time.strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"   昨日收盘净值: ${current_equity:.2f}")
            
            # 重置今日状态
            self.state['today_start_equity'] = current_equity
            self.state['today_peak_equity'] = current_equity
            self.state['daily_pnl'] = 0.0
            self.state['daily_pnl_amount'] = 0.0
            self.state['current_drawdown'] = 0.0
            self.state['trade_count'] = 0
            self.state['trading_allowed'] = True
            self.state['last_reset_date'] = last_reset_time
            
            # 🎯 重置日内最大亏损触发标记
            if self.daily_loss_triggered:
                logger.info("✅ 日内最大亏损保护已解除，恢复交易权限")
            self.daily_loss_triggered = False
            self._force_close_done = False
            
            # 重置连续亏损计数（可选）
            # self.state['consecutive_losses'] = 0
            
            logger.info(f"✅ 每日重置完成 - 今日开盘净值: ${current_equity:.2f}")
    
    def _check_conditions(self) -> str:
        """
        检查风控条件
        
        Returns:
            str: 风控状态
        """
        daily_pnl = self.state['daily_pnl']
        current_dd = self.state['current_drawdown']
        
        # 0. 🎯 检查日内最大亏损百分比（基于今日开盘净值）
        if not self.daily_loss_triggered and daily_pnl <= -self.max_daily_loss_percent:
            self.daily_loss_triggered = True
            self.risk_level = RiskLevel.FORCED_LIQUIDATION
            self.state['trading_allowed'] = False
            logger.error(f"🚫 触发日内最大亏损保护！当日盈亏：{daily_pnl:.2%} <= -{self.max_daily_loss_percent:.2%}，"
                        f"强平所有持仓并暂停交易至次日重置")
            return 'DAILY_MAX_LOSS_TRIGGERED'
        
        # 如果日内亏损已触发，持续阻止交易
        if self.daily_loss_triggered:
            self.state['trading_allowed'] = False
            return 'DAILY_MAX_LOSS_TRIGGERED'
        
        # 1. 检查盈利目标达成
        if daily_pnl >= self.profit_target:
            # 达到盈利目标只停止开新仓，不平掉已有持仓，风险等级与行为保持一致
            self.risk_level = RiskLevel.WARNING
            self.state['trading_allowed'] = False
            logger.warning(f"🎯 触发盈利目标！当日盈亏：{daily_pnl:.2%} >= {self.profit_target:.2%}，停止开新仓")
            return 'PROFIT_TARGET_REACHED'
        
        # 2. 检查强制平仓线
        if current_dd >= self.forced_liquidation_threshold:
            self.risk_level = RiskLevel.FORCED_LIQUIDATION
            self.state['trading_allowed'] = False
            logger.error(f"🚨 触发强制平仓！回撤：{current_dd:.2%} >= {self.forced_liquidation_threshold:.2%}")
            return 'FORCE_LIQUIDATE'
        
        # 3. 检查最大回撤
        if current_dd >= self.max_loss:
            self.risk_level = RiskLevel.DANGER
            self.state['trading_allowed'] = False
            logger.error(f"⛔ 触及最大回撤！回撤：{current_dd:.2%} >= {self.max_loss:.2%}")
            return 'MAX_LOSS_REACHED'
        
        # 4. 检查预警线
        if current_dd >= self.warning_drawdown:
            self.risk_level = RiskLevel.WARNING
            logger.warning(f"⚠️ 触及预警回撤线！回撤：{current_dd:.2%} >= {self.warning_drawdown:.2%}")
            return 'REDUCE_POSITION'
        
        # 正常状态
        self.risk_level = RiskLevel.NORMAL
        return 'ALLOWED'
    
    def check_trading_permission(self, current_equity: float = None) -> Tuple[bool, str]:
        """
        检查是否允许开仓（综合检查）
        
        Args:
            current_equity: 当前净值（可选，如果提供则先更新）
            
        Returns:
            Tuple[bool, str]: (是否允许，原因)
        """
        # 如果有最新净值，先更新
        if current_equity:
            self.update_equity(current_equity)
        
        # 0. 🎯 检查日内最大亏损触发
        if self.daily_loss_triggered:
            return False, (f"日内最大亏损保护已触发（阈值：-{self.max_daily_loss_percent:.2%}），"
                          f"暂停交易至次日06:00重置")
        
        # 1. 🎯 V2.0: 连续亏损保护（独立闸门，必须先于通用状态判定）
        #    判定依据是计数本身，而非 trading_paused_until 这一事件副作用，
        #    确保状态由持久化恢复、或计数被外部维护时仍能拦截。
        if self.cl_enabled:
            paused_until = self.state.get('trading_paused_until')
            losses = self.state.get('consecutive_losses', 0)

            if paused_until:
                if datetime.now() < paused_until:
                    hours = (paused_until - datetime.now()).total_seconds() / 3600
                    return False, (f"Trading paused due to consecutive_losses "
                                   f"({losses} losses, {hours:.1f}h remaining)")
                # 暂停期结束，恢复交易
                self.state['trading_paused_until'] = None
                self.state['trading_allowed'] = True
                self.state['consecutive_losses'] = 0
                self.risk_per_trade = self.state.get('original_risk_per_trade', self.risk_per_trade)
                logger.info("✅ 连续亏损暂停期结束，恢复交易")
            elif losses >= self.pause_trading_after:
                # 计数已达阈值但缺少暂停时间戳（重启恢复/状态被重建）：补登并拦截
                pause_until = datetime.now() + timedelta(hours=self.pause_duration_hours)
                self.state['trading_paused_until'] = pause_until
                self.state['trading_allowed'] = False
                logger.error(f"🚫 连续亏损 {losses} 次已达阈值 {self.pause_trading_after}，"
                             f"补登暂停至 {pause_until.strftime('%Y-%m-%d %H:%M')}")
                return False, (f"Trading paused due to consecutive_losses "
                               f"({losses} losses, {self.pause_duration_hours}h)")

        # 2. 检查基本交易权限
        if not self.state['trading_allowed']:
            return False, "Trading disabled by risk control"
        
        # 2. 检查风险等级
        if self.risk_level in [RiskLevel.FORCED_LIQUIDATION, RiskLevel.DANGER]:
            return False, f"Risk level too high: {self.risk_level.value}"
        
        # 3. 检查交易次数
        if self.state['trade_count'] >= self.max_daily_trades:
            return False, f"Daily trade limit reached ({self.state['trade_count']}/{self.max_daily_trades})"
        
        # 4. 如果是预警状态，提示减仓
        if self.risk_level == RiskLevel.WARNING:
            logger.warning("⚠️ 处于预警状态，建议降低仓位")
            return True, "WARNING - Reduce position recommended"
        
        return True, "OK"
    
    def increment_trade_count(self):
        """增加交易计数"""
        self.state['trade_count'] += 1
        logger.debug(f"交易次数 +1 = {self.state['trade_count']}")
    
    def get_remaining_trade_limit(self, max_daily_trades: int = None) -> int:
        """获取剩余可交易次数"""
        limit = max_daily_trades if max_daily_trades else self.max_daily_trades
        remaining = limit - self.state['trade_count']
        return max(0, remaining)
    
    def calculate_suggested_position(self, account_balance: float, 
                                    entry_price: float, 
                                    stop_loss_price: float) -> float:
        """
        计算建议仓位（基于每笔风险）
        
        Args:
            account_balance: 账户余额
            entry_price: 入场价格
            stop_loss_price: 止损价格
            
        Returns:
            float: 建议手数
        """
        # 计算每股风险
        risk_per_unit = abs(entry_price - stop_loss_price)
        
        if risk_per_unit <= 0:
            logger.warning("⚠️ 止损距离为 0，无法计算仓位")
            return 0.0
        
        # 基于每笔风险计算仓位价值
        risk_amount = account_balance * self.risk_per_trade
        position_value = risk_amount / (risk_per_unit / entry_price)
        
        # 转换为手数（假设标准手是 100 单位）
        lot_size = position_value / (entry_price * 100)
        
        # 应用最大仓位限制
        max_position_value = account_balance * self.max_position_pct
        max_lot_size = max_position_value / (entry_price * 100)
        
        lot_size = min(lot_size, max_lot_size)
        
        # 调整为 0.01 的倍数
        lot_size = round(lot_size * 100) / 100
        
        logger.info(f"📊 计算建议仓位：入场 ${entry_price:.2f}, 止损 ${stop_loss_price:.2f}, "
                   f"风险 {self.risk_per_trade:.2%} → {lot_size:.2f}手")
        
        return lot_size
    
    def record_trade_result(self, is_profit: bool, profit_amount: float):
        """
        🎯 V2.0: 记录交易结果并更新连续亏损状态
        
        Args:
            is_profit: 是否盈利
            profit_amount: 盈亏金额（正数=盈利，负数=亏损）
        """
        if is_profit:
            # 盈利，重置连续亏损计数
            self.state['consecutive_losses'] = 0
            logger.info(f"✅ 交易盈利 ${profit_amount:.2f}，重置连续亏损计数")
        else:
            # 亏损，增加连续亏损计数
            self.state['consecutive_losses'] += 1
            self.state['last_loss_time'] = datetime.now()
            
            logger.warning(f"❌ 交易亏损 ${abs(profit_amount):.2f}，"
                         f"连续亏损: {self.state['consecutive_losses']}次")
            
            # 检查是否需要应用保护
            if self.cl_enabled:
                self._apply_consecutive_loss_protection()
    
    def _apply_consecutive_loss_protection(self):
        """🎯 V2.0: 应用连续亏损保护（固定比例）"""
        losses = self.state['consecutive_losses']
        
        # 🎯 修复: 使用固定比例而非指数递减
        # 2次亏损: 70% 风险
        # 3次亏损: 50% 风险
        if losses == 2:
            risk_factor = 0.7  # 70%
        elif losses >= 3:
            risk_factor = 0.5  # 50%
        else:
            risk_factor = 1.0  # 100%
        
        # 1. 降低风险比例
        if losses >= self.reduce_risk_after and losses < self.pause_trading_after:
            original_risk = self.state.get('original_risk_per_trade', self.risk_per_trade)
            new_risk = original_risk * risk_factor
            new_risk = max(0.001, new_risk)  # 最低 0.1%
            
            old_risk = self.risk_per_trade
            self.risk_per_trade = new_risk
            
            logger.warning(f"⚠️ 连续亏损{losses}次，风险比例从 {old_risk:.2%} "
                         f"降至 {new_risk:.2%} ({risk_factor*100:.0f}%)")
        
        # 2. 暂停交易
        if losses >= self.pause_trading_after:
            pause_until = datetime.now() + timedelta(hours=self.pause_duration_hours)
            self.state['trading_paused_until'] = pause_until
            self.state['trading_allowed'] = False
            
            logger.error(f"🚫 连续亏损{losses}次，暂停交易至 {pause_until.strftime('%Y-%m-%d %H:%M')}"
                        f" (暂停{self.pause_duration_hours}小时)")
    
    def reset_daily_state(self, new_initial_capital: float = None):
        """
        重置日内状态（新的一天开始时调用）
        
        Args:
            new_initial_capital: 新的初始资金（可选）
        """
        if new_initial_capital:
            self.initial_capital = new_initial_capital

        # 🎯 修复: 原实现整体替换 self.state，丢掉了 consecutive_losses /
        #    trading_paused_until / original_risk_per_trade，导致后续记录亏损
        #    触发 KeyError，且暂停状态被静默解除。此处改为保留这些键的合并式重建。
        preserved = {
            'consecutive_losses': self.state.get('consecutive_losses', 0),
            'last_loss_time': self.state.get('last_loss_time'),
            'trading_paused_until': self.state.get('trading_paused_until'),
            'original_risk_per_trade': self.state.get('original_risk_per_trade', self.risk_per_trade),
        }
        last_reset_date = self.state.get('last_reset_date')

        self.state = {
            'daily_pnl': 0.0,
            'daily_pnl_amount': 0.0,
            'peak_equity': self.initial_capital,
            'today_start_equity': None,
            'today_peak_equity': None,
            'current_drawdown': 0.0,
            'trade_count': 0,
            'trading_allowed': True,
            'start_time': datetime.now(),
            'last_equity_update': datetime.now(),
            'last_reset_date': last_reset_date,
        }
        self.state.update(preserved)

        # 若仍处于连续亏损暂停期内，重置不得解除禁交易状态
        paused_until = self.state.get('trading_paused_until')
        if paused_until and datetime.now() < paused_until:
            self.state['trading_allowed'] = False

        self.risk_level = RiskLevel.NORMAL
        logger.info("✅ 日内风控状态已重置")

    def force_close_all_positions(self, trade_executor=None) -> int:
        """
        🎯 强制平仓所有持仓（日内最大亏损触发时调用）

        Args:
            trade_executor: 交易执行器实例（需提供 close_position 方法）

        Returns:
            int: 成功平仓的数量
        """
        closed_count = 0

        # 幂等保护：当日已完成强平则不再重复扫描
        if self._force_close_done:
            return 0

        try:
            import MetaTrader5 as mt5
            positions = mt5.positions_get()
            if positions is None:
                logger.error(f"❌ 查询持仓失败，跳过本轮强平: {mt5.last_error()}")
                return 0
            if not positions:
                logger.info("📭 当前无持仓，无需强平")
                self._force_close_done = True
                return 0

            logger.warning(f"🚨 开始强制平仓 {len(positions)} 个持仓")

            for pos in positions:
                try:
                    success = False

                    # 优先走外部执行器的平仓接口（按位置参数传 ticket）
                    if trade_executor and hasattr(trade_executor, 'close_position'):
                        result = trade_executor.close_position(pos.ticket)
                        success = bool(result.get('success')) if isinstance(result, dict) else bool(result)
                    else:
                        tick = mt5.symbol_info_tick(pos.symbol)
                        if tick is None:
                            logger.error(f"❌ 获取报价失败 #{pos.ticket} {pos.symbol}")
                            continue

                        if pos.type == mt5.POSITION_TYPE_BUY:
                            order_type = mt5.ORDER_TYPE_SELL
                            price = tick.bid
                        else:
                            order_type = mt5.ORDER_TYPE_BUY
                            price = tick.ask

                        request = {
                            "action": mt5.TRADE_ACTION_DEAL,
                            "symbol": pos.symbol,
                            "volume": pos.volume,
                            "type": order_type,
                            "position": pos.ticket,
                            "price": price,
                            "deviation": 20,
                            "magic": 123456,
                            "comment": "DAILY_LOSS_FORCE_CLOSE",
                            "type_time": mt5.ORDER_TIME_GTC,
                        }
                        # 依次尝试三种成交填充模式，适配不同经纪商要求
                        for filling_mode in (mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_RETURN):
                            request["type_filling"] = filling_mode
                            result = mt5.order_send(request)
                            if result is None:
                                logger.error(f"❌ 平仓无返回 #{pos.ticket}: {mt5.last_error()}")
                                continue
                            if result.retcode == mt5.TRADE_RETCODE_DONE:
                                success = True
                                break
                            logger.warning(f"⚠️ 平仓失败 #{pos.ticket} 填充模式{filling_mode}: "
                                           f"{result.retcode} {result.comment}")

                    if success:
                        closed_count += 1
                        logger.warning(f"✅ 已平仓 #{pos.ticket} {pos.symbol} {pos.volume}手")
                    else:
                        logger.error(f"❌ 平仓失败 #{pos.ticket} {pos.symbol}")
                except Exception as e:
                    logger.error(f"❌ 平仓异常 #{pos.ticket}: {e}")

            logger.warning(f"🚨 强制平仓完成：{closed_count}/{len(positions)} 个持仓已平仓")

            # 全部平仓成功才标记完成，部分失败时留待下一轮重试
            if closed_count >= len(positions):
                self._force_close_done = True
        except ImportError:
            logger.error("❌ MetaTrader5 未安装，无法执行强平")
        except Exception as e:
            logger.error(f"❌ 强平流程异常: {e}")

        return closed_count

    def get_risk_report(self, current_equity: float = None) -> Dict:
        """
        获取风控报告
        
        Args:
            current_equity: 当前净值（可选）
            
        Returns:
            Dict: 风控报告字典
        """
        # 如果提供了最新净值，先更新
        if current_equity:
            self.update_equity(current_equity)
        
        report = {
            'date': self.state['start_time'].strftime('%Y-%m-%d'),
            'initial_capital': self.initial_capital,
            'current_peak': self.state['peak_equity'],
            'daily_pnl': self.state['daily_pnl'],
            'daily_pnl_pct': f"{self.state['daily_pnl']:.2%}",
            'daily_pnl_usd': f"${(current_equity - self.initial_capital) if current_equity else self.initial_capital * self.state['daily_pnl']:+.2f}",
            'current_drawdown': self.state['current_drawdown'],
            'current_drawdown_pct': f"{self.state['current_drawdown']:.2%}",
            'trade_count': self.state['trade_count'],
            'max_daily_trades': self.max_daily_trades,
            'remaining_trades': self.get_remaining_trade_limit(),
            'risk_level': self.risk_level.value,
            'trading_allowed': self.state['trading_allowed'],
            'profit_target_progress': f"{min(100, self.state['daily_pnl']/self.profit_target*100):.1f}%",
            'remaining_loss_budget': f"{max(0, self.max_loss - self.state['current_drawdown']):.2%}",
            'risk_per_trade': f"{self.risk_per_trade:.2%}",
            'max_position_pct': f"{self.max_position_pct:.2%}",
            'daily_max_loss_threshold': f"-{self.max_daily_loss_percent:.2%}",
            'daily_max_loss_triggered': self.daily_loss_triggered,
        }
        
        # 添加状态描述
        if self.risk_level == RiskLevel.NORMAL:
            report['status_description'] = '🟢 正常交易状态'
        elif self.risk_level == RiskLevel.WARNING:
            report['status_description'] = '🟡 预警状态 - 建议降低仓位'
        elif self.risk_level == RiskLevel.DANGER:
            report['status_description'] = '🔴 危险状态 - 停止开仓'
        elif self.risk_level == RiskLevel.FORCED_LIQUIDATION:
            report['status_description'] = '⛔ 强制平仓 - 立即离场'
        
        return report


class DynamicStopLossManager:
    """
    动态止损管理器
    实现多种止损策略的组合管理
    """
    
    def __init__(self, config: Dict):
        """
        初始化动态止损管理器
        
        Args:
            config: 止损配置字典
        """
        self.config = config.get('stop_loss', {})
        
        # 移动止损配置
        trailing_config = self.config.get('trailing_stop', {})
        self.trailing_enabled = trailing_config.get('enabled', True)
        self.trailing_activation = trailing_config.get('activation_threshold', 0.01)
        self.trailing_percent = trailing_config.get('trailing_percent', 0.015)
        
        # 时间止损配置
        time_config = self.config.get('time_stop', {})
        self.time_enabled = time_config.get('enabled', True)
        self.max_holding_minutes = time_config.get('max_holding_minutes', 120)
        self.expected_move_minutes = time_config.get('expected_move_minutes', 30)
        
        # ATR 止损配置
        vol_config = self.config.get('volatility_stop', {})
        self.volatility_enabled = vol_config.get('enabled', True)
        self.atr_multiplier = vol_config.get('atr_multiplier', 2.0)
        self.atr_period = vol_config.get('atr_period', 14)
        
        logger.info("✅ 动态止损管理器初始化完成")
    
    def calculate_stop_loss(
        self,
        position_type: str,
        entry_price: float,
        current_price: float,
        atr: float = None,
        highest_price: float = None,
        lowest_price: float = None,
        entry_time: datetime = None
    ) -> Optional[float]:
        """
        计算动态止损价格
        
        Args:
            position_type: 持仓类型 ('BUY'/'SELL')
            entry_price: 入场价格
            current_price: 当前价格
            atr: ATR 值
            highest_price: 最高价（用于移动止损）
            lowest_price: 最低价（用于移动止损）
            entry_time: 入场时间
            
        Returns:
            float: 止损价格
        """
        stop_prices = []
        
        # 1. 移动止损
        if self.trailing_enabled and highest_price and lowest_price:
            sl = self._calculate_trailing_stop(position_type, entry_price, 
                                               highest_price, lowest_price)
            if sl:
                stop_prices.append(('trailing', sl))
        
        # 2. ATR 止损
        if self.volatility_enabled and atr:
            sl = self._calculate_atr_stop(position_type, entry_price, atr)
            if sl:
                stop_prices.append(('atr', sl))
        
        # 3. 时间止损（返回信号而非价格）
        if self.time_enabled and entry_time:
            time_signal = self._check_time_exit(entry_time, entry_price, current_price)
            if time_signal:
                logger.warning(f"⏰ 时间止损触发 - 持仓时间超过限制")
                return current_price  # 市价离场
        
        # 选择最严格的止损
        if stop_prices:
            if position_type == 'BUY':
                # 多单选择最高的止损
                best_strategy, best_sl = max(stop_prices, key=lambda x: x[1])
            else:
                # 空单选择最低的止损
                best_strategy, best_sl = min(stop_prices, key=lambda x: x[1])
            
            logger.debug(f"动态止损选择：{best_strategy} @ {best_sl:.2f}")
            return best_sl
        
        return None
    
    def _calculate_trailing_stop(
        self,
        position_type: str,
        entry_price: float,
        highest_price: float,
        lowest_price: float
    ) -> Optional[float]:
        """计算移动止损价格"""
        
        # 计算盈利比例
        if position_type == 'BUY':
            profit_pct = (highest_price - entry_price) / entry_price
        else:
            profit_pct = (entry_price - lowest_price) / entry_price
        
        # 未达到激活阈值
        if profit_pct < self.trailing_activation:
            return None
        
        # 计算移动止损
        if position_type == 'BUY':
            sl = highest_price * (1 - self.trailing_percent)
        else:
            sl = lowest_price * (1 + self.trailing_percent)
        
        return sl
    
    def _calculate_atr_stop(
        self,
        position_type: str,
        entry_price: float,
        atr: float
    ) -> Optional[float]:
        """计算 ATR 止损价格"""
        
        if position_type == 'BUY':
            sl = entry_price - (atr * self.atr_multiplier)
        else:
            sl = entry_price + (atr * self.atr_multiplier)
        
        return sl
    
    def _check_time_exit(
        self,
        entry_time: datetime,
        entry_price: float,
        current_price: float
    ) -> bool:
        """检查时间止损条件"""
        
        elapsed_minutes = (datetime.now() - entry_time).total_seconds() / 60
        
        # 超过最大持仓时间
        if elapsed_minutes >= self.max_holding_minutes:
            return True
        
        # 超过预期时间但无走势
        if elapsed_minutes >= self.expected_move_minutes:
            profit_pct = abs(current_price - entry_price) / entry_price
            if profit_pct < 0.005:  # 小于 0.5% 的波动
                return True
        
        return False


class PositionSizer:
    """
    仓位管理器
    实现多种仓位计算方法
    """
    
    def __init__(self, config: Dict):
        """
        初始化仓位管理器
        
        Args:
            config: 仓位配置字典
        """
        self.config = config.get('position_sizing', {})
        self.per_trade_config = config.get('per_trade', {})
        
        self.method = self.config.get('method', 'fixed_fractional')
        self.kelly_fraction = self.config.get('kelly_fraction', 0.25)
        self.fixed_risk_pct = self.config.get('fixed_risk_pct', 0.01)
        
        # 仓位限制
        self.max_position_pct = self.per_trade_config.get('max_position_pct', 0.15)
        self.min_position_pct = self.per_trade_config.get('min_position_pct', 0.01)
        
        logger.info(f"✅ 仓位管理器初始化完成 - 方法：{self.method}")
    
    def calculate_position_size(
        self,
        account_balance: float,
        entry_price: float,
        stop_loss_price: float,
        win_rate: float = 0.5,
        profit_loss_ratio: float = 1.5,
        symbol_info: Dict = None
    ) -> float:
        """
        计算最优仓位大小
        
        Args:
            account_balance: 账户余额
            entry_price: 入场价格
            stop_loss_price: 止损价格
            win_rate: 胜率
            profit_loss_ratio: 盈亏比
            symbol_info: 品种信息
            
        Returns:
            float: 推荐手数
        """
        if self.method == 'kelly':
            lot_size = self._kelly_position_size(
                account_balance, entry_price, stop_loss_price,
                win_rate, profit_loss_ratio
            )
        elif self.method == 'fixed_fractional':
            lot_size = self._fixed_fractional_size(
                account_balance, entry_price, stop_loss_price
            )
        else:
            lot_size = self._fixed_fractional_size(
                account_balance, entry_price, stop_loss_price
            )
        
        # 应用仓位限制
        if symbol_info:
            lot_size = self._apply_constraints(lot_size, symbol_info)
        
        return lot_size
    
    def _kelly_position_size(
        self,
        account_balance: float,
        entry_price: float,
        stop_loss_price: float,
        win_rate: float,
        profit_loss_ratio: float
    ) -> float:
        """Kelly 公式计算仓位"""
        
        # Kelly 百分比
        kelly_pct = (win_rate * profit_loss_ratio - (1 - win_rate)) / profit_loss_ratio
        
        # 应用 Kelly 分数（降低风险）
        adjusted_kelly = kelly_pct * self.kelly_fraction
        
        # 限制在合理范围内
        adjusted_kelly = max(self.min_position_pct, min(self.max_position_pct, adjusted_kelly))
        
        # 计算仓位价值
        position_value = account_balance * adjusted_kelly
        
        # 转换为手数
        lot_size = position_value / entry_price
        
        return lot_size
    
    def _fixed_fractional_size(
        self,
        account_balance: float,
        entry_price: float,
        stop_loss_price: float
    ) -> float:
        """固定分数法计算仓位"""
        
        # 计算每股风险
        risk_per_unit = abs(entry_price - stop_loss_price)
        
        if risk_per_unit <= 0:
            return 0.0
        
        # 计算该笔交易的总风险金额
        total_risk_amount = account_balance * self.fixed_risk_pct
        
        # 计算仓位大小
        position_size = total_risk_amount / risk_per_unit
        
        return position_size
    
    def _apply_constraints(self, lot_size: float, symbol_info: Dict) -> float:
        """应用仓位约束"""
        
        min_vol = symbol_info.get('volume_min', 0.01)
        max_vol = symbol_info.get('volume_max', 1.0)
        step = symbol_info.get('volume_step', 0.01)
        
        # 限制在最小和最大之间
        lot_size = max(min_vol, min(lot_size, max_vol))
        
        # 调整为步长的整数倍
        lot_size = round(lot_size / step) * step
        
        return lot_size
