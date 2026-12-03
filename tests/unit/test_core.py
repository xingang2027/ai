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
        """测试连续亏损保护

        回归要点：计数必须写入 controller.state['consecutive_losses']（累加器所在位置），
        写入 controller.consecutive_losses 只会产生一个代码从不读取的实例影子属性。
        同时校验闸门依据「计数」判定，而非仅依赖 trading_paused_until 这一副产物。
        """
        config = {
            'daily': {
                'profit_target': 5.0,
                'max_loss': 5.0
            },
            'consecutive_loss_protection': {
                'enabled': True,
                'max_consecutive_losses': 3,
                'pause_trading_after': 3,
                'pause_duration_hours': 24
            }
        }
        controller = DailyRiskController(config, initial_capital=10000.0)

        assert controller.state['consecutive_losses'] == 0
        assert controller.state['trading_paused_until'] is None

        # 模拟状态恢复：计数已达阈值但不存在暂停时间戳
        controller.state['consecutive_losses'] = 3
        allowed, reason = controller.check_trading_permission()

        assert allowed == False
        assert 'consecutive_losses' in reason.lower()
        # 命中时应自愈补登暂停时间戳，避免重启后再次放行
        assert controller.state['trading_paused_until'] is not None

    def test_consecutive_loss_protection_via_record_trade(self):
        """经由真实业务入口累计亏损，验证保护生效且原因可辨识"""
        config = {
            'daily': {
                'profit_target': 5.0,
                'max_loss': 5.0
            },
            'consecutive_loss_protection': {
                'enabled': True,
                'max_consecutive_losses': 3,
                'pause_trading_after': 3,
                'pause_duration_hours': 24
            }
        }
        controller = DailyRiskController(config, initial_capital=10000.0)

        for _ in range(3):
            controller.record_trade_result(is_profit=False, profit_amount=-100.0)

        allowed, reason = controller.check_trading_permission()
        assert allowed == False
        # 不得被通用文案 "Trading disabled by risk control" 覆盖，需保留可诊断原因
        assert 'consecutive_losses' in reason.lower()

    def test_reset_daily_state_keeps_loss_state(self):
        """重置日内状态不得丢失连续亏损字段，也不得因缺键抛 KeyError"""
        config = {
            'daily': {'profit_target': 5.0, 'max_loss': 5.0},
            'consecutive_loss_protection': {'enabled': True, 'pause_trading_after': 3}
        }
        controller = DailyRiskController(config, initial_capital=10000.0)
        controller.record_trade_result(is_profit=False, profit_amount=-100.0)

        controller.reset_daily_state()

        assert 'consecutive_losses' in controller.state
        assert controller.state['consecutive_losses'] == 1

        # 重置后继续记录亏损不应崩溃
        controller.record_trade_result(is_profit=False, profit_amount=-100.0)
        assert controller.state['consecutive_losses'] == 2

        # 暂停期内重置不得解除禁交易
        controller.state['consecutive_losses'] = 3
        controller.check_trading_permission()
        assert controller.state['trading_paused_until'] is not None
        controller.reset_daily_state()
        assert controller.state['trading_allowed'] == False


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
