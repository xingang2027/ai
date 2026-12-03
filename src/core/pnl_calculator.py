"""
统一盈亏计算工具
根据品种合约规格动态计算P&L
"""

from typing import Optional
from dataclasses import dataclass
from loguru import logger


@dataclass
class ContractSpec:
    """合约规格"""
    symbol: str
    contract_size: int = 100  # 标准合约大小
    point_value: float = 0.01  # 最小价格变动
    point_profit: float = 1.0  # 每点盈亏(以报价货币计)
    pip_value: float = 10.0   # 每标准手每pip价值(USD)


# 常见品种规格 (XAUUSD = 黄金)
SYMBOL_SPECS = {
    'XAUUSD': ContractSpec('XAUUSD', 100, 0.01, 1.0, 10.0),
    'XAUUSD.s': ContractSpec('XAUUSD.s', 100, 0.01, 1.0, 10.0),
    'XAGUSD': ContractSpec('XAGUSD', 5000, 0.001, 1.0, 50.0),
    'XAGUSD.s': ContractSpec('XAGUSD.s', 5000, 0.001, 1.0, 50.0),
    'BTCUSD': ContractSpec('BTCUSD', 1, 1.0, 1.0, 1.0),
    'EURUSD': ContractSpec('EURUSD', 100000, 0.00001, 0.1, 10.0),
    'GBPUSD': ContractSpec('GBPUSD', 100000, 0.00001, 0.1, 10.0),
}


def get_contract_spec(symbol: str) -> ContractSpec:
    """获取合约规格，未知品种返回XAUUSD默认值"""
    spec = SYMBOL_SPECS.get(symbol)
    if spec:
        return spec
    logger.warning(f"⚠️ 未知品种 {symbol}，使用XAUUSD默认规格")
    return SYMBOL_SPECS['XAUUSD']


def calculate_pnl(
    entry_price: float,
    exit_price: float,
    volume: float,
    symbol: str = 'XAUUSD',
    direction: str = 'buy'
) -> float:
    """
    统一计算盈亏

    Args:
        entry_price: 入场价格
        exit_price: 出场价格
        volume: 交易手数
        symbol: 交易品种
        direction: 'buy' 或 'sell'

    Returns:
        盈亏金额 (USD)
    """
    spec = get_contract_spec(symbol)
    price_diff = exit_price - entry_price
    if direction == 'sell':
        price_diff = -price_diff

    # 点值计算: 价格差/最小变动单位 * 每点价值 * 手数
    points = price_diff / spec.point_value
    pnl = points * spec.point_profit * volume

    return round(pnl, 2)


def calculate_pnl_with_costs(
    entry_price: float,
    exit_price: float,
    volume: float,
    symbol: str = 'XAUUSD',
    direction: str = 'buy',
    spread_points: float = 30,  # 点差(点)
    commission_per_lot: float = 0.0  # 每手佣金
) -> dict:
    """
    计算盈亏(含交易成本)
    """
    spec = get_contract_spec(symbol)

    # 毛盈亏
    gross_pnl = calculate_pnl(entry_price, exit_price, volume, symbol, direction)

    # 点差成本
    spread_cost = spread_points * spec.point_profit * volume

    # 佣金
    commission = commission_per_lot * volume

    # 净盈亏
    net_pnl = gross_pnl - spread_cost - commission

    return {
        'gross_pnl': round(gross_pnl, 2),
        'spread_cost': round(spread_cost, 2),
        'commission': round(commission, 2),
        'net_pnl': round(net_pnl, 2)
    }
