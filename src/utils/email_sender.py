"""
邮件通知模块
用于发送交易信号、系统状态等通知
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import Header
from typing import List
import logging

logger = logging.getLogger(__name__)


class EmailSender:
    """
    邮件发送器
    
    支持:
    - SMTP 协议发送邮件
    - HTML 格式邮件
    - 附件支持
    """
    
    def __init__(self, config: dict):
        """
        初始化邮件发送器
        
        Args:
            config: 邮件配置字典
                {
                    'smtp_server': 'smtp.qq.com',
                    'smtp_port': 465,
                    'username': 'your_email@qq.com',
                    'password': 'your_smtp_password',
                    'use_ssl': True
                }
        """
        self.smtp_server = config.get('smtp_server', 'smtp.qq.com')
        self.smtp_port = config.get('smtp_port', 465)
        self.username = config.get('username', '')
        self.password = config.get('password', '')
        self.use_ssl = config.get('use_ssl', True)
        
        logger.info(f"EmailSender 初始化: {self.username}")
    
    def send_email(self, to_emails: List[str], subject: str, 
                   body: str, is_html: bool = False) -> bool:
        """
        发送邮件
        
        Args:
            to_emails: 收件人列表
            subject: 邮件主题
            body: 邮件正文
            is_html: 是否为 HTML 格式
        
        Returns:
            bool: 发送是否成功
        """
        try:
            # 创建邮件对象
            msg = MIMEMultipart()
            msg['From'] = self.username
            msg['To'] = ', '.join(to_emails)
            msg['Subject'] = Header(subject, 'utf-8')
            
            # 添加正文
            content_type = 'html' if is_html else 'plain'
            msg.attach(MIMEText(body, content_type, 'utf-8'))
            
            # 连接 SMTP 服务器并发送
            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port)
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port)
                server.starttls()
            
            server.login(self.username, self.password)
            server.sendmail(self.username, to_emails, msg.as_string())
            server.quit()
            
            logger.info(f"[OK] 邮件发送成功: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"[ERROR] 邮件发送失败: {e}")
            return False
    
    def send_trade_notification(self, to_emails: List[str], 
                                trade_info: dict) -> bool:
        """
        发送交易通知（HTML 格式）
        
        Args:
            to_emails: 收件人列表
            trade_info: 交易信息字典
        """
        try:
            subject = f"🔔 AI 交易通知 - {trade_info.get('symbol', 'XAUUSD')}"
            
            # 构建 HTML 邮件
            html_body = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                    .header {{ background-color: #4CAF50; color: white; padding: 20px; text-align: center; }}
                    .content {{ padding: 20px; }}
                    .info-table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                    .info-table th, .info-table td {{ 
                        border: 1px solid #ddd; 
                        padding: 12px; 
                        text-align: left; 
                    }}
                    .info-table th {{ background-color: #f2f2f2; }}
                    .buy {{ color: #4CAF50; font-weight: bold; }}
                    .sell {{ color: #f44336; font-weight: bold; }}
                    .footer {{ 
                        background-color: #f9f9f9; 
                        padding: 10px; 
                        text-align: center; 
                        font-size: 12px; 
                        color: #666;
                    }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>🤖 AI 交易系统通知</h1>
                </div>
                
                <div class="content">
                    <h2>交易执行详情</h2>
                    
                    <table class="info-table">
                        <tr>
                            <th>项目</th>
                            <th>详情</th>
                        </tr>
                        <tr>
                            <td>品种</td>
                            <td>{trade_info.get('symbol', 'N/A')}</td>
                        </tr>
                        <tr>
                            <td>方向</td>
                            <td class="{'buy' if trade_info.get('direction', 0) > 0 else 'sell'}">
                                {'📈 买入 (BUY)' if trade_info.get('direction', 0) > 0 else '📉 卖出 (SELL)'}
                            </td>
                        </tr>
                        <tr>
                            <td>仓位</td>
                            <td>{trade_info.get('position_size', 0)} 手</td>
                        </tr>
                        <tr>
                            <td>置信度</td>
                            <td>{trade_info.get('confidence', 0):.1%}</td>
                        </tr>
                        <tr>
                            <td>订单号</td>
                            <td>{trade_info.get('order_id', 'N/A')}</td>
                        </tr>
                        <tr>
                            <td>成交价格</td>
                            <td>{trade_info.get('price', 0):.2f}</td>
                        </tr>
                        <tr>
                            <td>止损</td>
                            <td>{trade_info.get('sl', 0):.2f}</td>
                        </tr>
                        <tr>
                            <td>止盈</td>
                            <td>{trade_info.get('tp', 0):.2f}</td>
                        </tr>
                        <tr>
                            <td>执行时间</td>
                            <td>{trade_info.get('timestamp', 'N/A')}</td>
                        </tr>
                    </table>
                    
                    <h3>模型投票</h3>
                    <p>{trade_info.get('model_votes', {})}</p>
                    
                    <h3>推理说明</h3>
                    <p>{trade_info.get('reasoning', 'N/A')}</p>
                </div>
                
                <div class="footer">
                    <p>此邮件由 AI 交易系统自动发送，请勿回复</p>
                    <p>© 2026 AI Trading System</p>
                </div>
            </body>
            </html>
            """
            
            return self.send_email(to_emails, subject, html_body, is_html=True)
            
        except Exception as e:
            logger.error(f"[ERROR] 交易通知发送失败: {e}")
            return False
    
    def send_daily_report(self, to_emails: List[str], 
                          report_data: dict) -> bool:
        """
        发送每日交易报告
        
        Args:
            to_emails: 收件人列表
            report_data: 报告数据
        """
        try:
            subject = f"📊 AI 交易日报 - {report_data.get('date', 'N/A')}"
            
            total_trades = report_data.get('total_trades', 0)
            total_pnl = report_data.get('total_pnl', 0)
            win_rate = report_data.get('win_rate', 0)
            
            # 构建 HTML 报告
            html_body = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                    .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                              color: white; padding: 30px; text-align: center; }}
                    .stats {{ display: flex; justify-content: space-around; 
                             padding: 20px; background-color: #f9f9f9; }}
                    .stat-box {{ text-align: center; padding: 20px; }}
                    .stat-value {{ font-size: 36px; font-weight: bold; color: #667eea; }}
                    .stat-label {{ font-size: 14px; color: #666; margin-top: 5px; }}
                    .positive {{ color: #4CAF50; }}
                    .negative {{ color: #f44336; }}
                    .content {{ padding: 20px; }}
                    .footer {{ 
                        background-color: #f9f9f9; 
                        padding: 15px; 
                        text-align: center; 
                        font-size: 12px; 
                        color: #666;
                    }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>📊 AI 交易日报</h1>
                    <p>{report_data.get('date', 'N/A')}</p>
                </div>
                
                <div class="stats">
                    <div class="stat-box">
                        <div class="stat-value">{total_trades}</div>
                        <div class="stat-label">总交易次数</div>
                    </div>
                    <div class="stat-box">
                        <div class="stat-value {'positive' if total_pnl >= 0 else 'negative'}">
                            {'+' if total_pnl >= 0 else ''}{total_pnl:.2f}
                        </div>
                        <div class="stat-label">累计盈亏 (USD)</div>
                    </div>
                    <div class="stat-box">
                        <div class="stat-value">{win_rate:.1%}</div>
                        <div class="stat-label">胜率</div>
                    </div>
                </div>
                
                <div class="content">
                    <h2>详细交易记录</h2>
                    <p>请查看系统日志获取完整交易详情</p>
                    
                    <h2>系统状态</h2>
                    <ul>
                        <li>LSTM 模型准确率: {report_data.get('lstm_accuracy', 'N/A')}</li>
                        <li>CNN 模型准确率: {report_data.get('cnn_accuracy', 'N/A')}</li>
                        <li>在线学习缓冲区: {report_data.get('buffer_size', 0)} 条经验</li>
                    </ul>
                </div>
                
                <div class="footer">
                    <p>此报告由 AI 交易系统自动生成</p>
                    <p>© 2026 AI Trading System</p>
                </div>
            </body>
            </html>
            """
            
            return self.send_email(to_emails, subject, html_body, is_html=True)
            
        except Exception as e:
            logger.error(f"[ERROR] 日报发送失败: {e}")
            return False


def create_sample_config():
    """创建示例配置文件"""
    config = {
        'notification': {
            'email_enabled': True,
            'email': {
                'smtp_server': 'smtp.qq.com',
                'smtp_port': 465,
                'username': 'your_email@qq.com',
                'password': 'your_smtp_authorization_code',
                'use_ssl': True,
                'to_emails': ['recipient@example.com']
            }
        }
    }
    
    print("\n[INFO] 邮件配置示例:")
    print("="*80)
    import json
    print(json.dumps(config, indent=2, ensure_ascii=False))
    print("="*80)
    print("\n[TIP] 请将此配置添加到 mt5_config.yaml 文件中")
    print("[TIP] QQ 邮箱需要开启 SMTP 服务并获取授权码")


if __name__ == "__main__":
    create_sample_config()
