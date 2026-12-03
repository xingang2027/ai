"""
策略库系统 - 多策略管理和自动切换
AI黄金交易系统 v3.0.0
"""

import logging
from enum import Enum
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path

logger = logging.getLogger(__name__)


class MarketRegime(Enum):
    """市场状态枚举"""
    STRONG_UPTREND = "strong_uptrend"           # 强势上涨
    WEAK_UPTREND = "weak_uptrend"             # 弱势上涨
    SIDEWAYS = "sideways"                     # 横盘整理
    WEAK_DOWNTREND = "weak_downtrend"         # 弱势下跌
    STRONG_DOWNTREND = "strong_downtrend"     # 强势下跌
    HIGH_VOLATILITY = "high_volatility"       # 高波动
    LOW_VOLATILITY = "low_volatility"         # 低波动


class StrategyType(Enum):
    """策略类型枚举"""
    TREND_FOLLOWING = "trend_following"       # 趋势跟踪
    MEAN_REVERSION = "mean_reversion"         # 均值回归
    BREAKOUT = "breakout"                     # 突破策略
    MOMENTUM = "momentum"                     # 动量策略
    MULTI_TIMEFRAME = "multi_timeframe"        # 多周期共振
    GRID_TRADING = "grid_trading"             # 网格交易
    SCALPING = "scalping"                     # 剥头皮


@dataclass
class StrategyConfig:
    """策略配置"""
    id: str
    name: str
    strategy_type: StrategyType
    description: str
    best_regimes: List[MarketRegime]
    parameters: Dict = field(default_factory=dict)
    enabled: bool = True
    performance: Dict = field(default_factory=lambda: {
        'total_trades': 0,
        'winning_trades': 0,
        'losing_trades': 0,
        'total_pnl': 0.0,
        'max_drawdown': 0.0,
        'win_rate': 0.0,
        'avg_profit': 0.0,
        'avg_loss': 0.0,
        'sharpe_ratio': 0.0,
        'last_updated': None
    })


class StrategyLibrary:
    """策略库管理器"""

    # 默认策略库
    DEFAULT_STRATEGIES = {
        'trend_following': StrategyConfig(
            id='trend_following',
            name='趋势跟踪策略',
            strategy_type=StrategyType.TREND_FOLLOWING,
            description='在明确趋势中追涨杀跌，适用于趋势明显的市场',
            best_regimes=[MarketRegime.STRONG_UPTREND, MarketRegime.STRONG_DOWNTREND],
            parameters={
                'ema_fast': 20,
                'ema_slow': 50,
                'atr_multiplier': 2.0,
                'min_trend_strength': 0.6
            }
        ),
        'mean_reversion': StrategyConfig(
            id='mean_reversion',
            name='均值回归策略',
            strategy_type=StrategyType.MEAN_REVERSION,
            description='价格在均值附近波动时高抛低吸，适用于震荡市场',
            best_regimes=[MarketRegime.SIDEWAYS, MarketRegime.LOW_VOLATILITY],
            parameters={
                'bb_period': 20,
                'bb_std': 2.0,
                'rsi_oversold': 30,
                'rsi_overbought': 70,
                'ma_period': 50
            }
        ),
        'breakout': StrategyConfig(
            id='breakout',
            name='突破策略',
            strategy_type=StrategyType.BREAKOUT,
            description='价格突破关键位时入场，适用于高波动市场',
            best_regimes=[MarketRegime.HIGH_VOLATILITY, MarketRegime.STRONG_UPTREND, MarketRegime.STRONG_DOWNTREND],
            parameters={
                'breakout_threshold': 0.001,
                'volume_ratio': 1.5,
                'consolidation_period': 20,
                'atr_multiplier': 1.5
            }
        ),
        'momentum': StrategyConfig(
            id='momentum',
            name='动量策略',
            strategy_type=StrategyType.MOMENTUM,
            description='基于价格动量变化进行交易',
            best_regimes=[MarketRegime.STRONG_UPTREND, MarketRegime.WEAK_UPTREND],
            parameters={
                'rsi_period': 14,
                'rsi_oversold': 35,
                'macd_fast': 12,
                'macd_slow': 26,
                'macd_signal': 9
            }
        ),
        'multi_timeframe': StrategyConfig(
            id='multi_timeframe',
            name='多周期共振策略',
            strategy_type=StrategyType.MULTI_TIMEFRAME,
            description='多周期指标共振确认信号，提高准确率',
            best_regimes=[MarketRegime.STRONG_UPTREND, MarketRegime.STRONG_DOWNTREND, MarketRegime.SIDEWAYS],
            parameters={
                'htf_timeframe': 'H4',
                'ltf_timeframe': 'M5',
                'confirmation_count': 3,
                'min_alignment_score': 0.7
            }
        ),
        'grid_trading': StrategyConfig(
            id='grid_trading',
            name='网格交易策略',
            strategy_type=StrategyType.GRID_TRADING,
            description='在固定价格区间内等距布单，适用于震荡市场',
            best_regimes=[MarketRegime.SIDEWAYS, MarketRegime.LOW_VOLATILITY],
            parameters={
                'grid_size': 50,
                'grid_count': 10,
                'base_lot': 0.01,
                'max_positions': 5
            }
        ),
        'scalping': StrategyConfig(
            id='scalping',
            name='剥头皮策略',
            strategy_type=StrategyType.SCALPING,
            description='快速小额盈利，积少成多，适用于低波动市场',
            best_regimes=[MarketRegime.LOW_VOLATILITY, MarketRegime.SIDEWAYS],
            parameters={
                'profit_target': 50,
                'stop_loss': 30,
                'max_holding_minutes': 5,
                'min_spread': 15
            }
        ),
        'smart_entry': StrategyConfig(
            id='smart_entry',
            name='智能入场策略',
            strategy_type=StrategyType.TREND_FOLLOWING,
            description='结合支撑阻力、斐波那契和成交量加权价格入场',
            best_regimes=[MarketRegime.STRONG_UPTREND, MarketRegime.WEAK_UPTREND],
            parameters={
                'use_fibonacci': True,
                'use_support_resistance': True,
                'use_vwap': True,
                'min_confluence_score': 0.7
            }
        ),
        'contrarian': StrategyConfig(
            id='contrarian',
            name='逆向交易策略',
            strategy_type=StrategyType.MEAN_REVERSION,
            description='在极端情绪时反向交易',
            best_regimes=[MarketRegime.WEAK_UPTREND, MarketRegime.WEAK_DOWNTREND],
            parameters={
                'sentiment_threshold': 0.8,
                'rsi_extreme_oversold': 20,
                'rsi_extreme_overbought': 80,
                'max_drawdown_pct': 5.0
            }
        ),
        'swing_trading': StrategyConfig(
            id='swing_trading',
            name='波段交易策略',
            strategy_type=StrategyType.MOMENTUM,
            description='捕捉中期波段机会，持仓数小时到数天',
            best_regimes=[MarketRegime.STRONG_UPTREND, MarketRegime.STRONG_DOWNTREND],
            parameters={
                'swing_ema': 34,
                'atr_period': 14,
                'target_atr': 3.0,
                'stop_atr': 1.5
            }
        ),
        'hybrid': StrategyConfig(
            id='hybrid',
            name='混合策略',
            strategy_type=StrategyType.MULTI_TIMEFRAME,
            description='综合多种策略优点，智能选择最佳策略',
            best_regimes=[
                MarketRegime.STRONG_UPTREND, MarketRegime.WEAK_UPTREND,
                MarketRegime.STRONG_DOWNTREND, MarketRegime.WEAK_DOWNTREND,
                MarketRegime.SIDEWAYS, MarketRegime.HIGH_VOLATILITY
            ],
            parameters={
                'strategy_weights': {
                    'trend_following': 0.3,
                    'momentum': 0.25,
                    'breakout': 0.2,
                    'mean_reversion': 0.15,
                    'multi_timeframe': 0.1
                },
                'min_confidence': 0.6
            }
        )
    }

    def __init__(self, config_path: Optional[str] = None):
        """初始化策略库"""
        self.config_path = config_path
        self.strategies: Dict[str, StrategyConfig] = {}
        self.current_strategy_id: str = 'trend_following'
        self.strategy_history: List[Dict] = []

        # 加载默认策略
        self._load_default_strategies()

        # 如果有配置文件，加载自定义配置
        if config_path and Path(config_path).exists():
            self.load_from_file(config_path)

        logger.info(f"✅ 策略库初始化完成，共 {len(self.strategies)} 个策略")

    def _load_default_strategies(self):
        """加载默认策略"""
        for strategy_id, config in self.DEFAULT_STRATEGIES.items():
            self.strategies[strategy_id] = config

    def get_strategy(self, strategy_id: str) -> Optional[StrategyConfig]:
        """获取策略配置"""
        return self.strategies.get(strategy_id)

    def get_current_strategy(self) -> Optional[StrategyConfig]:
        """获取当前策略"""
        return self.strategies.get(self.current_strategy_id)

    def set_current_strategy(self, strategy_id: str) -> bool:
        """设置当前策略"""
        if strategy_id not in self.strategies:
            logger.error(f"❌ 策略不存在: {strategy_id}")
            return False

        old_strategy = self.current_strategy_id
        self.current_strategy_id = strategy_id

        # 记录切换历史
        self.strategy_history.append({
            'timestamp': datetime.now().isoformat(),
            'from': old_strategy,
            'to': strategy_id,
            'reason': 'manual'
        })

        logger.info(f"✅ 策略切换: {old_strategy} -> {strategy_id}")
        return True

    def select_optimal_strategy(self, market_regime: MarketRegime, regime_confidence: float = 1.0) -> str:
        """
        根据市场状态自动选择最优策略

        Args:
            market_regime: 市场状态
            regime_confidence: 状态置信度

        Returns:
            最佳策略ID
        """
        candidates = []

        for strategy_id, config in self.strategies.items():
            if not config.enabled:
                continue

            # 检查策略是否适合当前市场状态
            if market_regime in config.best_regimes:
                # 计算匹配分数
                match_score = 1.0

                # 考虑历史表现
                if config.performance['total_trades'] > 10:
                    win_rate = config.performance['win_rate']
                    sharpe = config.performance['sharpe_ratio']
                    performance_score = (win_rate * 0.6 + min(sharpe / 2.0, 1.0) * 0.4)
                else:
                    performance_score = 0.5  # 新策略默认0.5

                # 综合评分
                total_score = match_score * 0.7 + performance_score * 0.3

                candidates.append({
                    'strategy_id': strategy_id,
                    'score': total_score,
                    'match_score': match_score,
                    'performance_score': performance_score
                })

        if not candidates:
            # 如果没有完美匹配，返回默认策略
            logger.warning(f"⚠️ 没有找到适合 {market_regime.value} 的策略，使用默认策略")
            return 'trend_following'

        # 按分数排序
        candidates.sort(key=lambda x: x['score'], reverse=True)
        best_strategy = candidates[0]['strategy_id']

        # 如果分数差异不大，考虑切换
        if len(candidates) > 1:
            score_diff = candidates[0]['score'] - candidates[1]['score']
            if score_diff < 0.1 and best_strategy != self.current_strategy_id:
                # 分数接近，考虑切换
                logger.info(f"🔄 策略候选: {[(c['strategy_id'], c['score']) for c in candidates[:3]]}")

        logger.info(f"🎯 为市场状态 {market_regime.value} 选择策略: {best_strategy} (分数: {candidates[0]['score']:.2f})")

        # 记录策略选择历史
        self.strategy_history.append({
            'timestamp': datetime.now().isoformat(),
            'from': self.current_strategy_id,
            'to': best_strategy,
            'market_regime': market_regime.value,
            'regime_confidence': regime_confidence,
            'score': candidates[0]['score']
        })

        self.current_strategy_id = best_strategy
        return best_strategy

    def update_strategy_performance(self, strategy_id: str, trade_result: Dict):
        """更新策略表现统计"""
        if strategy_id not in self.strategies:
            logger.error(f"❌ 更新失败: 策略不存在 {strategy_id}")
            return

        strategy = self.strategies[strategy_id]
        perf = strategy.performance

        # 更新交易计数
        perf['total_trades'] += 1

        if trade_result.get('pnl', 0) > 0:
            perf['winning_trades'] += 1
            perf['total_pnl'] += trade_result['pnl']
        else:
            perf['losing_trades'] += 1
            perf['total_pnl'] += trade_result['pnl']

        # 更新回撤
        if perf['total_pnl'] < 0:
            drawdown = abs(perf['total_pnl']) / (trade_result.get('balance', 10000) - perf['total_pnl'])
            perf['max_drawdown'] = max(perf['max_drawdown'], drawdown)

        # 更新胜率
        if perf['total_trades'] > 0:
            perf['win_rate'] = perf['winning_trades'] / perf['total_trades']

        # 计算平均盈亏
        if perf['winning_trades'] > 0:
            perf['avg_profit'] = perf['total_pnl'] / perf['winning_trades']
        if perf['losing_trades'] > 0:
            perf['avg_loss'] = abs(perf['total_pnl'] / perf['losing_trades'])

        # 更新夏普比率（简化版）
        if perf['total_trades'] > 5:
            # 假设每笔交易的回报率
            returns = [trade_result.get('pnl', 0) / trade_result.get('balance', 10000)]
            if len(returns) > 1:
                import numpy as np
                mean_return = np.mean(returns)
                std_return = np.std(returns)
                if std_return > 0:
                    perf['sharpe_ratio'] = mean_return / std_return * np.sqrt(252)  # 年化

        perf['last_updated'] = datetime.now().isoformat()

        logger.info(f"📊 策略 {strategy_id} 表现更新: 胜率={perf['win_rate']:.1%}, 总交易={perf['total_trades']}")

    def get_available_strategies(self, market_regime: MarketRegime = None) -> List[Dict]:
        """获取可用策略列表"""
        strategies = []

        for strategy_id, config in self.strategies.items():
            if not config.enabled:
                continue

            strategy_dict = {
                'id': config.id,
                'name': config.name,
                'description': config.description,
                'strategy_type': config.strategy_type.value,
                'best_regimes': [r.value for r in config.best_regimes],
                'performance': config.performance,
                'is_current': strategy_id == self.current_strategy_id
            }

            # 如果指定了市场状态，添加匹配度
            if market_regime:
                strategy_dict['match_score'] = 1.0 if market_regime in config.best_regimes else 0.0

            strategies.append(strategy_dict)

        return strategies

    def enable_strategy(self, strategy_id: str):
        """启用策略"""
        if strategy_id in self.strategies:
            self.strategies[strategy_id].enabled = True
            logger.info(f"✅ 策略已启用: {strategy_id}")

    def disable_strategy(self, strategy_id: str):
        """禁用策略"""
        if strategy_id in self.strategies:
            self.strategies[strategy_id].enabled = False
            logger.info(f"🔒 策略已禁用: {strategy_id}")

    def update_parameters(self, strategy_id: str, parameters: Dict):
        """更新策略参数"""
        if strategy_id not in self.strategies:
            logger.error(f"❌ 更新失败: 策略不存在 {strategy_id}")
            return False

        self.strategies[strategy_id].parameters.update(parameters)
        logger.info(f"✅ 策略 {strategy_id} 参数已更新: {parameters}")
        return True

    def add_custom_strategy(self, config: StrategyConfig):
        """添加自定义策略"""
        if config.id in self.strategies:
            logger.warning(f"⚠️ 策略ID已存在，将覆盖: {config.id}")

        self.strategies[config.id] = config
        logger.info(f"✅ 自定义策略已添加: {config.name} ({config.id})")

    def save_to_file(self, filepath: str = None):
        """保存策略库到文件"""
        filepath = filepath or self.config_path

        if not filepath:
            logger.error("❌ 未指定保存路径")
            return False

        data = {
            'current_strategy_id': self.current_strategy_id,
            'strategies': {}
        }

        for strategy_id, config in self.strategies.items():
            data['strategies'][strategy_id] = {
                'id': config.id,
                'name': config.name,
                'strategy_type': config.strategy_type.value,
                'description': config.description,
                'best_regimes': [r.value for r in config.best_regimes],
                'parameters': config.parameters,
                'enabled': config.enabled,
                'performance': config.performance
            }

        Path(filepath).parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.info(f"💾 策略库已保存: {filepath}")
        return True

    def load_from_file(self, filepath: str = None):
        """从文件加载策略库"""
        filepath = filepath or self.config_path

        if not filepath or not Path(filepath).exists():
            logger.warning(f"⚠️ 策略库文件不存在: {filepath}")
            return False

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 更新当前策略
            self.current_strategy_id = data.get('current_strategy_id', 'trend_following')

            # 更新策略配置
            for strategy_id, strategy_data in data.get('strategies', {}).items():
                if strategy_id in self.strategies:
                    # 更新已存在的策略
                    self.strategies[strategy_id].parameters = strategy_data.get('parameters', {})
                    self.strategies[strategy_id].enabled = strategy_data.get('enabled', True)
                    self.strategies[strategy_id].performance = strategy_data.get('performance', {})

            logger.info(f"✅ 策略库已加载: {filepath}")
            return True

        except Exception as e:
            logger.error(f"❌ 加载策略库失败: {e}")
            return False

    def get_strategy_comparison(self) -> List[Dict]:
        """获取所有策略的对比数据"""
        comparison = []

        for strategy_id, config in self.strategies.items():
            if not config.enabled:
                continue

            perf = config.performance
            comparison.append({
                'id': strategy_id,
                'name': config.name,
                'total_trades': perf['total_trades'],
                'win_rate': perf['win_rate'],
                'total_pnl': perf['total_pnl'],
                'max_drawdown': perf['max_drawdown'],
                'sharpe_ratio': perf['sharpe_ratio'],
                'is_current': strategy_id == self.current_strategy_id
            })

        # 按综合评分排序
        for item in comparison:
            # 综合评分 = 胜率 * 0.4 + 盈亏比 * 0.3 + 夏普 * 0.3
            win_rate_score = item['win_rate']
            pnl_score = min(item['total_pnl'] / 10000, 1.0) if item['total_pnl'] > 0 else 0
            sharpe_score = min(item['sharpe_ratio'] / 2.0, 1.0) if item['sharpe_ratio'] > 0 else 0

            item['composite_score'] = win_rate_score * 0.4 + pnl_score * 0.3 + sharpe_score * 0.3

        comparison.sort(key=lambda x: x['composite_score'], reverse=True)

        return comparison


# 全局策略库实例
strategy_library = None


def get_strategy_library() -> StrategyLibrary:
    """获取策略库全局实例"""
    global strategy_library

    if strategy_library is None:
        strategy_library = StrategyLibrary()

    return strategy_library
