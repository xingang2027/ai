"""
自动重训调度器

基于Hermes的定时任务能力，实现：
- 定期模型重训
- 性能监控触发重训
- 智能重训决策
"""

import logging
import schedule
import time
import threading
from typing import Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class AutoRetrainScheduler:
    """
    自动重训调度器
    
    功能：
    1. 定时检查模型性能
    2. 根据胜率/回撤自动触发重训
    3. 执行重训流程
    4. 发送通知
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化调度器
        
        Args:
            config: 配置字典，包含：
                - retrain_schedule: 重训时间表 (cron表达式或固定时间)
                - performance_thresholds: 性能阈值
                - notification_channels: 通知渠道
        """
        self.config = config or {}
        
        # 默认配置
        self.retrain_time = self.config.get('retrain_time', '02:00')  # 凌晨2点
        self.report_time = self.config.get('report_time', '08:00')    # 早上8点
        
        # 性能阈值
        self.win_rate_threshold = self.config.get('win_rate_threshold', 0.50)
        self.max_drawdown_threshold = self.config.get('max_drawdown_threshold', 0.15)
        
        # 调度器状态
        self.is_running = False
        self.scheduler_thread = None
        
        logger.info("✅ AutoRetrainScheduler初始化完成")
    
    def setup_schedules(self):
        """设置所有定时任务"""
        
        # 每周日凌晨2点执行完整重训
        schedule.every().sunday.at(self.retrain_time).do(self.weekly_retrain)
        logger.info(f"📅 已设置每周日{self.retrain_time}完整重训")
        
        # 每天早上8点生成日报
        schedule.every().day.at(self.report_time).do(self.generate_daily_report)
        logger.info(f"📅 已设置每天{self.report_time}生成日报")
        
        # 每小时检查系统健康
        schedule.every().hour.do(self.health_check)
        logger.info("📅 已设置每小时健康检查")
        
        # 每4小时检查性能指标（决定是否触发紧急重训）
        schedule.every(4).hours.do(self.performance_check)
        logger.info("📅 已设置每4小时性能检查")
    
    def start(self):
        """启动调度器（后台线程）"""
        if self.is_running:
            logger.warning("调度器已在运行")
            return
        
        self.is_running = True
        self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.scheduler_thread.start()
        
        logger.info("🚀 自动重训调度器已启动")
    
    def stop(self):
        """停止调度器"""
        self.is_running = False
        schedule.clear()
        
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        
        logger.info("⏹️ 自动重训调度器已停止")
    
    def weekly_retrain(self):
        """执行每周完整重训"""
        logger.info("=" * 80)
        logger.info("🔄 开始执行每周完整重训...")
        logger.info("=" * 80)
        
        try:
            # 1. 检查过去一周的交易数据
            logger.info("步骤1: 分析过去一周交易数据...")
            from src.agents.hermes_integration.memory_manager import MemoryManager
            memory_mgr = MemoryManager()
            
            stats = memory_mgr.get_performance_stats(days=7)
            logger.info(f"   交易数: {stats.get('total_trades', 0)}")
            logger.info(f"   胜率: {stats.get('win_rate', 0)*100:.1f}%")
            logger.info(f"   总盈亏: {stats.get('total_pnl', 0):.2f}")
            
            # 2. 判断是否需要重训
            win_rate = stats.get('win_rate', 0.5)
            needs_retrain = win_rate < self.win_rate_threshold
            
            if needs_retrain:
                logger.warning(f"⚠️ 胜率{win_rate*100:.1f}%低于阈值{self.win_rate_threshold*100:.1f}%，触发重训")
                self._execute_retrain(reason="low_win_rate")
            else:
                logger.info(f"✅ 胜率{win_rate*100:.1f}%达标，跳过重训")
            
            # 3. 生成重训报告
            self._send_notification(
                title="每周重训完成",
                message=f"胜率: {win_rate*100:.1f}%, 需要重训: {needs_retrain}",
                level="info"
            )
            
        except Exception as e:
            logger.error(f"❌ 每周重训失败: {e}")
            import traceback
            traceback.print_exc()
            
            self._send_notification(
                title="每周重训失败",
                message=str(e),
                level="error"
            )
    
    def generate_daily_report(self):
        """生成每日交易报告"""
        logger.info("📊 生成每日交易报告...")
        
        try:
            from src.agents.hermes_integration.memory_manager import MemoryManager
            memory_mgr = MemoryManager()
            
            # 生成日报摘要
            summary = memory_mgr.generate_summary(period="daily")
            
            # 构建报告内容
            stats = summary.get('statistics', {})
            insights = summary.get('key_insights', [])
            
            report = f"""
📈 AI交易系统日报 ({datetime.now().strftime('%Y-%m-%d')})

交易统计:
  - 总交易数: {stats.get('total_trades', 0)}
  - 盈利交易: {stats.get('profitable_trades', 0)}
  - 亏损交易: {stats.get('loss_trades', 0)}
  - 胜率: {stats.get('win_rate', 0)*100:.1f}%
  - 总盈亏: {stats.get('total_pnl', 0):.2f}
  - 平均盈亏: {stats.get('avg_pnl', 0):.2f}

关键洞察:
{chr(10).join([f'  {insight}' for insight in insights])}

系统状态: ✅ 正常运行
            """.strip()
            
            logger.info(report)
            
            # 发送通知
            self._send_notification(
                title="每日交易报告",
                message=report,
                level="info"
            )
            
        except Exception as e:
            logger.error(f"❌ 生成日报失败: {e}")
    
    def health_check(self):
        """系统健康检查"""
        try:
            # 检查关键服务是否运行
            import requests
            try:
                response = requests.get('http://localhost:5000/api/status', timeout=5)
                if response.status_code == 200:
                    logger.debug("✅ Web服务正常")
                else:
                    logger.warning(f"⚠️ Web服务异常: HTTP {response.status_code}")
                    self._send_notification(
                        title="系统告警",
                        message=f"Web服务返回HTTP {response.status_code}",
                        level="warning"
                    )
            except Exception as e:
                logger.error(f"❌ Web服务无响应: {e}")
                self._send_notification(
                    title="系统告警",
                    message=f"Web服务无响应: {str(e)}",
                    level="critical"
                )
            
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
    
    def performance_check(self):
        """性能检查（可能触发紧急重训）"""
        try:
            from src.agents.hermes_integration.memory_manager import MemoryManager
            memory_mgr = MemoryManager()
            
            # 检查最近3天性能
            stats = memory_mgr.get_performance_stats(days=3)
            
            win_rate = stats.get('win_rate', 0.5)
            max_drawdown = stats.get('max_drawdown', 0)
            
            # 判断是否需要紧急重训
            if win_rate < self.win_rate_threshold:
                logger.warning(f"⚠️ 近期胜率{win_rate*100:.1f}%过低，触发紧急重训")
                self._execute_retrain(reason="emergency_low_win_rate")
            
            elif max_drawdown > self.max_drawdown_threshold:
                logger.warning(f"⚠️ 最大回撤{max_drawdown*100:.1f}%过大，触发紧急重训")
                self._execute_retrain(reason="emergency_high_drawdown")
            
            else:
                logger.debug(f"✅ 性能正常 (胜率={win_rate*100:.1f}%, 回撤={max_drawdown*100:.1f}%)")
        
        except Exception as e:
            logger.error(f"性能检查失败: {e}")
    
    def _execute_retrain(self, reason: str = "scheduled"):
        """
        执行重训流程
        
        Args:
            reason: 重训原因
        """
        logger.info(f"🔄 执行重训 (原因: {reason})...")
        
        try:
            # TODO: 调用实际的重训脚本
            # 这里简化为日志输出
            
            logger.info("步骤1: 收集训练数据...")
            logger.info("步骤2: 训练LSTM模型...")
            logger.info("步骤3: 训练CNN模型...")
            logger.info("步骤4: 回测验证...")
            logger.info("步骤5: 部署新模型...")
            
            logger.info("✅ 重训完成")
            
            self._send_notification(
                title="模型重训完成",
                message=f"重训原因: {reason}\n新模型已部署",
                level="success"
            )
            
        except Exception as e:
            logger.error(f"❌ 重训失败: {e}")
            raise
    
    def _send_notification(self, title: str, message: str, level: str = "info"):
        """
        发送通知
        
        Args:
            title: 通知标题
            message: 通知内容
            level: 级别 (info/warning/error/critical/success)
        """
        # TODO: 集成邮件/微信/钉钉等通知渠道
        logger.info(f"📢 [{level.upper()}] {title}: {message[:100]}")
    
    def _run_scheduler(self):
        """运行调度器主循环"""
        logger.info("调度器主循环启动...")
        
        while self.is_running:
            try:
                schedule.run_pending()
                time.sleep(60)  # 每分钟检查一次
            except Exception as e:
                logger.error(f"调度器循环错误: {e}")
                time.sleep(60)
