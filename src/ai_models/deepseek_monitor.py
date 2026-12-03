"""
DeepSeek API 监控与告警系统

功能：
- 实时监控 API 调用状态
- 性能指标追踪
- 成本监控
- 异常告警
"""

import os
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from loguru import logger


class DeepSeekMonitor:
    """
    DeepSeek API 监控器
    
    监控指标：
    - API 调用成功率
    - 平均响应时间
    - 每日/每月成本
    - JSON 解析失败率
    - 缓存命中率
    """
    
    def __init__(self, 
                 daily_cost_limit: float = 1.0,
                 monthly_cost_limit: float = 30.0,
                 min_success_rate: float = 90.0,
                 max_response_time: float = 10.0):
        """
        初始化监控器
        
        Args:
            daily_cost_limit: 每日成本上限（元）
            monthly_cost_limit: 月度成本上限（元）
            min_success_rate: 最低成功率阈值（%）
            max_response_time: 最大响应时间阈值（秒）
        """
        self.daily_cost_limit = daily_cost_limit
        self.monthly_cost_limit = monthly_cost_limit
        self.min_success_rate = min_success_rate
        self.max_response_time = max_response_time
        
        # 记录数据
        self.requests_log: List[Dict] = []
        self.alerts: List[Dict] = []
        
        # 今日统计
        self.today_date = datetime.now().date()
        self.today_requests = 0
        self.today_failures = 0
        self.today_cost = 0.0
        self.today_total_response_time = 0.0
        
        # 本月统计
        self.month_requests = 0
        self.month_failures = 0
        self.month_cost = 0.0
        
        logger.info("✅ DeepSeek 监控器已初始化")
        logger.info(f"   日成本限制: ¥{daily_cost_limit}")
        logger.info(f"   月成本限制: ¥{monthly_cost_limit}")
        logger.info(f"   最低成功率: {min_success_rate}%")
        logger.info(f"   最大响应时间: {max_response_time}s")
    
    def record_request(self, 
                      success: bool, 
                      response_time: float, 
                      cost: float = 0.0,
                      tokens: int = 0,
                      error: str = ""):
        """
        记录一次 API 请求
        
        Args:
            success: 是否成功
            response_time: 响应时间（秒）
            cost: 成本（元）
            tokens: Token 用量
            error: 错误信息（如果有）
        """
        now = datetime.now()
        
        # 检查是否需要重置日统计
        if now.date() != self.today_date:
            self._reset_daily_stats()
        
        # 更新统计
        self.today_requests += 1
        self.month_requests += 1
        
        if not success:
            self.today_failures += 1
            self.month_failures += 1
        
        self.today_cost += cost
        self.month_cost += cost
        self.today_total_response_time += response_time
        
        # 记录日志
        log_entry = {
            'timestamp': now,
            'success': success,
            'response_time': response_time,
            'cost': cost,
            'tokens': tokens,
            'error': error
        }
        self.requests_log.append(log_entry)
        
        # 保留最近 1000 条记录
        if len(self.requests_log) > 1000:
            self.requests_log = self.requests_log[-1000:]
        
        # 检查告警
        self._check_alerts(log_entry)
    
    def _reset_daily_stats(self):
        """重置日统计"""
        logger.info(f"📊 日统计重置 - 昨日: {self.today_requests}次请求, "
                   f"成功率: {self._calculate_daily_success_rate():.1f}%, "
                   f"成本: ¥{self.today_cost:.2f}")
        
        self.today_date = datetime.now().date()
        self.today_requests = 0
        self.today_failures = 0
        self.today_cost = 0.0
        self.today_total_response_time = 0.0
    
    def _calculate_daily_success_rate(self) -> float:
        """计算今日成功率"""
        if self.today_requests == 0:
            return 100.0
        return (self.today_requests - self.today_failures) / self.today_requests * 100
    
    def _calculate_monthly_success_rate(self) -> float:
        """计算本月成功率"""
        if self.month_requests == 0:
            return 100.0
        return (self.month_requests - self.month_failures) / self.month_requests * 100
    
    def _get_average_response_time(self) -> float:
        """获取今日平均响应时间"""
        if self.today_requests == 0:
            return 0.0
        return self.today_total_response_time / self.today_requests
    
    def _check_alerts(self, log_entry: Dict):
        """
        检查是否需要触发告警
        
        Args:
            log_entry: 请求日志
        """
        alerts_triggered = []
        
        # 1. 成本告警
        if self.today_cost >= self.daily_cost_limit:
            alert = {
                'type': 'DAILY_COST_EXCEEDED',
                'severity': 'WARNING',
                'message': f'⚠️  今日成本已达 ¥{self.today_cost:.2f}，超过限制 ¥{self.daily_cost_limit}',
                'timestamp': datetime.now(),
                'value': self.today_cost,
                'limit': self.daily_cost_limit
            }
            alerts_triggered.append(alert)
        
        if self.month_cost >= self.monthly_cost_limit:
            alert = {
                'type': 'MONTHLY_COST_EXCEEDED',
                'severity': 'CRITICAL',
                'message': f'🚨 本月成本已达 ¥{self.month_cost:.2f}，超过限制 ¥{self.monthly_cost_limit}',
                'timestamp': datetime.now(),
                'value': self.month_cost,
                'limit': self.monthly_cost_limit
            }
            alerts_triggered.append(alert)
        
        # 2. 成功率告警
        success_rate = self._calculate_daily_success_rate()
        if success_rate < self.min_success_rate and self.today_requests >= 10:
            alert = {
                'type': 'LOW_SUCCESS_RATE',
                'severity': 'WARNING',
                'message': f'⚠️  今日成功率 {success_rate:.1f}% 低于阈值 {self.min_success_rate}%',
                'timestamp': datetime.now(),
                'value': success_rate,
                'threshold': self.min_success_rate
            }
            alerts_triggered.append(alert)
        
        # 3. 响应时间告警
        if log_entry['response_time'] > self.max_response_time:
            alert = {
                'type': 'SLOW_RESPONSE',
                'severity': 'INFO',
                'message': f'ℹ️  响应时间 {log_entry["response_time"]:.1f}s 超过阈值 {self.max_response_time}s',
                'timestamp': datetime.now(),
                'value': log_entry['response_time'],
                'threshold': self.max_response_time
            }
            alerts_triggered.append(alert)
        
        # 4. 连续失败告警
        recent_failures = sum(
            1 for req in self.requests_log[-5:] 
            if not req['success']
        )
        if recent_failures >= 3:
            alert = {
                'type': 'CONSECUTIVE_FAILURES',
                'severity': 'CRITICAL',
                'message': f'🚨 最近5次请求中有{recent_failures}次失败，API可能不可用',
                'timestamp': datetime.now(),
                'value': recent_failures,
                'threshold': 3
            }
            alerts_triggered.append(alert)
        
        # 记录并输出告警
        for alert in alerts_triggered:
            self.alerts.append(alert)
            
            # 根据严重程度输出不同级别的日志
            if alert['severity'] == 'CRITICAL':
                logger.error(alert['message'])
            elif alert['severity'] == 'WARNING':
                logger.warning(alert['message'])
            else:
                logger.info(alert['message'])
        
        return alerts_triggered
    
    def get_status(self) -> Dict:
        """
        获取当前监控状态
        
        Returns:
            状态字典
        """
        success_rate = self._calculate_daily_success_rate()
        avg_response_time = self._get_average_response_time()
        health = self._assess_health()
        
        return {
            'today_requests': self.today_requests,
            'today_failures': self.today_failures,
            'success_rate_percent': round(success_rate, 2),
            'avg_response_time': round(avg_response_time, 2),
            'today_cost': round(self.today_cost, 4),
            'daily_cost_limit': self.daily_cost_limit,
            'month_requests': self.month_requests,
            'month_failures': self.month_failures,
            'month_cost': round(self.month_cost, 4),
            'monthly_cost_limit': self.monthly_cost_limit,
            'alerts_count': len(self.alerts),
            'recent_alerts': self.alerts[-5:] if self.alerts else [],
            'health_status': health.upper()  # HEALTHY / WARNING / CRITICAL
        }
    
    def _assess_health(self) -> str:
        """
        评估系统健康状态
        
        Returns:
            'healthy' / 'warning' / 'critical'
        """
        # 检查关键指标
        if self.today_cost >= self.daily_cost_limit:
            return 'critical'
        
        if self.month_cost >= self.monthly_cost_limit:
            return 'critical'
        
        success_rate = self._calculate_daily_success_rate()
        if success_rate < self.min_success_rate and self.today_requests >= 10:
            return 'warning'
        
        avg_response = self._get_average_response_time()
        if avg_response > self.max_response_time * 1.5:
            return 'warning'
        
        return 'healthy'
    
    def get_recent_alerts(self, count: int = 10) -> List[Dict]:
        """获取最近的告警"""
        return self.alerts[-count:]
    
    def clear_alerts(self):
        """清空告警历史"""
        self.alerts.clear()
        logger.info("🗑️  告警历史已清空")
    
    def export_report(self) -> str:
        """
        生成监控报告
        
        Returns:
            报告文本
        """
        status = self.get_status()
        
        report = f"""
╔═══════════════════════════════════════════════════════════╗
║          DeepSeek API 监控报告                           ║
║          {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}                    
╚═══════════════════════════════════════════════════════════╝

📊 今日统计
├─ 请求次数: {status['today']['requests']}
├─ 失败次数: {status['today']['failures']}
├─ 成功率: {status['today']['success_rate_percent']}%
├─ 平均响应时间: {status['today']['average_response_time']}s
├─ 成本: ¥{status['today']['cost_yuan']} / ¥{status['today']['cost_limit_yuan']} ({status['today']['cost_usage_percent']}%)

📈 本月统计
├─ 请求次数: {status['month']['requests']}
├─ 失败次数: {status['month']['failures']}
├─ 成功率: {status['month']['success_rate_percent']}%
├─ 成本: ¥{status['month']['cost_yuan']} / ¥{status['month']['cost_limit_yuan']} ({status['month']['cost_usage_percent']}%)

🚨 告警统计
├─ 总告警数: {status['alerts']['total_count']}
└─ 最近告警: {len(status['alerts']['recent_alerts'])} 条

💚 健康状态: {status['health'].upper()}
"""
        return report


# 全局监控实例（单例）
_global_monitor = None


def get_monitor(**kwargs) -> DeepSeekMonitor:
    """
    获取全局监控实例（单例模式）
    
    Args:
        **kwargs: 传递给构造函数的参数
        
    Returns:
        DeepSeekMonitor 实例
    """
    global _global_monitor
    if _global_monitor is None:
        _global_monitor = DeepSeekMonitor(**kwargs)
    return _global_monitor


def reset_monitor():
    """重置全局监控（用于测试）"""
    global _global_monitor
    if _global_monitor:
        print(_global_monitor.export_report())
    _global_monitor = None
