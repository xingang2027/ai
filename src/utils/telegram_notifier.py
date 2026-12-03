"""
Telegram 通知模块
通过 Telegram Bot 发送消息通知
"""

import requests
import json
import logging
from typing import Optional, List

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """
    Telegram 通知器
    
    支持:
    - 文本消息
    - HTML 格式消息
    - Markdown 格式消息
    - 图片/文件发送
    """
    
    def __init__(self, bot_token: str, chat_ids: List[str]):
        """
        初始化 Telegram 通知器
        
        Args:
            bot_token: Bot Token（从 @BotFather 获取）
            chat_ids: 接收者 Chat ID 列表
        """
        self.bot_token = bot_token
        self.chat_ids = chat_ids
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        
        logger.info(f"TelegramNotifier 初始化: {len(chat_ids)} 个接收者")
    
    def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """
        发送消息到所有配置的 Chat ID
        
        Args:
            text: 消息内容
            parse_mode: 解析模式 (HTML, Markdown, MarkdownV2)
        
        Returns:
            bool: 是否至少有一个发送成功
        """
        success_count = 0
        
        for chat_id in self.chat_ids:
            try:
                url = f"{self.base_url}/sendMessage"
                
                data = {
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                    "disable_web_page_preview": True
                }
                
                response = requests.post(url, json=data, timeout=10)
                result = response.json()
                
                if result.get('ok'):
                    success_count += 1
                    logger.info(f"✅ Telegram 消息发送成功 (Chat ID: {chat_id})")
                else:
                    logger.error(f"❌ Telegram 消息发送失败: {result.get('description')}")
                    
            except Exception as e:
                logger.error(f"❌ Telegram 消息发送异常 (Chat ID: {chat_id}): {e}")
        
        return success_count > 0
    
    def send_trade_notification(self, trade_info: dict) -> bool:
        """
        发送交易通知（HTML 格式）
        
        Args:
            trade_info: 交易信息字典
        
        Returns:
            bool: 发送是否成功
        """
        direction_icon = "📈" if trade_info.get('direction', '') == 'BUY' else "📉"
        direction_text = "买入" if trade_info.get('direction', '') == 'BUY' else "卖出"
        
        text = f"""
🤖 <b>AI 交易系统 - 交易执行通知</b>

━━━━━━━━━━━━━━━━━━━━
<b>品种</b>: {trade_info.get('symbol', 'XAUUSD')}
<b>方向</b>: {direction_icon} {direction_text}
<b>手数</b>: {trade_info.get('volume', 0)}
<b>入场价</b>: {trade_info.get('price', 0)}
<b>止损</b>: {trade_info.get('sl', 0)}
<b>止盈</b>: {trade_info.get('tp', 0)}
━━━━━━━━━━━━━━━━━━━━

<b>AI 预测置信度</b>: {trade_info.get('confidence', 0):.1f}%
<b>执行时间</b>: {trade_info.get('time', '')}

<i>此消息由 AI 黄金交易系统自动发送</i>
"""
        
        return self.send_message(text, parse_mode="HTML")
    
    def send_daily_report(self, report_data: dict) -> bool:
        """
        发送每日报告（HTML 格式）
        
        Args:
            report_data: 报告数据字典
        
        Returns:
            bool: 发送是否成功
        """
        profit_emoji = "📈" if report_data.get('total_profit', 0) >= 0 else "📉"
        
        text = f"""
📊 <b>AI 交易系统 - 每日报告</b>

━━━━━━━━━━━━━━━━━━━━
<b>日期</b>: {report_data.get('date', '')}
<b>总交易数</b>: {report_data.get('total_trades', 0)}
<b>盈利交易</b>: {report_data.get('winning_trades', 0)} ✅
<b>亏损交易</b>: {report_data.get('losing_trades', 0)} ❌
<b>胜率</b>: {report_data.get('win_rate', 0):.1f}%
━━━━━━━━━━━━━━━━━━━━

💰 <b>盈亏统计</b>

{profit_emoji} <b>总盈亏</b>: ${report_data.get('total_profit', 0):.2f}

<b>最大回撤</b>: {report_data.get('max_drawdown', 0):.2f}%
<b>平均盈利</b>: ${report_data.get('avg_profit', 0):.2f}
<b>平均亏损</b>: ${report_data.get('avg_loss', 0):.2f}

━━━━━━━━━━━━━━━━━━━━

📈 <b>账户状态</b>

<b>当前余额</b>: ${report_data.get('balance', 0):.2f}
<b>当前净值</b>: ${report_data.get('equity', 0):.2f}
<b>浮动盈亏</b>: ${report_data.get('floating_profit', 0):.2f}

━━━━━━━━━━━━━━━━━━━━

<i>此报告由 AI 黄金交易系统自动生成</i>
"""
        
        return self.send_message(text, parse_mode="HTML")
    
    def send_risk_alert(self, alert_type: str, message: str) -> bool:
        """
        发送风险警报
        
        Args:
            alert_type: 警报类型
            message: 警报消息
        
        Returns:
            bool: 发送是否成功
        """
        text = f"""
⚠️ <b>风险警报</b>

━━━━━━━━━━━━━━━━━━━━
<b>类型</b>: {alert_type}
<b>时间</b>: {message}
━━━━━━━━━━━━━━━━━━━━

🔴 <b>请立即检查系统状态！</b>
"""
        
        return self.send_message(text, parse_mode="HTML")
    
    def send_test_message(self) -> bool:
        """
        发送测试消息
        
        Returns:
            bool: 发送是否成功
        """
        text = """
✅ <b>Telegram 通知测试成功</b>

━━━━━━━━━━━━━━━━━━━━
恭喜！您的 AI 交易系统 Telegram 通知已配置成功。

<b>系统信息</b>:
• 交易品种: XAUUSD (黄金)
• 时间周期: H4 (4小时)
• MT5 账号: 244680
• 服务器: DooTechnology-Demo

<b>通知类型</b>:
✅ 交易执行通知
✅ 止损/止盈触发
✅ 每日总结报告
✅ 风险警报
✅ 系统错误提醒

━━━━━━━━━━━━━━━━━━━━

<i>此消息由 AI 黄金交易系统自动发送</i>
"""
        
        return self.send_message(text, parse_mode="HTML")


def get_chat_id(bot_token: str) -> None:
    """
    帮助函数：获取 Chat ID
    
    使用方法：
    1. 先给机器人发送任意消息
    2. 运行此函数
    3. 会显示您的 Chat ID
    
    Args:
        bot_token: Bot Token
    """
    try:
        url = f"https://api.telegram.org/bot{bot_token}/getUpdates"
        response = requests.get(url, timeout=10)
        result = response.json()
        
        if result.get('ok') and result.get('result'):
            for update in result['result']:
                if 'message' in update:
                    chat_id = update['message']['chat']['id']
                    username = update['message']['chat'].get('username', 'Unknown')
                    print(f"✅ 找到 Chat ID:")
                    print(f"   Chat ID: {chat_id}")
                    print(f"   用户名: @{username}")
                    print()
                    print("💡 请将此 Chat ID 添加到配置文件中")
                    return
        else:
            print("❌ 未找到消息记录")
            print()
            print("💡 请先给机器人发送一条消息，然后再运行此函数")
            
    except Exception as e:
        print(f"❌ 获取 Chat ID 失败: {e}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--get-chat-id":
        # 获取 Chat ID 模式
        if len(sys.argv) < 3:
            print("用法: python telegram_notifier.py --get-chat-id <bot_token>")
            sys.exit(1)
        
        bot_token = sys.argv[2]
        get_chat_id(bot_token)
    else:
        print("Telegram 通知模块")
        print()
        print("用法:")
        print("  获取 Chat ID: python telegram_notifier.py --get-chat-id <bot_token>")
        print()
        print("示例:")
        print('  python telegram_notifier.py --get-chat-id "123456789:ABCdefGHIjklMNOpqrsTUVwxyz"')
