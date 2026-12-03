"""
快速测试邮件发送功能
"""

import sys
import os
from pathlib import Path
import smtplib
from email.mime.text import MIMEText
from datetime import datetime

# 从 .env 文件加载环境变量
from dotenv import load_dotenv
load_dotenv()

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 从环境变量读取邮箱配置（避免泄露密码）
EMAIL_CONFIG = {
    'smtp_server': 'smtp.qq.com',
    'smtp_port': 587,
    'sender_email': os.environ.get('EMAIL_SENDER', ''),
    'sender_password': os.environ.get('EMAIL_PASSWORD', ''),
    'recipient_email': os.environ.get('EMAIL_RECIPIENT', ''),
}

# 验证配置
_missing_keys = [k for k, v in EMAIL_CONFIG.items() if not v and k != 'smtp_server' and k != 'smtp_port']
if _missing_keys:
    print(f"❌ 邮箱配置不完整，缺少环境变量: {_missing_keys}")
    print("   请确保 .env 文件中包含 EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT")
    sys.exit(1)

print("="*60)
print("📧 邮件发送测试")
print("="*60)
print(f"\n发送方: {EMAIL_CONFIG['sender_email']}")
print(f"接收方: {EMAIL_CONFIG['recipient_email']}")
print(f"SMTP服务器: {EMAIL_CONFIG['smtp_server']}:{EMAIL_CONFIG['smtp_port']}")
print("\n正在测试连接...")

try:
    # 创建简单测试邮件
    msg = MIMEText(f"""
    🤖 AI 交易系统 - 邮件测试
    
    测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    
    这是一封测试邮件，用于验证邮箱配置是否正确。
    
    如果收到此邮件，说明配置成功！✅
    """, 'plain', 'utf-8')
    
    msg['From'] = EMAIL_CONFIG['sender_email']
    msg['To'] = EMAIL_CONFIG['recipient_email']
    msg['Subject'] = f"🧪 邮件测试 - {datetime.now().strftime('%Y-%m-%d')}"
    
    # 连接并发送
    server = smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port'])
    server.ehlo()
    server.starttls()
    server.ehlo()
    
    print("✅ SMTP 连接成功")
    print("🔐 正在登录...")
    
    server.login(EMAIL_CONFIG['sender_email'], EMAIL_CONFIG['sender_password'])
    
    print("✅ 登录成功")
    print("📤 正在发送邮件...")
    
    server.sendmail(
        EMAIL_CONFIG['sender_email'],
        EMAIL_CONFIG['recipient_email'],
        msg.as_string()
    )
    
    server.quit()
    
    print("\n" + "="*60)
    print("✅ 测试邮件发送成功！")
    print("="*60)
    print(f"\n请检查邮箱: {EMAIL_CONFIG['recipient_email']}")
    print("主题: 🧪 邮件测试")
    print("\n如果收到邮件，说明配置正确！")
    print("接下来可以运行完整脚本: python utils/send_daily_report.py")
    
except smtplib.SMTPAuthenticationError:
    print("\n❌ 认证失败！")
    print("可能原因:")
    print("  1. 授权码错误")
    print("  2. 未开启 SMTP 服务")
    print("\n请检查:")
    print(f"  - 邮箱: {EMAIL_CONFIG['sender_email']}")
    print(f"  - 授权码: {EMAIL_CONFIG['sender_password'][:4]}...{EMAIL_CONFIG['sender_password'][-4:]}")
    print("\n解决方法:")
    print("  1. 登录 QQ 邮箱重新生成授权码")
    print("  2. 确认已开启 IMAP/SMTP 服务")
    
except Exception as e:
    print(f"\n❌ 发送失败: {e}")
    import traceback
    traceback.print_exc()
