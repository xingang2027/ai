"""
DeepSeek 动态成本控制

根据市场波动性和成本预算自动调整分析策略
"""

from typing import Dict, Optional
from datetime import datetime
from loguru import logger


class DynamicCostController:
    """
    动态成本控制器
    
    根据以下因素动态调整分析深度：
    - 市场波动性
    - 当日/当月已用成本
    - 时间（交易时段 vs 非交易时段）
    - 重要事件临近程度
    """
    
    def __init__(self,
                 daily_budget: float = 1.0,
                 monthly_budget: float = 30.0,
                 min_analysis_interval_minutes: int = 30):
        """
        初始化成本控制器
        
        Args:
            daily_budget: 日预算（元）
            monthly_budget: 月预算（元）
            min_analysis_interval_minutes: 最小分析间隔（分钟）
        """
        self.daily_budget = daily_budget
        self.monthly_budget = monthly_budget
        self.min_interval = min_analysis_interval_minutes
        
        # 跟踪使用情况
        self.today_cost = 0.0
        self.month_cost = 0.0
        self.today_date = datetime.now().date()
        self.last_analysis_time: Optional[datetime] = None
        
        logger.info(f"✅ 动态成本控制器已初始化")
        logger.info(f"   日预算: ¥{daily_budget}")
        logger.info(f"   月预算: ¥{monthly_budget}")
        logger.info(f"   最小间隔: {min_analysis_interval_minutes}分钟")
    
    def should_analyze(self, 
                      symbol: str,
                      current_volatility: float = 1.0,
                      is_trading_hours: bool = True,
                      high_impact_event_soon: bool = False) -> Dict:
        """
        判断是否应该进行分析，以及使用什么策略
        
        Args:
            symbol: 交易品种
            current_volatility: 当前波动性（ATR或其他指标，归一化 0-2）
            is_trading_hours: 是否在交易时段
            high_impact_event_soon: 是否有高影响事件即将发生
            
        Returns:
            决策结果字典
        """
        now = datetime.now()
        
        # 检查是否需要重置日统计
        if now.date() != self.today_date:
            self._reset_daily_stats()
        
        # 检查分析间隔
        if self.last_analysis_time:
            minutes_since_last = (now - self.last_analysis_time).total_seconds() / 60
            if minutes_since_last < self.min_interval:
                return {
                    'should_analyze': False,
                    'reason': f'距离上次分析仅 {minutes_since_last:.0f} 分钟，未到最小间隔',
                    'strategy': 'none',
                    'estimated_cost': 0
                }
        
        # 计算预算使用率
        daily_usage = self.today_cost / self.daily_budget if self.daily_budget > 0 else 0
        monthly_usage = self.month_cost / self.monthly_budget if self.monthly_budget > 0 else 0
        
        # 决定分析策略
        strategy = self._determine_strategy(
            daily_usage=daily_usage,
            monthly_usage=monthly_usage,
            volatility=current_volatility,
            is_trading_hours=is_trading_hours,
            high_impact_event=high_impact_event_soon
        )
        
        # 估算成本
        estimated_cost = self._estimate_cost(strategy)
        
        # 检查是否会超预算
        if self.today_cost + estimated_cost > self.daily_budget * 1.1:  # 允许10%超额
            strategy = 'minimal'
            estimated_cost = self._estimate_cost('minimal')
            
            if self.today_cost + estimated_cost > self.daily_budget * 1.2:
                return {
                    'should_analyze': False,
                    'reason': f'日预算已用 {daily_usage*100:.1f}%，暂停分析',
                    'strategy': 'none',
                    'estimated_cost': 0
                }
        
        decision = {
            'should_analyze': True,
            'strategy': strategy,
            'estimated_cost': estimated_cost,
            'budget_status': {
                'daily_used_percent': round(daily_usage * 100, 2),
                'monthly_used_percent': round(monthly_usage * 100, 2),
                'daily_remaining': round(self.daily_budget - self.today_cost, 4),
                'monthly_remaining': round(self.monthly_budget - self.month_cost, 4)
            },
            'factors': {
                'volatility': current_volatility,
                'trading_hours': is_trading_hours,
                'high_impact_event': high_impact_event_soon
            }
        }
        
        logger.debug(f"📊 成本决策: {strategy} (日预算使用: {daily_usage*100:.1f}%)")
        
        return decision
    
    def record_cost(self, cost: float):
        """
        记录实际发生的成本
        
        Args:
            cost: 实际成本（元）
        """
        self.today_cost += cost
        self.month_cost += cost
        self.last_analysis_time = datetime.now()
        
        # 检查是否接近预算
        daily_usage = self.today_cost / self.daily_budget if self.daily_budget > 0 else 0
        
        if daily_usage > 0.9:
            logger.warning(f"⚠️  日预算已用 {daily_usage*100:.1f}% (¥{self.today_cost:.2f}/¥{self.daily_budget})")
        
        if daily_usage > 1.0:
            logger.error(f"🚨 日预算已超支! ¥{self.today_cost:.2f}/¥{self.daily_budget}")
    
    def _determine_strategy(self,
                           daily_usage: float,
                           monthly_usage: float,
                           volatility: float,
                           is_trading_hours: bool,
                           high_impact_event: bool) -> str:
        """
        根据多种因素决定分析策略
        
        Returns:
            'full' / 'hybrid' / 'light' / 'minimal'
        """
        # 基础评分（0-10）
        score = 5.0
        
        # 因素 1: 预算使用率（越低分越高）
        budget_factor = max(0, 1 - daily_usage) * 2
        score += budget_factor
        
        # 因素 2: 波动性（越高分越高）
        volatility_factor = min(volatility / 2.0, 1.0) * 2
        score += volatility_factor
        
        # 因素 3: 交易时段
        if is_trading_hours:
            score += 1
        else:
            score -= 1
        
        # 因素 4: 重要事件
        if high_impact_event:
            score += 2
        
        # 根据评分决定策略
        if score >= 8:
            return 'full'  # 完整 DeepSeek 分析
        elif score >= 6:
            return 'hybrid'  # 混合模式
        elif score >= 4:
            return 'light'  # 轻量分析（Tavily only）
        else:
            return 'minimal'  # 最小分析（关键词）
    
    def _estimate_cost(self, strategy: str) -> float:
        """
        估算不同策略的成本
        
        Args:
            strategy: 分析策略
            
        Returns:
            估算成本（元）
        """
        costs = {
            'full': 0.015,      # 3条新闻 x ¥0.005
            'hybrid': 0.010,    # 2条新闻 x ¥0.005
            'light': 0.003,     # Tavily only
            'minimal': 0.001    # 关键词分析
        }
        return costs.get(strategy, 0.005)
    
    def _reset_daily_stats(self):
        """重置日统计"""
        logger.info(f"📊 日统计重置 - 昨日成本: ¥{self.today_cost:.2f}")
        self.today_date = datetime.now().date()
        self.today_cost = 0.0
    
    def get_status(self) -> Dict:
        """获取当前状态"""
        now = datetime.now()
        
        if now.date() != self.today_date:
            self._reset_daily_stats()
        
        daily_usage = self.today_cost / self.daily_budget if self.daily_budget > 0 else 0
        monthly_usage = self.month_cost / self.monthly_budget if self.monthly_budget > 0 else 0
        
        return {
            'today': {
                'cost': round(self.today_cost, 4),
                'budget': self.daily_budget,
                'usage_percent': round(daily_usage * 100, 2),
                'remaining': round(self.daily_budget - self.today_cost, 4)
            },
            'month': {
                'cost': round(self.month_cost, 4),
                'budget': self.monthly_budget,
                'usage_percent': round(monthly_usage * 100, 2),
                'remaining': round(self.monthly_budget - self.month_cost, 4)
            },
            'last_analysis': self.last_analysis_time.isoformat() if self.last_analysis_time else None,
            'min_interval_minutes': self.min_interval
        }
    
    def get_usage_summary(self) -> Dict:
        """获取成本使用摘要（前端友好格式）"""
        now = datetime.now()
        
        if now.date() != self.today_date:
            self._reset_daily_stats()
        
        # 计算预计月度成本
        days_in_month = 30
        current_day = now.day
        estimated_monthly = (self.month_cost / max(current_day, 1)) * days_in_month if current_day > 0 else 0
        
        # 计算节省（假设没有缓存的情况）
        cache_savings = self.today_cost * 0.4  # 假设缓存节省了 40%
        estimated_monthly_savings = cache_savings * (days_in_month / max(current_day, 1))
        
        return {
            'today_cost': round(self.today_cost, 4),
            'daily_budget': self.daily_budget,
            'monthly_cost': round(self.month_cost, 4),
            'monthly_budget': self.monthly_budget,
            'estimated_monthly_cost': round(estimated_monthly, 4),
            'estimated_monthly_savings': round(estimated_monthly_savings, 4),
            'last_analysis': self.last_analysis_time.isoformat() if self.last_analysis_time else None,
            'min_interval_minutes': self.min_interval
        }
    
    def reset_daily_stats(self):
        """重置今日统计"""
        self.today_cost = 0.0
        self.today_requests = 0
        logger.info("✅ 今日成本统计已重置")
    
    def reset_monthly_stats(self):
        """重置本月统计"""
        self.month_cost = 0.0
        self.month_requests = 0
        logger.info("✅ 本月成本统计已重置")


# 全局实例
_global_cost_controller = None


def get_cost_controller(**kwargs) -> DynamicCostController:
    """获取全局成本控制器实例"""
    global _global_cost_controller
    if _global_cost_controller is None:
        _global_cost_controller = DynamicCostController(**kwargs)
    return _global_cost_controller
