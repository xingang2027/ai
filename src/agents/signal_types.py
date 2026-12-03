"""
信号数据类型定义
为所有 Agent 提供统一的信号格式
"""

from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional


class SignalType(Enum):
    """信号类型枚举"""
    STRONG_BUY = 2      # 强烈买入
    BUY = 1             # 买入
    HOLD = 0            # 持有/观望
    SELL = -1           # 卖出
    STRONG_SELL = -2    # 强烈卖出
    ALLOWED = 3         # 🔧 风控通过（仅表示允许交易，不参与方向投票）
    
    @classmethod
    def from_string(cls, text: str) -> 'SignalType':
        """从字符串转换"""
        mapping = {
            'strong_buy': cls.STRONG_BUY,
            'buy': cls.BUY,
            'hold': cls.HOLD,
            'sell': cls.SELL,
            'strong_sell': cls.STRONG_SELL,
            'allowed': cls.ALLOWED,  # 🔧 新增
            'bullish': cls.BUY,
            'bearish': cls.SELL,
            'neutral': cls.HOLD
        }
        return mapping.get(text.lower(), cls.HOLD)


class RiskLevel(Enum):
    """风险等级"""
    LOW = "LOW"                  # 低风险
    NORMAL = "NORMAL"            # 正常
    WARNING = "WARNING"          # 预警
    DANGER = "DANGER"            # 危险
    CRITICAL = "CRITICAL"        # 严重


@dataclass
class TradingSignal:
    """
    交易信号数据类
    所有 Agent 的输出都使用此格式
    """
    
    # 基本信息
    agent_name: str                          # Agent 名称
    signal_type: SignalType                  # 信号类型
    confidence: float                        # 置信度 (0-1)
    
    # 时间戳
    timestamp: datetime = field(default_factory=datetime.now)
    
    # 信号详情
    reasoning: str = ""                      # 信号推理说明
    metadata: Dict = field(default_factory=dict)  # 附加元数据
    
    # 建议参数（可选）
    suggested_entry: Optional[float] = None   # 建议入场价
    suggested_stop_loss: Optional[float] = None  # 建议止损价
    suggested_take_profit: Optional[float] = None  # 建议止盈价
    suggested_position: Optional[float] = None  # 建议仓位（手数）
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'agent_name': self.agent_name,
            'signal_type': self.signal_type.name,
            'signal_value': self.signal_type.value,
            'confidence': self.confidence,
            'timestamp': self.timestamp.isoformat(),
            'reasoning': self.reasoning,
            'metadata': self.metadata,
            'suggested_entry': self.suggested_entry,
            'suggested_stop_loss': self.suggested_stop_loss,
            'suggested_take_profit': self.suggested_take_profit,
            'suggested_position': self.suggested_position
        }
    
    def to_belief(self) -> Dict[str, float]:
        """
        转换为 Dempster-Shafer 证据格式
        
        Returns:
            Dict: {'buy': prob, 'sell': prob, 'hold': prob, 'uncertain': prob}
        """
        # 🔧 特殊处理：ALLOWED信号仅表示风控通过，不参与方向投票
        if self.signal_type == SignalType.ALLOWED:
            return {
                'buy': 0.0,
                'sell': 0.0,
                'hold': 0.0,
                'uncertain': 1.0  # 完全不确定，让其他Agent决定方向
            }
        
        # 基础概率分配
        buy_prob = 0.0
        sell_prob = 0.0
        hold_prob = 0.0
        
        if self.signal_type == SignalType.STRONG_BUY:
            buy_prob = min(1.0, self.confidence * 1.2)  # 增强
        elif self.signal_type == SignalType.BUY:
            buy_prob = self.confidence
        elif self.signal_type == SignalType.STRONG_SELL:
            sell_prob = min(1.0, self.confidence * 1.2)
        elif self.signal_type == SignalType.SELL:
            sell_prob = self.confidence
        elif self.signal_type == SignalType.HOLD:
            hold_prob = self.confidence
        
        # 不确定性 = 1 - 总确定性
        total = buy_prob + sell_prob + hold_prob
        uncertain = max(0, 1.0 - total)
        
        # 归一化（如果需要）
        if total > 1.0:
            buy_prob /= total
            sell_prob /= total
            hold_prob /= total
        
        return {
            'buy': buy_prob,
            'sell': sell_prob,
            'hold': hold_prob,
            'uncertain': uncertain
        }
    
    def __str__(self) -> str:
        """字符串表示"""
        return (f"{self.agent_name}: {self.signal_type.name} "
                f"(conf={self.confidence:.2f})")


@dataclass
class MultiAgentDecision:
    """
    多 Agent 融合后的决策
    """
    
    # 最终决策
    decision: SignalType                     # 最终信号类型
    confidence: float                        # 综合置信度
    
    # 各 Agent 贡献
    agent_signals: Dict[str, TradingSignal]  # 各 Agent 的原始信号
    combined_belief: Dict[str, float]        # 组合后的证据
    
    # 决策详情
    agreement_count: int                     # 同意的 Agent 数量
    disagreement_count: int                  # 反对的 Agent 数量
    veto_used: bool                          # 是否使用否决权
    
    # 执行参数
    position_size: float = 0.0               # 最终仓位
    reasoning: str = ""                      # 决策理由
    market_data: Optional[Dict] = None       # 🎯 V2.0: 市场数据（包含支撑阻力位）
    
    # 时间戳
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        agent_signals_dict = {}
        for name, signal in self.agent_signals.items():
            if hasattr(signal, 'to_dict'):
                agent_signals_dict[name] = signal.to_dict()
            elif isinstance(signal, dict):
                agent_signals_dict[name] = signal
            else:
                agent_signals_dict[name] = str(signal)
        
        return {
            'decision': self.decision.name,
            'decision_value': self.decision.value,
            'confidence': self.confidence,
            'agreement_count': self.agreement_count,
            'disagreement_count': self.disagreement_count,
            'veto_used': self.veto_used,
            'position_size': self.position_size,
            'reasoning': self.reasoning,
            'timestamp': self.timestamp.isoformat(),
            'combined_belief': self.combined_belief,
            'agent_signals': agent_signals_dict
        }
    
    def __str__(self) -> str:
        """字符串表示"""
        status = "VETO " if self.veto_used else ""
        return (f"{status}{self.decision.name} "
                f"(conf={self.confidence:.2f}, "
                f"agree={self.agreement_count}, "
                f"disagree={self.disagreement_count})")


# 便利函数
def create_signal(
    agent_name: str,
    signal: str,
    confidence: float,
    reasoning: str = "",
    **kwargs
) -> TradingSignal:
    """
    快速创建信号的工厂函数
    
    Args:
        agent_name: Agent 名称
        signal: 信号字符串 ('buy', 'sell', 'hold', etc.)
        confidence: 置信度
        reasoning: 推理说明
        **kwargs: 其他参数（entry, stop_loss, take_profit 等）
    
    Returns:
        TradingSignal 实例
    """
    return TradingSignal(
        agent_name=agent_name,
        signal_type=SignalType.from_string(signal),
        confidence=min(max(confidence, 0.0), 1.0),  # 限制在 0-1
        reasoning=reasoning,
        **kwargs
    )
