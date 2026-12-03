"""
🚀 Self-Improving Strategy System - 自我改进策略系统

独立的策略优化与执行系统，包含：
- 市场状态识别
- 策略库管理
- 智能策略切换
- 性能追踪与分析
- 参数自动优化
- V2.0功能集成（智能挂单、分批止盈）
"""

__version__ = "1.0.0"
__author__ = "AI Trading System"

from .core.market_state_detector import AdvancedMarketStateDetector
from .core.strategy_library import StrategyLibrary
from .core.performance_tracker import PerformanceTracker
from .core.strategy_optimizer import StrategyOptimizer
from .execution.execution_manager import ExecutionManager

__all__ = [
    'AdvancedMarketStateDetector',
    'StrategyLibrary', 
    'PerformanceTracker',
    'StrategyOptimizer',
    'ExecutionManager'
]
