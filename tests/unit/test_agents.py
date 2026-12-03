"""
AI黄金交易系统 - 智能体系统单元测试
"""

import pytest
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.agents.base_agent import BaseAgent
from src.agents.signal_types import TradingSignal, SignalType


class TestBaseAgent:
    """测试基础智能体"""

    def test_initialization(self):
        """测试初始化"""
        agent = BaseAgent("TestAgent", {"test_param": 123})

        assert agent.name == "TestAgent"
        assert agent.config["test_param"] == 123

    def test_get_signal_description(self):
        """测试信号描述"""
        signal = TradingSignal(
            signal_type=SignalType.BUY,
            confidence=0.85,
            reason="Test signal"
        )

        desc = signal.get_description()
        assert "BUY" in desc
        assert "85%" in desc
        assert "Test signal" in desc

    def test_signal_creation(self):
        """测试信号创建"""
        from src.agents.signal_types import create_signal

        signal = create_signal(
            signal_type=SignalType.SELL,
            confidence=0.75,
            reason="Bearish trend"
        )

        assert signal.signal_type == SignalType.SELL
        assert signal.confidence == 0.75


class TestSignalTypes:
    """测试信号类型"""

    def test_signal_types_enum(self):
        """测试信号类型枚举"""
        assert SignalType.BUY.value == "BUY"
        assert SignalType.SELL.value == "SELL"
        assert SignalType.HOLD.value == "HOLD"

    def test_confidence_validation(self):
        """测试置信度验证"""
        signal = TradingSignal(
            signal_type=SignalType.BUY,
            confidence=0.5,
            reason="Test"
        )

        # 置信度应该在0-1之间
        assert 0 <= signal.confidence <= 1

    def test_signal_str(self):
        """测试信号字符串表示"""
        signal = TradingSignal(
            signal_type=SignalType.BUY,
            confidence=0.9,
            reason="Strong buy signal"
        )

        signal_str = str(signal)
        assert "BUY" in signal_str
        assert "90%" in signal_str


class TestMultiAgentSystem:
    """测试多智能体系统"""

    def test_agents_initialization(self):
        """测试多个智能体初始化"""
        from src.agents.technical_agent import TechnicalAgent
        from src.agents.risk_agent import RiskAgent

        tech_agent = TechnicalAgent()
        risk_agent = RiskAgent()

        assert tech_agent.name == "TechnicalAgent"
        assert risk_agent.name == "RiskAgent"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
