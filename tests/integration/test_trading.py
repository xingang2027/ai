"""
AI黄金交易系统 - 集成测试
"""

import pytest
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


class TestTradingWorkflow:
    """测试交易工作流"""

    def test_config_loading(self):
        """测试配置加载"""
        import yaml

        config_path = project_root / "config" / "mt5_config.yaml"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)

            assert 'mt5' in config
            assert 'trading' in config
            assert 'risk_management' in config

    def test_import_all_modules(self):
        """测试所有模块导入"""
        # 测试核心模块
        from src.core.mt5_connector import MT5Connector
        from src.core.risk_controller import DailyRiskController
        from src.core.order_executor import OrderExecutor

        # 测试智能体模块
        from src.agents.base_agent import BaseAgent
        from src.agents.technical_agent import TechnicalAgent
        from src.agents.risk_agent import RiskAgent
        from src.agents.signal_types import TradingSignal, SignalType

        # 测试AI模型模块
        from src.ai_models.feature_engineering import FeatureExtractor

        # 所有导入都应该成功
        assert True

    def test_agent_collaboration(self):
        """测试智能体协作"""
        from src.agents.technical_agent import TechnicalAgent
        from src.agents.risk_agent import RiskAgent
        from src.agents.decision_fusion import DecisionFusion

        # 初始化智能体
        tech_agent = TechnicalAgent()
        risk_agent = RiskAgent()
        fusion = DecisionFusion()

        # 模拟技术分析信号
        tech_signal = tech_agent.analyze({"price": 2000, "trend": "bullish"})

        # 模拟风控评估
        risk_assessment = risk_agent.evaluate({
            "account_balance": 10000,
            "current_positions": 0,
            "daily_pnl": 0
        })

        # 融合决策
        decision = fusion.combine([tech_signal, risk_assessment])

        # 决策应该是有效的信号类型
        assert decision.signal_type.value in ["BUY", "SELL", "HOLD"]


class TestAIModels:
    """测试AI模型"""

    def test_feature_extraction(self):
        """测试特征提取"""
        from src.ai_models.feature_engineering import FeatureExtractor

        extractor = FeatureExtractor()

        # 测试数据
        sample_data = {
            "close": [2000, 2001, 2002, 2003, 2004],
            "high": [2005, 2006, 2007, 2008, 2009],
            "low": [1995, 1996, 1997, 1998, 1999],
            "volume": [1000, 1100, 1200, 1300, 1400]
        }

        # 应该能提取特征
        features = extractor.extract(sample_data)
        assert features is not None


class TestRiskManagement:
    """测试风险管理"""

    def test_risk_controller_integration(self):
        """测试风险控制器集成"""
        from src.core.risk_controller import DailyRiskController

        config = {
            'daily': {
                'profit_target': 2.5,
                'max_loss': 2.5
            }
        }

        controller = DailyRiskController(config, initial_capital=10000.0)

        # 测试各种场景
        assert controller.check_trading_permission()[0] == True

        # 触发亏损
        controller.update_equity(9700.0)
        assert controller.check_trading_permission()[0] == False

        # 重置后应该可以交易
        controller.reset_daily()
        assert controller.check_trading_permission()[0] == True


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
