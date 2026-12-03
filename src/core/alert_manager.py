"""
告警管理器
集成多种通知渠道，提供统一的告警接口

作者：AI Trading System
创建日期：2026-07-04
"""

from datetime import datetime
from typing import Dict, Optional, List
from enum import Enum

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class AlertLevel(Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class AlertManager:
    """
    告警管理器
    支持多种通知渠道：Telegram、企业微信、邮件等
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化告警管理器
        
        Args:
            config: 告警配置字典
        """
        self.config = config or {}
        
        # 初始化通知器
        self.notifiers = []
        self._init_notifiers()
        
        # 告警历史
        self.alert_history = []
        self.max_history_size = 100
        
        # 告警频率限制
        self.frequency_limit = self.config.get('frequency_limit', {})
        
        logger.info(f"✅ AlertManager 初始化完成 - 已加载 {len(self.notifiers)} 个通知器")
    
    def _init_notifiers(self):
        """初始化通知器"""
        # Telegram通知器
        telegram_config = self.config.get('telegram', {})
        if telegram_config.get('enabled', False):
            try:
                from src.utils.telegram_notifier import TelegramNotifier
                self.notifiers.append(TelegramNotifier(telegram_config))
                logger.info("✅ 已启用 Telegram 通知")
            except ImportError:
                logger.warning("⚠️ Telegram通知器导入失败，已跳过")
        
        # 企业微信通知器
        wecom_config = self.config.get('wecom', {})
        if wecom_config.get('enabled', False):
            try:
                from src.utils.wecom_notifier import WecomNotifier
                self.notifiers.append(WecomNotifier(wecom_config))
                logger.info("✅ 已启用 企业微信 通知")
            except ImportError:
                logger.warning("⚠️ 企业微信通知器导入失败，已跳过")
        
        # 邮件通知器
        email_config = self.config.get('email', {})
        if email_config.get('enabled', False):
            try:
                from src.utils.email_sender import EmailSender
                self.notifiers.append(EmailSender(email_config))
                logger.info("✅ 已启用 邮件 通知")
            except ImportError:
                logger.warning("⚠️ 邮件通知器导入失败，已跳过")
    
    def alert(
        self, 
        level: AlertLevel, 
        message: str, 
        data: Dict = None,
        force: bool = False
    ) -> bool:
        """
        发送告警
        
        Args:
            level: 告警级别
            message: 告警消息
            data: 附加数据
            force: 是否强制发送（忽略频率限制）
            
        Returns:
            bool: 是否成功发送
        """
        # 检查频率限制
        if not force and not self._check_frequency_limit(level, message):
            logger.debug(f"⏭️ 告警频率限制，跳过: {level.value} - {message}")
            return False
        
        # 构建告警消息
        alert_data = {
            'level': level.value,
            'message': message,
            'data': data or {},
            'timestamp': datetime.now().isoformat(),
            'sent_to': []
        }
        
        # 发送到所有通知器
        success_count = 0
        for notifier in self.notifiers:
            try:
                result = notifier.send(level.value, message, data)
                if result:
                    success_count += 1
                    alert_data['sent_to'].append(notifier.__class__.__name__)
            except Exception as e:
                logger.error(f"❌ {notifier.__class__.__name__} 发送失败: {e}")
        
        # 记录到历史
        self._record_alert(alert_data)
        
        # 日志记录
        if success_count > 0:
            logger.info(f"📢 告警已发送 [{level.value}]: {message} (发送到 {success_count}/{len(self.notifiers)} 个渠道)")
            return True
        else:
            logger.warning(f"⚠️ 告警发送失败 [{level.value}]: {message}")
            return False
    
    def _check_frequency_limit(self, level: AlertLevel, message: str) -> bool:
        """检查告警频率限制"""
        # 获取限制配置
        limit_config = self.frequency_limit.get(level.value, {})
        max_per_minute = limit_config.get('max_per_minute', 5)
        max_per_hour = limit_config.get('max_per_hour', 20)
        
        # 统计最近的告警
        now = datetime.now()
        recent_alerts = [
            a for a in self.alert_history
            if a['level'] == level.value and a['message'] == message
        ]
        
        # 检查每分钟限制
        minute_alerts = [a for a in recent_alerts 
                         if (now - datetime.fromisoformat(a['timestamp'])).total_seconds() < 60]
        if len(minute_alerts) >= max_per_minute:
            return False
        
        # 检查每小时限制
        hour_alerts = [a for a in recent_alerts
                       if (now - datetime.fromisoformat(a['timestamp'])).total_seconds() < 3600]
        if len(hour_alerts) >= max_per_hour:
            return False
        
        return True
    
    def _record_alert(self, alert_data: Dict):
        """记录告警到历史"""
        self.alert_history.append(alert_data)
        
        # 保持历史记录在最大限制内
        if len(self.alert_history) > self.max_history_size:
            self.alert_history = self.alert_history[-self.max_history_size:]
    
    def check_and_alert(self, account_info: Dict, risk_status: str):
        """
        检查账户状态并发送必要的告警
        
        Args:
            account_info: 账户信息
            risk_status: 风控状态
        """
        if risk_status == 'WARNING':
            self.alert(
                AlertLevel.WARNING,
                '风险预警',
                {
                    'balance': account_info.get('balance'),
                    'equity': account_info.get('equity'),
                    'risk_status': risk_status
                }
            )
        elif risk_status == 'DANGER' or risk_status == 'MAX_LOSS_REACHED':
            self.alert(
                AlertLevel.ERROR,
                '危险状态！停止交易',
                {
                    'balance': account_info.get('balance'),
                    'equity': account_info.get('equity'),
                    'risk_status': risk_status
                }
            )
        elif risk_status == 'FORCE_LIQUIDATE':
            self.alert(
                AlertLevel.CRITICAL,
                '强制平仓！立即离场',
                {
                    'balance': account_info.get('balance'),
                    'equity': account_info.get('equity'),
                    'risk_status': risk_status
                },
                force=True
            )
    
    def alert_trade_signal(self, signal: Dict, market_data: Dict = None):
        """
        发送交易信号告警
        
        Args:
            signal: 交易信号
            market_data: 市场数据
        """
        signal_type = signal.get('type')
        confidence = signal.get('confidence', 0)
        
        if signal_type in ['BUY', 'SELL']:
            self.alert(
                AlertLevel.INFO,
                f"新交易信号: {signal_type}",
                {
                    'signal_type': signal_type,
                    'confidence': confidence,
                    'entry_price': signal.get('entry_price'),
                    'stop_loss': signal.get('stop_loss'),
                    'take_profit': signal.get('take_profit'),
                    'symbol': market_data.get('symbol') if market_data else None,
                    'current_price': market_data.get('current_price') if market_data else None
                }
            )
    
    def alert_trade_result(self, trade_record: Dict, is_profit: bool, profit_amount: float):
        """
        发送交易结果告警
        
        Args:
            trade_record: 交易记录
            is_profit: 是否盈利
            profit_amount: 盈亏金额
        """
        if is_profit:
            self.alert(
                AlertLevel.INFO,
                f"交易盈利: +${profit_amount:.2f}",
                {
                    'type': trade_record.get('type'),
                    'entry_price': trade_record.get('entry_price'),
                    'volume': trade_record.get('volume'),
                    'profit': profit_amount
                }
            )
        else:
            self.alert(
                AlertLevel.WARNING,
                f"交易亏损: -${abs(profit_amount):.2f}",
                {
                    'type': trade_record.get('type'),
                    'entry_price': trade_record.get('entry_price'),
                    'volume': trade_record.get('volume'),
                    'loss': abs(profit_amount)
                }
            )
    
    def get_alert_history(self) -> List[Dict]:
        """获取告警历史"""
        return self.alert_history
    
    def get_statistics(self) -> Dict:
        """获取告警统计"""
        if not self.alert_history:
            return {'total_alerts': 0, 'by_level': {}}
        
        by_level = {}
        for level in AlertLevel:
            by_level[level.value] = sum(1 for a in self.alert_history if a['level'] == level.value)
        
        return {
            'total_alerts': len(self.alert_history),
            'by_level': by_level,
            'active_notifiers': [n.__class__.__name__ for n in self.notifiers]
        }
