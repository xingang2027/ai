"""
企业微信通知模块
通过企业微信应用发送消息通知
"""

import requests
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class WeComNotifier:
    """
    企业微信通知器
    
    支持两种方式:
    1. Webhook 方式（推荐，简单快速）
    2. 应用 API 方式（功能更强大）
    """
    
    def __init__(self, config: dict):
        """
        初始化企业微信通知器
        
        Args:
            config: 配置字典，支持两种模式
                Webhook 模式:
                {
                    'mode': 'webhook',
                    'webhook_url': 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx'
                }
                
                应用 API 模式:
                {
                    'mode': 'app',
                    'corp_id': 'wwxxx',
                    'agent_id': 1000001,
                    'secret': 'xxx'
                }
        """
        self.mode = config.get('mode', 'webhook')
        
        if self.mode == 'webhook':
            self.webhook_url = config.get('webhook_url', '')
            if not self.webhook_url:
                raise ValueError("Webhook 模式需要提供 webhook_url")
            logger.info(f"WeComNotifier 初始化: Webhook 模式")
        else:
            self.corp_id = config.get('corp_id', '')
            self.agent_id = config.get('agent_id', 0)
            self.secret = config.get('secret', '')
            self.access_token = None
            self.token_expire_time = 0
            logger.info(f"WeComNotifier 初始化: 应用 API 模式, CorpID={self.corp_id}")
    
    def _get_access_token(self) -> Optional[str]:
        """
        获取 access_token（仅应用 API 模式需要）
        
        Returns:
            access_token 字符串，失败返回 None
        """
        if self.mode != 'app':
            return None
        
        import time
        
        # 检查 token 是否过期（提前 5 分钟刷新）
        if self.access_token and time.time() < self.token_expire_time - 300:
            return self.access_token
        
        try:
            url = f"https://qyapi.weixin.qq.com/cgi-bin/gettoken?corpid={self.corp_id}&corpsecret={self.secret}"
            response = requests.get(url, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                self.access_token = result.get('access_token')
                expires_in = result.get('expires_in', 7200)
                self.token_expire_time = time.time() + expires_in
                logger.info("✅ 企业微信 access_token 获取成功")
                return self.access_token
            else:
                logger.error(f"❌ 获取 access_token 失败: {result.get('errmsg')}")
                return None
                
        except Exception as e:
            logger.error(f"❌ 获取 access_token 异常: {e}")
            return None
    
    def send_text_message(self, user_id: str, content: str) -> bool:
        """
        发送文本消息
        
        Args:
            user_id: 接收者用户ID（@all 表示所有人）
            content: 消息内容
        
        Returns:
            bool: 发送是否成功
        """
        try:
            access_token = self._get_access_token()
            if not access_token:
                return False
            
            url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={access_token}"
            
            data = {
                "touser": user_id,
                "msgtype": "text",
                "agentid": self.agent_id,
                "text": {
                    "content": content
                },
                "safe": 0
            }
            
            response = requests.post(url, json=data, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"✅ 企业微信消息发送成功")
                return True
            else:
                logger.error(f"❌ 企业微信消息发送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"❌ 企业微信消息发送异常: {e}")
            return False
    
    def send_markdown_message(self, content: str) -> bool:
        """
        发送 Markdown 消息
        
        Args:
            content: Markdown 格式内容
        
        Returns:
            bool: 发送是否成功
        """
        try:
            if self.mode == 'webhook':
                return self._send_webhook_message(content)
            else:
                return self._send_app_message(content)
        except Exception as e:
            logger.error(f"❌ 企业微信 Markdown 消息发送异常: {e}")
            return False
    
    def _send_webhook_message(self, content: str) -> bool:
        """
        通过 Webhook 发送消息
        
        Args:
            content: Markdown 内容
        
        Returns:
            bool: 发送是否成功
        """
        try:
            data = {
                "msgtype": "markdown",
                "markdown": {
                    "content": content
                }
            }
            
            response = requests.post(self.webhook_url, json=data, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"✅ 企业微信 Webhook 消息发送成功")
                return True
            else:
                logger.error(f"❌ 企业微信 Webhook 消息发送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"❌ 企业微信 Webhook 消息发送异常: {e}")
            return False
    
    def _send_app_message(self, content: str) -> bool:
        """
        通过应用 API 发送消息
        
        Args:
            content: Markdown 内容
        
        Returns:
            bool: 发送是否成功
        """
        try:
            access_token = self._get_access_token()
            if not access_token:
                return False
            
            url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={access_token}"
            
            data = {
                "touser": "@all",
                "msgtype": "markdown",
                "agentid": self.agent_id,
                "markdown": {
                    "content": content
                }
            }
            
            response = requests.post(url, json=data, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"✅ 企业微信应用消息发送成功")
                return True
            else:
                logger.error(f"❌ 企业微信应用消息发送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"❌ 企业微信应用消息发送异常: {e}")
            return False
    
    def send_trade_notification(self, trade_info: dict) -> bool:
        """
        发送交易通知（Markdown 格式）
        
        Args:
            trade_info: 交易信息字典
        
        Returns:
            bool: 发送是否成功
        """
        direction_icon = "📈" if trade_info.get('direction', '') == 'BUY' else "📉"
        direction_text = "买入" if trade_info.get('direction', '') == 'BUY' else "卖出"
        
        content = f"""## 🤖 AI 交易系统 - 交易执行通知

> **品种**: {trade_info.get('symbol', 'XAUUSD')}
> **方向**: {direction_icon} {direction_text}
> **手数**: {trade_info.get('volume', 0)}
> **入场价**: {trade_info.get('price', 0)}
> **止损**: {trade_info.get('sl', 0)}
> **止盈**: {trade_info.get('tp', 0)}

---

**AI 预测置信度**: {trade_info.get('confidence', 0):.1f}%
**执行时间**: {trade_info.get('time', '')}

<font color="info">此消息由 AI 黄金交易系统自动发送</font>
"""
        
        return self.send_markdown_message(content)
    
    def send_daily_report(self, report_data: dict) -> bool:
        """
        发送每日报告
        
        Args:
            report_data: 报告数据字典
        
        Returns:
            bool: 发送是否成功
        """
        profit_color = "warning" if report_data.get('total_profit', 0) >= 0 else "comment"
        
        content = f"""## 📊 AI 交易系统 - 每日报告

> **日期**: {report_data.get('date', '')}
> **总交易数**: {report_data.get('total_trades', 0)}
> **盈利交易**: {report_data.get('winning_trades', 0)}
> **亏损交易**: {report_data.get('losing_trades', 0)}
> **胜率**: {report_data.get('win_rate', 0):.1f}%

---

### 💰 盈亏统计

<font color="{profit_color}">**总盈亏**: ${report_data.get('total_profit', 0):.2f}</font>

> **最大回撤**: {report_data.get('max_drawdown', 0):.2f}%
> **平均盈利**: ${report_data.get('avg_profit', 0):.2f}
> **平均亏损**: ${report_data.get('avg_loss', 0):.2f}

---

### 📈 账户状态

> **当前余额**: ${report_data.get('balance', 0):.2f}
> **当前净值**: ${report_data.get('equity', 0):.2f}
> **浮动盈亏**: ${report_data.get('floating_profit', 0):.2f}

---

<font color="comment">此报告由 AI 黄金交易系统自动生成</font>
"""
        
        return self.send_markdown_message(content)
    
    def send_risk_alert(self, alert_type: str, message: str) -> bool:
        """
        发送风险警报
        
        Args:
            alert_type: 警报类型
            message: 警报消息
        
        Returns:
            bool: 发送是否成功
        """
        content = f"""## ⚠️ 风险警报

> **类型**: {alert_type}
> **时间**: {message}

<font color="warning">请立即检查系统状态！</font>
"""
        
        return self.send_markdown_message(content)
