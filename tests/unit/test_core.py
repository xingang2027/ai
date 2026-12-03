"""
AI黄金交易系统 - 核心模块单元测试
"""

import pytest
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.core.risk_controller import DailyRiskController
from src.core.mt5_connector import MT5Connector


class TestDailyRiskController:
    """测试风险控制器"""

    def test_initialization(self):
        """测试初始化"""
        config = {
            'daily': {
                'profit_target': 2.5,
                'max_loss': 2.5,
                'forced_liquidation': 2.5
            }
        }
        controller = DailyRiskController(config, initial_capital=10000.0)

        assert controller.initial_capital == 10000.0
        assert controller.profit_target == 0.025  # 2.5%
        assert controller.max_loss == 0.025  # 2.5%

    def test_profit_calculation(self):
        """测试盈利计算"""
        config = {
            'daily': {
                'profit_target': 5.0,
                'max_loss': 5.0
            }
        }
        controller = DailyRiskController(config, initial_capital=10000.0)

        # 测试正常盈利情况
        status = controller.update_equity(10500.0)
        assert status['daily_profit_pct'] == 5.0
        assert status['trading_allowed'] == True

    def test_loss_protection(self):
        """测试亏损保护"""
        config = {
            'daily': {
                'profit_target': 5.0,
                'max_loss': 2.5
            }
        }
        controller = DailyRiskController(config, initial_capital=10000.0)

        # 测试触发亏损限制
        status = controller.update_equity(9700.0)
        assert status['trading_allowed'] == False
        assert status['reason'] == 'daily_loss_limit'

    def test_consecutive_loss_protection(self):
        """测试连续亏损保护"""
        config = {
            'daily': {
                'profit_target': 5.0,
                'max_loss': 5.0
            },
            'consecutive_loss_protection': {
                'enabled': True,
                'pause_trading_after': 3,
                'pause_duration_hours': 24
            }
        }
        controller = DailyRiskController(config, initial_capital=10000.0)

        # 模拟连续亏损
        controller.consecutive_losses = 3
        allowed, reason = controller.check_trading_permission()

        assert allowed == False
        assert 'consecutive_losses' in reason.lower()


class TestMT5Connector:
    """测试MT5连接器"""

    def test_initialization(self):
        """测试初始化"""
        config = {
            'login': 123456,
            'password': 'test_password',
            'server': 'TestServer',
            'symbol': 'XAUUSD'
        }

        connector = MT5Connector(config)

        assert connector.login == 123456
        assert connector.symbol == 'XAUUSD'
        assert connector.connected == False

    def test_config_extraction(self):
        """测试配置提取"""
        config = {
            'login': 123456,
            'password': 'test_password',
            'server': 'TestServer',
            'symbol': 'XAUUSD',
            'timeout': 30000,
            'retry_count': 3
        }

        connector = MT5Connector(config)

        assert connector.timeout == 30000
        assert connector.retry_count == 3


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
