"""
告警管理器

提供多渠道告警通知能力：
- 邮件通知
- 微信/企业微信
- 钉钉
- Telegram
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class AlertManager:
    """
    告警管理器
    
    功能：
    1. 多级别告警（info/warning/error/critical）
    2. 多渠道通知（邮件/微信/钉钉等）
    3. 告警频率限制
    4. 告警历史记录
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化告警管理器
        
        Args:
            config: 配置字典，包含各渠道的配置信息
        """
        self.config = config or {}
        
        # 告警历史
        self.alert_history = []
        
        # 频率限制（防止告警风暴）
        self.rate_limits = {
            'info': 300,      # 5分钟
            'warning': 600,   # 10分钟
            'error': 900,     # 15分钟
            'critical': 1800  # 30分钟
        }
        
        self.last_alert_time = {}
        
        logger.info("✅ AlertManager初始化完成")
    
    def send_alert(self, title: str, message: str, level: str = "info", channels: List[str] = None):
        """
        发送告警
        
        Args:
            title: 告警标题
            message: 告警内容
            level: 告警级别 (info/warning/error/critical)
            channels: 通知渠道列表，None表示使用默认渠道
        """
        # 检查频率限制
        if not self._check_rate_limit(level):
            logger.debug(f"⏭️ 告警频率限制跳过: {title}")
            return
        
        # 记录告警
        alert_record = {
            'timestamp': datetime.now().isoformat(),
            'title': title,
            'message': message,
            'level': level,
            'channels': channels or ['log']
        }
        
        self.alert_history.append(alert_record)
        
        # 更新最后告警时间
        self.last_alert_time[level] = datetime.now()
        
        # 发送到各渠道
        target_channels = channels or self.config.get('default_channels', ['log'])
        
        for channel in target_channels:
            try:
                if channel == 'log':
                    self._send_to_log(title, message, level)
                elif channel == 'email':
                    self._send_to_email(title, message, level)
                elif channel == 'wechat':
                    self._send_to_wechat(title, message, level)
                elif channel == 'dingtalk':
                    self._send_to_dingtalk(title, message, level)
                elif channel == 'telegram':
                    self._send_to_telegram(title, message, level)
                else:
                    logger.warning(f"未知通知渠道: {channel}")
            except Exception as e:
                logger.error(f"发送到{channel}失败: {e}")
    
    def get_recent_alerts(self, limit: int = 10, level: str = None) -> List[Dict]:
        """
        获取最近的告警记录
        
        Args:
            limit: 返回数量
            level: 告警级别过滤
        
        Returns:
            告警记录列表
        """
        alerts = self.alert_history
        
        if level:
            alerts = [a for a in alerts if a['level'] == level]
        
        # 按时间倒序
        alerts = sorted(alerts, key=lambda x: x['timestamp'], reverse=True)
        
        return alerts[:limit]
    
    def _check_rate_limit(self, level: str) -> bool:
        """检查是否超过频率限制"""
        if level not in self.last_alert_time:
            return True
        
        last_time = self.last_alert_time[level]
        now = datetime.now()
        time_diff = (now - last_time).total_seconds()
        
        min_interval = self.rate_limits.get(level, 300)
        
        return time_diff >= min_interval
    
    def _send_to_log(self, title: str, message: str, level: str):
        """发送到日志"""
        log_message = f"📢 [{level.upper()}] {title}: {message}"
        
        if level == 'critical':
            logger.critical(log_message)
        elif level == 'error':
            logger.error(log_message)
        elif level == 'warning':
            logger.warning(log_message)
        else:
            logger.info(log_message)
    
    def _send_to_email(self, title: str, message: str, level: str):
        """
        发送邮件通知
        
        TODO: 集成SMTP邮件服务
        """
        smtp_config = self.config.get('email', {})
        
        if not smtp_config:
            logger.debug("邮件配置未设置，跳过发送")
            return
        
        # TODO: 实现邮件发送逻辑
        # import smtplib
        # from email.mime.text import MIMEText
        # 
        # msg = MIMEText(message)
        # msg['Subject'] = f"[{level.upper()}] {title}"
        # msg['From'] = smtp_config['from']
        # msg['To'] = smtp_config['to']
        # 
        # with smtplib.SMTP(smtp_config['host'], smtp_config['port']) as server:
        #     server.login(smtp_config['username'], smtp_config['password'])
        #     server.sendmail(smtp_config['from'], [smtp_config['to']], msg.as_string())
        
        logger.info(f"📧 [模拟] 邮件已发送: {title}")
    
    def _send_to_wechat(self, title: str, message: str, level: str):
        """
        发送企业微信通知
        
        TODO: 集成企业微信API
        """
        wechat_config = self.config.get('wechat', {})
        
        if not wechat_config:
            logger.debug("企业微信配置未设置，跳过发送")
            return
        
        # TODO: 实现企业微信消息发送
        # import requests
        # 
        # webhook_url = wechat_config['webhook_url']
        # payload = {
        #     "msgtype": "text",
        #     "text": {
        #         "content": f"[{level.upper()}] {title}\n\n{message}"
        #     }
        # }
        # 
        # response = requests.post(webhook_url, json=payload)
        
        logger.info(f"💬 [模拟] 企业微信已发送: {title}")
    
    def _send_to_dingtalk(self, title: str, message: str, level: str):
        """
        发送钉钉通知
        
        TODO: 集成钉钉机器人API
        """
        dingtalk_config = self.config.get('dingtalk', {})
        
        if not dingtalk_config:
            logger.debug("钉钉配置未设置，跳过发送")
            return
        
        # TODO: 实现钉钉消息发送
        # import requests
        # 
        # webhook_url = dingtalk_config['webhook_url']
        # payload = {
        #     "msgtype": "text",
        #     "text": {
        #         "content": f"[{level.upper()}] {title}\n\n{message}"
        #     }
        # }
        # 
        # response = requests.post(webhook_url, json=payload)
        
        logger.info(f"🔔 [模拟] 钉钉已发送: {title}")
    
    def _send_to_telegram(self, title: str, message: str, level: str):
        """
        发送Telegram通知
        
        TODO: 集成Telegram Bot API
        """
        telegram_config = self.config.get('telegram', {})
        
        if not telegram_config:
            logger.debug("Telegram配置未设置，跳过发送")
            return
        
        # TODO: 实现Telegram消息发送
        # import requests
        # 
        # bot_token = telegram_config['bot_token']
        # chat_id = telegram_config['chat_id']
        # 
        # url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        # payload = {
        #     "chat_id": chat_id,
        #     "text": f"[{level.upper()}] {title}\n\n{message}",
        #     "parse_mode": "HTML"
        # }
        # 
        # response = requests.post(url, json=payload)
        
        logger.info(f"✈️ [模拟] Telegram已发送: {title}")
