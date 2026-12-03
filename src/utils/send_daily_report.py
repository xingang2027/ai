"""
自动发送每日报告到邮箱
每天早晨 06:30 执行

功能:
1. 生成最新报告
2. 导出为 TXT 格式
3. 发送到指定邮箱
"""

import sys
import os
import smtplib
from pathlib import Path
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import subprocess

# 从 .env 文件加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from loguru import logger

# ==================== 配置区域 ====================

# 邮箱配置（从环境变量读取，避免硬编码敏感信息）
EMAIL_CONFIG = {
    'smtp_server': 'smtp.qq.com',
    'smtp_port': 587,
    'sender_email': os.environ.get('EMAIL_SENDER', ''),
    'sender_password': os.environ.get('EMAIL_PASSWORD', ''),
    'recipient_email': os.environ.get('EMAIL_RECIPIENT', ''),
}

# 验证邮箱配置是否完整
_missing_keys = [k for k, v in EMAIL_CONFIG.items() if not v and k != 'smtp_server' and k != 'smtp_port']
if _missing_keys:
    logger.error(f"❌ 邮箱配置不完整，缺少环境变量: {_missing_keys}")
    logger.error("   请确保 .env 文件中包含 EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT")
    sys.exit(1)

# 报告配置
REPORT_DIR = project_root / 'reports'
EXPORT_DIR = REPORT_DIR / 'email_exports'
EXPORT_DIR.mkdir(exist_ok=True)


def generate_reports():
    """生成最新报告"""
    logger.info("📊 正在生成最新报告...")
    
    try:
        result = subprocess.run([
            sys.executable,
            str(project_root / 'utils' / 'auto_summary.py')
        ], capture_output=True, timeout=120)
        
        if result.returncode == 0:
            logger.info("✅ 报告生成成功")
            return True
        else:
            logger.error(f"❌ 报告生成失败")
            return False
            
    except Exception as e:
        logger.error(f"❌ 报告生成异常: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def export_reports_to_txt():
    """导出所有报告为 TXT 格式"""
    logger.info("📝 正在导出报告为 TXT 格式...")
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    exported_files = []
    
    report_types = [
        ('daily', '每日交易总结'),
        ('model', '模型性能摘要'),
        ('system', '系统状态报告'),
        ('health', '健康检查报告')
    ]
    
    for report_type, report_name in report_types:
        try:
            output_file = EXPORT_DIR / f"{report_type}_{timestamp}.txt"
            
            result = subprocess.run([
                sys.executable,
                str(project_root / 'utils' / 'view_report.py'),
                report_type
            ], capture_output=True, timeout=30)
            
            if result.returncode == 0:
                # 解码输出
                try:
                    output_text = result.stdout.decode('utf-8', errors='ignore')
                except:
                    output_text = result.stdout.decode('gbk', errors='ignore')
                
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(output_text)
                
                exported_files.append({
                    'type': report_type,
                    'name': report_name,
                    'file': output_file
                })
                logger.info(f"✅ {report_name} 已导出: {output_file.name}")
            else:
                logger.warning(f"⚠️ {report_name} 导出失败")
                
        except Exception as e:
            logger.error(f"❌ 导出 {report_name} 失败: {e}")
    
    return exported_files


def create_email_content(exported_files):
    """创建邮件内容"""
    logger.info("📧 正在创建邮件内容...")
    
    # 获取 LSTM 实时预测
    try:
        from utils.lstm_monitor import get_lstm_prediction_report
        lstm_report = get_lstm_prediction_report()
        has_lstm = True
    except Exception as e:
        logger.warning(f"⚠️  LSTM 预测失败: {e}")
        lstm_report = None
        has_lstm = False
    
    # 创建多部分邮件
    msg = MIMEMultipart()
    msg['From'] = EMAIL_CONFIG['sender_email']
    msg['To'] = EMAIL_CONFIG['recipient_email']
    msg['Subject'] = f"🤖 AI 交易系统每日报告 - {datetime.now().strftime('%Y-%m-%d')}"
    
    # 创建 HTML 正文
    html_body = f"""
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
            .header {{ background-color: #4CAF50; color: white; padding: 20px; text-align: center; }}
            .content {{ padding: 20px; }}
            .report-item {{ background-color: #f9f9f9; padding: 15px; margin: 10px 0; border-left: 4px solid #4CAF50; }}
            .footer {{ background-color: #f1f1f1; padding: 10px; text-align: center; font-size: 12px; }}
            .success {{ color: #4CAF50; }}
            .warning {{ color: #ff9800; }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>🤖 AI 交易系统每日报告</h1>
            <p>{datetime.now().strftime('%Y年%m月%d日 %H:%M')}</p>
        </div>
        
        <div class="content">
            <h2>📊 报告概览</h2>
            <p>您好！以下是 AI 交易系统的每日自动报告：</p>
            
            <h3>📋 包含的报告:</h3>
    """
    
    for item in exported_files:
        html_body += f"""
            <div class="report-item">
                <strong>✅ {item['name']}</strong><br>
                <small>文件: {item['file'].name}</small>
            </div>
        """
    
    html_body += f"""
            <h3>💡 使用说明:</h3>
            <ul>
                <li>附件中包含详细的 TXT 格式报告</li>
                <li>可以用记事本或 VS Code 打开查看</li>
                <li>建议每日查看以了解系统状态</li>
            </ul>
    """
    
    # 添加 LSTM 预测部分
    if has_lstm and lstm_report:
        pred = lstm_report.get('prediction', {})
        health = lstm_report.get('model_health', {})
        
        if pred.get('status') == 'success':
            direction = pred['prediction']['direction']
            confidence = pred['prediction']['confidence']
            probs = pred['prediction']['probabilities']
            
            # 根据方向设置颜色
            color_map = {
                'UP': '#4CAF50',
                'DOWN': '#f44336',
                'SIDEWAYS': '#ff9800'
            }
            color = color_map.get(direction, '#666')
            
            html_body += f"""
            <h3>🤖 LSTM 实时预测 (EURUSD M15)</h3>
            <div class="report-item" style="border-left-color: {color};">
                <strong style="color: {color}; font-size: 18px;">{direction}</strong><br>
                <small>置信度: {confidence:.1%}</small><br><br>
                <strong>概率分布:</strong><br>
                • 上涨: {probs['up']:.1%}<br>
                • 震荡: {probs['sideways']:.1%}<br>
                • 下跌: {probs['down']:.1%}
            </div>
            """
        
        # 模型健康状态
        status_color = {
            'healthy': '#4CAF50',
            'warning': '#ff9800',
            'critical': '#f44336'
        }.get(health.get('status', 'unknown'), '#666')
        
        html_body += f"""
            <div class="report-item" style="border-left-color: {status_color};">
                <strong>🏥 模型健康状态:</strong> <span style="color: {status_color};">{health.get('status', 'unknown').upper()}</span><br>
                <small>准确率: {health.get('accuracy', 0):.1%} | 最后训练: {health.get('last_trained', 'Unknown')}</small>
            </div>
        """
    
    html_body += f"""
            <h3>⚙️ 系统信息:</h3>
            <ul>
                <li>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</li>
                <li>报告数量: {len(exported_files)} 个</li>
                <li>发送状态: <span class="success">✅ 成功</span></li>
            </ul>
        </div>
        
        <div class="footer">
            <p>此邮件由 AI 交易系统自动发送 | 请勿回复</p>
            <p>如有问题，请联系系统管理员</p>
        </div>
    </body>
    </html>
    """
    
    msg.attach(MIMEText(html_body, 'html', 'utf-8'))
    
    # 添加 TXT 附件
    for item in exported_files:
        try:
            with open(item['file'], 'rb') as f:
                attachment = MIMEBase('application', 'octet-stream')
                attachment.set_payload(f.read())
                encoders.encode_base64(attachment)
                attachment.add_header(
                    'Content-Disposition',
                    f'attachment; filename="{item["file"].name}"'
                )
                msg.attach(attachment)
                logger.info(f"📎 已添加附件: {item['file'].name}")
        except Exception as e:
            logger.error(f"❌ 添加附件失败 {item['file'].name}: {e}")
    
    return msg


def send_email(msg):
    """发送邮件"""
    logger.info("📤 正在发送邮件...")
    
    try:
        # 连接 SMTP 服务器
        server = smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port'])
        server.ehlo()
        server.starttls()
        server.ehlo()
        
        # 登录
        server.login(EMAIL_CONFIG['sender_email'], EMAIL_CONFIG['sender_password'])
        
        # 发送
        server.sendmail(
            EMAIL_CONFIG['sender_email'],
            EMAIL_CONFIG['recipient_email'],
            msg.as_string()
        )
        
        server.quit()
        
        logger.info("✅ 邮件发送成功！")
        logger.info(f"   发送方: {EMAIL_CONFIG['sender_email']}")
        logger.info(f"   接收方: {EMAIL_CONFIG['recipient_email']}")
        logger.info(f"   主题: {msg['Subject']}")
        
        return True
        
    except smtplib.SMTPAuthenticationError:
        logger.error("❌ 邮箱认证失败，请检查邮箱地址和授权码")
        return False
    except smtplib.SMTPException as e:
        logger.error(f"❌ SMTP 错误: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ 邮件发送失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def cleanup_old_exports(days=7):
    """清理旧的导出文件"""
    logger.info(f"🧹 正在清理 {days} 天前的导出文件...")
    
    try:
        cutoff_date = datetime.now().timestamp() - (days * 86400)
        deleted_count = 0
        
        for file in EXPORT_DIR.glob('*.txt'):
            if file.stat().st_mtime < cutoff_date:
                file.unlink()
                deleted_count += 1
        
        if deleted_count > 0:
            logger.info(f"✅ 已删除 {deleted_count} 个旧文件")
        else:
            logger.info("ℹ️  没有需要清理的文件")
            
    except Exception as e:
        logger.error(f"❌ 清理失败: {e}")


def main():
    """主函数"""
    logger.info("="*80)
    logger.info("🚀 开始执行每日报告自动发送任务")
    logger.info(f"⏰ 执行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*80)
    
    # 步骤 1: 生成报告
    if not generate_reports():
        logger.error("❌ 报告生成失败，任务终止")
        return False
    
    # 步骤 2: 导出为 TXT
    exported_files = export_reports_to_txt()
    
    if not exported_files:
        logger.error("❌ 没有成功导出任何报告，任务终止")
        return False
    
    # 步骤 3: 创建邮件
    msg = create_email_content(exported_files)
    
    # 步骤 4: 发送邮件
    success = send_email(msg)
    
    # 步骤 5: 清理旧文件
    cleanup_old_exports(days=7)
    
    logger.info("="*80)
    if success:
        logger.info("✅ 每日报告发送任务完成！")
    else:
        logger.error("❌ 每日报告发送任务失败！")
    logger.info("="*80)
    
    return success


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
