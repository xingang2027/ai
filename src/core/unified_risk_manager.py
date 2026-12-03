"""
统一风控管理器
整合分散的风控检查，提供统一的风控入口

作者：AI Trading System
创建日期：2026-07-04
"""

from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional, List
from enum import Enum

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class RiskCheckResult(Enum):
    PASS = "PASS"
    WARNING = "WARNING"
    BLOCK = "BLOCK"


class UnifiedRiskManager:
    """
    统一风控管理器
    整合所有风控检查，提供单一入口
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化统一风控管理器
        
        Args:
            config: 风控配置字典
        """
        self.config = config or {}
        
        # 初始化子模块
        self._init_sub_modules()
        
        # 检查结果缓存
        self.last_check_time = None
        self.last_check_results = {}
        
        logger.info("✅ UnifiedRiskManager 初始化完成")
    
    def _init_sub_modules(self):
        """初始化子模块"""
        from src.core.risk_controller import DailyRiskController, DynamicStopLossManager, PositionSizer
        
        # 日内风控控制器
        risk_config = self.config.get('risk_management', {})
        initial_capital = risk_config.get('initial_capital', 10000.0)
        self.daily_controller = DailyRiskController({'daily': risk_config}, initial_capital=initial_capital)
        
        # 动态止损管理器
        self.stop_loss_manager = DynamicStopLossManager(self.config)
        
        # 仓位管理器
        self.position_sizer = PositionSizer(self.config)
        
        # 交易时间配置
        self.trading_hours = self.config.get('trading', {}).get('trading_hours', {})
        
        # 持仓限制
        self.max_open_positions = self.config.get('trading', {}).get('max_open_positions', 3)
        
        # 信号置信度阈值
        self.min_confidence = self.config.get('signals', {}).get('min_confidence', 0.5)
    
    def check_all_conditions(
        self, 
        signal: Dict = None, 
        market_data: Dict = None,
        account_info: Dict = None
    ) -> Tuple[bool, List[str]]:
        """
        一次性检查所有风控条件
        
        Args:
            signal: 交易信号
            market_data: 市场数据
            account_info: 账户信息
            
        Returns:
            Tuple[bool, List[str]]: (是否允许交易, 失败原因列表)
        """
        self.last_check_time = datetime.now()
        results = []
        failed_reasons = []
        
        # 1. 检查日内风控
        if account_info:
            status, reason = self._check_daily_risk(account_info)
            results.append(('daily_risk', status, reason))
            if status != RiskCheckResult.PASS:
                failed_reasons.append(reason)
        
        # 2. 检查交易时间
        status, reason = self._check_trading_hours()
        results.append(('trading_hours', status, reason))
        if status != RiskCheckResult.PASS:
            failed_reasons.append(reason)
        
        # 3. 检查持仓限制
        if account_info:
            status, reason = self._check_position_limit(account_info)
            results.append(('position_limit', status, reason))
            if status != RiskCheckResult.PASS:
                failed_reasons.append(reason)
        
        # 4. 检查信号置信度
        if signal:
            status, reason = self._check_signal_confidence(signal)
            results.append(('signal_confidence', status, reason))
            if status != RiskCheckResult.PASS:
                failed_reasons.append(reason)
        
        # 5. 检查连续亏损保护
        status, reason = self._check_consecutive_losses()
        results.append(('consecutive_losses', status, reason))
        if status != RiskCheckResult.PASS:
            failed_reasons.append(reason)
        
        # 6. 检查账户余额
        if account_info:
            status, reason = self._check_account_balance(account_info)
            results.append(('account_balance', status, reason))
            if status != RiskCheckResult.PASS:
                failed_reasons.append(reason)
        
        # 保存检查结果
        self.last_check_results = {r[0]: {'status': r[1].value, 'reason': r[2]} for r in results}
        
        # 判断最终结果
        all_pass = all(r[1] == RiskCheckResult.PASS for r in results)
        has_warning = any(r[1] == RiskCheckResult.WARNING for r in results)
        
        if all_pass:
            logger.info("✅ 所有风控检查通过")
            return True, []
        elif has_warning and not failed_reasons:
            logger.warning("⚠️ 部分风控检查警告，但未阻止交易")
            return True, []
        else:
            logger.warning(f"❌ 风控检查失败: {failed_reasons}")
            return False, failed_reasons
    
    def _check_daily_risk(self, account_info: Dict) -> Tuple[RiskCheckResult, str]:
        """检查日内风控"""
        try:
            equity = account_info.get('equity', account_info.get('balance', 0))
            status = self.daily_controller.update_equity(equity)
            
            if status == 'FORCE_LIQUIDATE':
                return RiskCheckResult.BLOCK, f"强制平仓触发: {self.daily_controller.get_risk_report(equity)['status_description']}"
            elif status == 'MAX_LOSS_REACHED':
                return RiskCheckResult.BLOCK, f"触及最大回撤: {self.daily_controller.get_risk_report(equity)['current_drawdown_pct']}"
            elif status == 'PROFIT_TARGET_REACHED':
                return RiskCheckResult.BLOCK, f"盈利目标达成: {self.daily_controller.get_risk_report(equity)['daily_pnl_pct']}"
            elif status == 'REDUCE_POSITION':
                return RiskCheckResult.WARNING, f"预警状态，建议降低仓位"
            else:
                return RiskCheckResult.PASS, "日内风控正常"
        except Exception as e:
            logger.error(f"❌ 日内风控检查失败: {e}")
            return RiskCheckResult.BLOCK, f"风控检查异常: {str(e)}"
    
    def _check_trading_hours(self) -> Tuple[RiskCheckResult, str]:
        """检查交易时间"""
        if not self.trading_hours:
            return RiskCheckResult.PASS, "未设置交易时间限制"
        
        try:
            now = datetime.now()
            current_hour = now.hour
            current_minute = now.minute
            
            start_str = self.trading_hours.get('start', '00:00')
            end_str = self.trading_hours.get('end', '24:00')
            
            start_hour, start_min = map(int, start_str.split(':'))
            end_hour, end_min = map(int, end_str.split(':'))
            
            # 转换为分钟数
            current_total = current_hour * 60 + current_minute
            start_total = start_hour * 60 + start_min
            end_total = end_hour * 60 + end_min
            
            if start_total <= current_total < end_total:
                return RiskCheckResult.PASS, "在交易时间内"
            else:
                return RiskCheckResult.BLOCK, f"不在交易时间内 ({start_str}-{end_str})"
        except Exception as e:
            logger.error(f"❌ 交易时间检查失败: {e}")
            return RiskCheckResult.PASS, "交易时间检查异常，允许交易"
    
    def _check_position_limit(self, account_info: Dict) -> Tuple[RiskCheckResult, str]:
        """检查持仓限制"""
        try:
            import MetaTrader5 as mt5
            
            positions = mt5.positions_get()
            position_count = len(positions) if positions else 0
            
            if position_count >= self.max_open_positions:
                return RiskCheckResult.BLOCK, f"持仓数已达上限: {position_count}/{self.max_open_positions}"
            else:
                return RiskCheckResult.PASS, f"持仓数正常: {position_count}/{self.max_open_positions}"
        except Exception as e:
            logger.error(f"❌ 持仓限制检查失败: {e}")
            return RiskCheckResult.PASS, "持仓检查异常，允许交易"
    
    def _check_signal_confidence(self, signal: Dict) -> Tuple[RiskCheckResult, str]:
        """检查信号置信度"""
        confidence = signal.get('confidence', 0.0)
        
        if confidence >= self.min_confidence:
            return RiskCheckResult.PASS, f"信号置信度达标: {confidence:.2%}"
        else:
            return RiskCheckResult.BLOCK, f"信号置信度不足: {confidence:.2%} < {self.min_confidence:.2%}"
    
    def _check_consecutive_losses(self) -> Tuple[RiskCheckResult, str]:
        """检查连续亏损保护"""
        try:
            state = self.daily_controller.state
            paused_until = state.get('trading_paused_until')
            
            if paused_until:
                if datetime.now() < paused_until:
                    remaining = (paused_until - datetime.now()).total_seconds() / 3600
                    return RiskCheckResult.BLOCK, f"连续亏损暂停交易中，剩余 {remaining:.1f} 小时"
                else:
                    return RiskCheckResult.PASS, "连续亏损暂停期已结束"
            
            consecutive_losses = state.get('consecutive_losses', 0)
            max_losses = self.daily_controller.max_consecutive_losses
            
            if consecutive_losses >= max_losses:
                return RiskCheckResult.BLOCK, f"连续亏损 {consecutive_losses} 次，已达限制"
            
            if consecutive_losses > 0:
                risk_reduction = self.daily_controller.risk_per_trade / self.daily_controller.state.get('original_risk_per_trade', self.daily_controller.risk_per_trade) * 100
                return RiskCheckResult.WARNING, f"连续亏损 {consecutive_losses} 次，风险已降低至 {risk_reduction:.0f}%"
            
            return RiskCheckResult.PASS, "无连续亏损"
        except Exception as e:
            logger.error(f"❌ 连续亏损检查失败: {e}")
            return RiskCheckResult.PASS, "连续亏损检查异常，允许交易"
    
    def _check_account_balance(self, account_info: Dict) -> Tuple[RiskCheckResult, str]:
        """检查账户余额"""
        min_balance = self.config.get('risk_management', {}).get('min_account_balance', 1000.0)
        balance = account_info.get('balance', 0)
        
        if balance >= min_balance:
            return RiskCheckResult.PASS, f"账户余额充足: ${balance:.2f}"
        else:
            return RiskCheckResult.BLOCK, f"账户余额不足: ${balance:.2f} < ${min_balance:.2f}"
    
    def calculate_position_size(
        self,
        account_info: Dict,
        signal: Dict,
        market_data: Dict
    ) -> float:
        """
        计算建议仓位大小
        
        Args:
            account_info: 账户信息
            signal: 交易信号
            market_data: 市场数据
            
        Returns:
            float: 建议手数
        """
        try:
            balance = account_info.get('balance', 0)
            entry_price = signal.get('entry_price', market_data.get('current_price', 0))
            stop_loss_price = signal.get('stop_loss', 0)
            
            if entry_price <= 0 or stop_loss_price <= 0:
                logger.warning("⚠️ 无效的价格参数")
                return 0.0
            
            # 使用仓位管理器计算
            lot_size = self.position_sizer.calculate_position_size(
                account_balance=balance,
                entry_price=entry_price,
                stop_loss_price=stop_loss_price
            )
            
            # 应用最大手数限制
            max_lot = self.config.get('trading', {}).get('max_lot_size', 0.10)
            min_lot = self.config.get('trading', {}).get('initial_lot_size', 0.01)
            
            lot_size = max(min_lot, min(max_lot, lot_size))
            lot_size = round(lot_size, 2)
            
            logger.info(f"📊 计算仓位: {lot_size:.2f}手 (余额: ${balance:.2f}, 入场: ${entry_price:.2f}, 止损: ${stop_loss_price:.2f})")
            
            return lot_size
        except Exception as e:
            logger.error(f"❌ 仓位计算失败: {e}")
            return 0.0
    
    def update_trade_result(self, is_profit: bool, profit_amount: float):
        """
        更新交易结果（用于连续亏损保护）
        
        Args:
            is_profit: 是否盈利
            profit_amount: 盈亏金额
        """
        self.daily_controller.record_trade_result(is_profit, profit_amount)
        self.daily_controller.increment_trade_count()
    
    def get_risk_report(self, account_info: Dict = None) -> Dict:
        """
        获取完整的风控报告
        
        Args:
            account_info: 账户信息
            
        Returns:
            Dict: 风控报告
        """
        report = {
            'timestamp': datetime.now().isoformat(),
            'daily_controller': {},
            'position_sizer': {},
            'last_check_results': self.last_check_results
        }
        
        if account_info:
            equity = account_info.get('equity', account_info.get('balance', 0))
            report['daily_controller'] = self.daily_controller.get_risk_report(equity)
        
        report['position_sizer'] = {
            'method': self.position_sizer.method,
            'fixed_risk_pct': f"{self.position_sizer.fixed_risk_pct:.2%}",
            'max_position_pct': f"{self.position_sizer.max_position_pct:.2%}"
        }
        
        return report
