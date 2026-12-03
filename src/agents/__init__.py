"""
多智能体系统模块

提供完整的 Agent 框架和实现：
- BaseAgent: Agent 抽象基类
- TechnicalAgent: 技术分析 Agent
- FundamentalAgent: 基本面分析 Agent  
- SentimentAgent: 情绪分析 Agent
- RiskAgent: 风险管理 Agent
- DecisionFusion: 决策融合引擎
"""

from .signal_types import (
    SignalType,
    RiskLevel,
    TradingSignal,
    MultiAgentDecision,
    create_signal
)

from .base_agent import (
    BaseAgent,
    DataAgent,
    RuleBasedAgent
)

from .message_bus import (
    Message,
    MessageBus,
    message_bus,
    subscribe,
    publish,
    get_message,
    Topics
)

__version__ = "1.0.0"
__all__ = [
    # 信号类型
    'SignalType',
    'RiskLevel', 
    'TradingSignal',
    'MultiAgentDecision',
    'create_signal',
    
    # Agent 基类
    'BaseAgent',
    'DataAgent',
    'RuleBasedAgent',
    
    # 消息总线
    'Message',
    'MessageBus',
    'message_bus',
    'subscribe',
    'publish',
    'get_message',
    'Topics'
]
