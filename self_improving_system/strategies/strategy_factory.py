"""
🏭 Strategy Factory - 策略工厂

从原有self_improving_agent.py的配置生成所有11个策略
"""

from typing import Dict, List
from loguru import logger

from .legacy_strategy_adapter import LegacyStrategyAdapter


class StrategyFactory:
    """策略工厂 - 批量创建遗留策略"""
    
    @staticmethod
    def create_all_legacy_strategies() -> List[LegacyStrategyAdapter]:
        """创建所有11个遗留策略"""
        
        # 原有系统的11个策略配置
        legacy_configs = {
            'trend_following': {
                'name': '趋势跟踪策略',
                'description': '适用于明显趋势市场，放宽止损，追逐大行情',
                'params': {
                    'stop_loss_points': 150,
                    'take_profit_points': 300,
                    'position_size': 0.05,
                    'trailing_stop': True
                },
                'best_regime': 'trending_market'
            },
            'mean_reversion': {
                'name': '均值回归策略',
                'description': '适用于震荡市场，收紧止损，快速止盈',
                'params': {
                    'stop_loss_points': 80,
                    'take_profit_points': 150,
                    'position_size': 0.06,
                    'trailing_stop': False
                },
                'best_regime': 'ranging_market'
            },
            'breakout': {
                'name': '突破策略',
                'description': '适用于高波动市场，捕捉突破行情',
                'params': {
                    'stop_loss_points': 120,
                    'take_profit_points': 250,
                    'position_size': 0.04,
                    'trailing_stop': True
                },
                'best_regime': 'high_volatility'
            },
            'conservative': {
                'name': '保守策略',
                'description': '适用于低波动或不确定市场，降低风险',
                'params': {
                    'stop_loss_points': 100,
                    'take_profit_points': 180,
                    'position_size': 0.03,
                    'trailing_stop': False
                },
                'best_regime': 'low_volatility'
            },
            'scalping': {
                'name': '剥头皮策略',
                'description': '超短线高频交易，快速进出，积小胜为大胜',
                'params': {
                    'stop_loss_points': 50,
                    'take_profit_points': 80,
                    'position_size': 0.08,
                    'trailing_stop': False,
                    'max_hold_time_minutes': 30
                },
                'best_regime': 'high_volatility'
            },
            'momentum': {
                'name': '动量策略',
                'description': '追随强劲动能，顺势加仓，让利润奔跑',
                'params': {
                    'stop_loss_points': 180,
                    'take_profit_points': 400,
                    'position_size': 0.06,
                    'trailing_stop': True,
                    'pyramid_enabled': True
                },
                'best_regime': 'trending_market'
            },
            'grid_trading': {
                'name': '网格交易策略',
                'description': '在震荡区间内分批建仓，高抛低吸',
                'params': {
                    'stop_loss_points': 200,
                    'take_profit_points': 120,
                    'position_size': 0.04,
                    'trailing_stop': False,
                    'grid_levels': 5,
                    'grid_spacing': 50
                },
                'best_regime': 'ranging_market'
            },
            'news_trading': {
                'name': '新闻交易策略',
                'description': '捕捉重大新闻发布后的剧烈波动',
                'params': {
                    'stop_loss_points': 100,
                    'take_profit_points': 250,
                    'position_size': 0.05,
                    'trailing_stop': True,
                    'news_sensitivity': 'high'
                },
                'best_regime': 'high_volatility'
            },
            'swing_trading': {
                'name': '波段交易策略',
                'description': '捕捉中期波段行情，持仓数天',
                'params': {
                    'stop_loss_points': 250,
                    'take_profit_points': 500,
                    'position_size': 0.04,
                    'trailing_stop': True,
                    'min_hold_hours': 24
                },
                'best_regime': 'trending_market'
            },
            'hedging': {
                'name': '对冲策略',
                'description': '同时持有多空仓位，降低单边风险',
                'params': {
                    'stop_loss_points': 150,
                    'take_profit_points': 200,
                    'position_size': 0.03,
                    'trailing_stop': False,
                    'hedge_ratio': 0.5
                },
                'best_regime': 'low_volatility'
            },
            'multi_factor_combo': {
                'name': '多因子组合策略',
                'description': '结合动量、趋势、波动率、均值回归4大因子，智能权重分配，XAUUSD专用优化',
                'params': {
                    'stop_loss_points': 120,
                    'take_profit_points': 280,
                    'position_size': 0.05,
                    'use_partial_tp': True,
                    'partial_tp_1_points': 140,
                    'partial_tp_1_ratio': 0.5,
                    'partial_tp_2_points': 280,
                    'partial_tp_2_ratio': 1.0,
                    'trailing_stop': True,
                    'trailing_stop_points': 100,
                    'trailing_distance': 80,
                    'momentum_weight': 0.30,
                    'trend_weight': 0.30,
                    'volatility_weight': 0.25,
                    'mean_reversion_weight': 0.15,
                    'momentum_period': 14,
                    'trend_ma_fast': 20,
                    'trend_ma_slow': 50,
                    'volatility_atr_period': 14,
                    'mean_reversion_z_threshold': 2.0,
                    'gold_session_filter': True,
                    'news_event_buffer_minutes': 30,
                    'min_confidence_score': 0.55
                },
                'best_regime': 'all_regimes'
            }
        }
        
        strategies = []
        
        for strategy_id, config in legacy_configs.items():
            try:
                strategy = LegacyStrategyAdapter(
                    strategy_id=strategy_id,
                    config=config
                )
                strategies.append(strategy)
                logger.info(f"✅ 创建策略: {strategy.name} (ID: {strategy_id})")
            except Exception as e:
                logger.error(f"❌ 创建策略失败 {strategy_id}: {e}")
        
        logger.info(f"✅ 策略工厂完成: 成功创建{len(strategies)}/11个策略")
        
        return strategies
    
    @staticmethod
    def create_specific_strategy(strategy_id: str) -> LegacyStrategyAdapter:
        """创建指定策略"""
        all_strategies = StrategyFactory.create_all_legacy_strategies()
        
        for strategy in all_strategies:
            if strategy.strategy_id == strategy_id:
                return strategy
        
        raise ValueError(f"未知策略ID: {strategy_id}")
