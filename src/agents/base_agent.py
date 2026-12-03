"""
Agent 抽象基类
定义所有智能体的通用接口和基础功能
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, Optional, Any
import logging

# 日志兼容处理
try:
    from loguru import logger
except ImportError:
    import logging as base_logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

from .signal_types import TradingSignal, SignalType


class BaseAgent(ABC):
    """
    Agent 抽象基类
    
    所有智能体必须继承此类并实现 analyze() 方法
    """
    
    def __init__(self, name: str, config: Optional[Dict] = None):
        """
        初始化 Agent
        
        Args:
            name: Agent 名称
            config: 配置字典
        """
        self.name = name
        self.config = config or {}
        self.is_initialized = False
        self.last_analysis_time: Optional[datetime] = None
        self.last_signal: Optional[TradingSignal] = None
        
        # 性能统计
        self.stats = {
            'total_signals': 0,
            'correct_predictions': 0,
            'wrong_predictions': 0,
            'accuracy_rate': 0.0
        }
        
        # 标记为已初始化
        self.is_initialized = True
        
        logger.info(f"🤖 {self.name} 初始化完成")
    
    @abstractmethod
    def analyze(self, market_data: Dict) -> Optional[TradingSignal]:
        """
        分析市场数据并生成交易信号
        
        Args:
            market_data: 市场数据字典
        
        Returns:
            TradingSignal 或 None（无明确信号）
        """
        pass
    
    def get_status(self) -> Dict:
        """获取 Agent 状态"""
        return {
            'name': self.name,
            'initialized': self.is_initialized,
            'last_analysis': self.last_analysis_time.isoformat() if self.last_analysis_time else None,
            'last_signal': self.last_signal.to_dict() if self.last_signal else None,
            'stats': self.stats
        }
    
    def update_stats(self, signal: TradingSignal, actual_outcome: float):
        """
        更新预测准确率统计
        
        Args:
            signal: 之前发出的信号
            actual_outcome: 实际结果（1=盈利，-1=亏损，0=持平）
        """
        self.stats['total_signals'] += 1
        
        predicted_direction = signal.signal_type.value
        
        # 判断预测是否正确
        if (predicted_direction > 0 and actual_outcome > 0) or \
           (predicted_direction < 0 and actual_outcome < 0):
            self.stats['correct_predictions'] += 1
        elif predicted_direction != 0:
            self.stats['wrong_predictions'] += 1
        
        # 计算准确率
        total = self.stats['correct_predictions'] + self.stats['wrong_predictions']
        if total > 0:
            self.stats['accuracy_rate'] = self.stats['correct_predictions'] / total
    
    def initialize(self) -> bool:
        """
        初始化 Agent（可选的初始化步骤）
        
        Returns:
            bool: 是否成功初始化
        """
        self.is_initialized = True
        logger.info(f"✅ {self.name} 已激活")
        return True
    
    def cleanup(self):
        """清理资源（子类可重写）"""
        pass
    
    def __str__(self) -> str:
        """字符串表示"""
        status = "Active" if self.is_initialized else "Inactive"
        return f"{self.name} ({status})"


class DataAgent(BaseAgent):
    """
    数据驱动 Agent 基类
    提供数据缓存和更新机制
    """
    
    def __init__(self, name: str, config: Optional[Dict] = None):
        super().__init__(name, config)
        self.data_cache: Dict[str, Any] = {}
        self.cache_timestamp: Dict[str, datetime] = {}
        self.cache_ttl: int = self.config.get('cache_ttl', 300)  # 5 分钟默认 TTL
    
    def _get_cached_data(self, key: str) -> Optional[Any]:
        """获取缓存数据"""
        if key in self.data_cache:
            age = (datetime.now() - self.cache_timestamp[key]).total_seconds()
            if age < self.cache_ttl:
                return self.data_cache[key]
            else:
                # 过期数据，删除
                del self.data_cache[key]
                del self.cache_timestamp[key]
        return None
    
    def _set_cached_data(self, key: str, value: Any):
        """设置缓存数据"""
        self.data_cache[key] = value
        self.cache_timestamp[key] = datetime.now()
    
    def clear_cache(self):
        """清空缓存"""
        self.data_cache.clear()
        self.cache_timestamp.clear()
        logger.debug(f"{self.name} 缓存已清空")


class RuleBasedAgent(DataAgent):
    """
    规则驱动 Agent 基类
    提供规则引擎支持
    """
    
    def __init__(self, name: str, config: Optional[Dict] = None):
        super().__init__(name, config)
        self.rules: Dict[str, callable] = {}  # 规则名称 -> 检查函数
        self.rule_weights: Dict[str, float] = {}  # 规则权重
    
    def add_rule(self, name: str, rule_func: callable, weight: float = 1.0):
        """
        添加规则
        
        Args:
            name: 规则名称
            rule_func: 规则检查函数，返回 bool
            weight: 规则权重
        """
        self.rules[name] = rule_func
        self.rule_weights[name] = weight
        logger.debug(f"{self.name} 添加规则：{name} (weight={weight})")
    
    def evaluate_rules(self, data: Dict) -> Dict[str, bool]:
        """
        评估所有规则
        
        Args:
            data: 输入数据
        
        Returns:
            Dict: {规则名：是否触发}
        """
        results = {}
        for rule_name, rule_func in self.rules.items():
            try:
                triggered = rule_func(data)
                results[rule_name] = triggered
            except Exception as e:
                logger.error(f"{self.name} 规则 {rule_name} 执行失败：{e}")
                results[rule_name] = False
        
        return results
    
    def calculate_signal_from_rules(
        self, 
        rule_results: Dict[str, bool],
        bullish_rules: list,
        bearish_rules: list
    ) -> tuple:
        """
        基于规则结果计算信号（🎯 V2.1 动态置信度优化）
        
        Args:
            rule_results: 规则触发结果
            bullish_rules: 看涨规则列表
            bearish_rules: 看跌规则列表
        
        Returns:
            (SignalType, confidence, reasoning)
        """
        bullish_score = 0.0
        bearish_score = 0.0
        
        # 计算看涨得分
        for rule in bullish_rules:
            if rule_results.get(rule, False):
                bullish_score += self.rule_weights.get(rule, 1.0)
        
        # 计算看跌得分
        for rule in bearish_rules:
            if rule_results.get(rule, False):
                bearish_score += self.rule_weights.get(rule, 1.0)
        
        # 🎯 V2.1 修复：引入基准分母，避免单规则永远100%的问题
        max_possible_score = sum(self.rule_weights.values())  # 所有规则权重之和
        max_score = max(bullish_score, bearish_score)
        total_score = bullish_score + bearish_score
        
        if max_score == 0:
            return SignalType.HOLD, 0.0, "无明确信号"
        
        # 🎯 V2.1 新算法：相对于理论最大值的比例 + Sigmoid平滑
        import math
        raw_confidence = max_score / max(max_possible_score, 1.0)  # 0-1范围
        
        # 应用Sigmoid函数，使置信度变化更平滑且有意义
        # 中心点0.3，斜率10，确保：
        # - raw=0.1 → conf≈0.27
        # - raw=0.3 → conf≈0.50
        # - raw=0.5 → conf≈0.73
        # - raw=0.7 → conf≈0.90
        # - raw=1.0 → conf≈0.99
        confidence = 1.0 / (1.0 + math.exp(-10 * (raw_confidence - 0.3)))
        
        # 考虑多空对抗强度：如果多空都有信号，降低置信度
        if bullish_score > 0 and bearish_score > 0:
            conflict_ratio = min(bullish_score, bearish_score) / max(bullish_score, bearish_score)
            confidence *= (1.0 - 0.3 * conflict_ratio)  # 最多降低30%
        
        # 确定信号方向
        if bullish_score > bearish_score:
            signal = SignalType.BUY
            triggered_bullish = [r for r in bullish_rules if rule_results.get(r)]
            reasoning = f"看涨信号({len(triggered_bullish)}个): {', '.join(triggered_bullish[:3])}"
        else:
            signal = SignalType.SELL
            triggered_bearish = [r for r in bearish_rules if rule_results.get(r)]
            reasoning = f"看跌信号({len(triggered_bearish)}个): {', '.join(triggered_bearish[:3])}"
        
        # 限制置信度范围
        confidence = max(0.1, min(0.98, confidence))  # 最低10%，最高98%
        
        logger.debug(f"   🔢 置信度计算: raw={raw_confidence:.3f}, sigmoid={confidence:.3f}, final={confidence:.3f}")
        
        return signal, confidence, reasoning
