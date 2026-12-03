"""
自动总结定时任务
每天固定时间生成系统报告

用法:
    py utils/schedule_summary.py
    
或添加到 Windows 任务计划程序
"""

import sys
import os
from pathlib import Path
from datetime import datetime
import schedule
import time

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from utils.auto_summary import AutoSummaryGenerator
from loguru import logger


def run_daily_summary():
    """执行每日总结"""
    try:
        logger.info("="*80)
        logger.info(f"📊 开始执行每日总结 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("="*80)
        
        generator = AutoSummaryGenerator(str(project_root))
        reports = generator.generate_all_reports()
        
        logger.info("✅ 每日总结执行完成")
        
        # 可选：发送通知（邮件、钉钉等）
        # send_notification(reports)
        
    except Exception as e:
        logger.error(f"❌ 每日总结执行失败: {e}")
        import traceback
        logger.error(traceback.format_exc())


def main():
    """主函数"""
    logger.info("🕒 自动总结定时任务启动")
    logger.info(f"   项目根目录: {project_root}")
    logger.info(f"   报告目录: {project_root / 'reports'}")
    
    # 立即执行一次
    logger.info("\n⚡ 执行首次报告生成...")
    run_daily_summary()
    
    # 设置定时任务
    # 每天早上 8:00 执行
    schedule.every().day.at("08:00").do(run_daily_summary)
    
    # 或者每小时执行一次（用于测试）
    # schedule.every().hour.do(run_daily_summary)
    
    logger.info("\n⏰ 定时任务已设置:")
    logger.info("   • 每日 08:00 生成报告")
    logger.info("   • 按 Ctrl+C 停止服务")
    
    # 保持运行
    try:
        while True:
            schedule.run_pending()
            time.sleep(60)  # 每分钟检查一次
    except KeyboardInterrupt:
        logger.info("\n👋 定时任务已停止")


if __name__ == "__main__":
    main()
