"""
📚 Strategy Library - 策略库管理系统

管理多个交易策略，支持：
- 策略注册和加载
- 根据市场状态选择最优策略
- 策略性能追踪
- 动态策略切换
"""

from typing import Dict, List, Optional
from abc import ABC, abstractmethod
import pandas as pd
from loguru import logger

from ..strategies.breakout_pullback_strategy import BreakoutPullbackStrategy
from ..strategies.trend_following_ema_strategy import TrendFollowingEMAStrategy
from ..strategies.mean_reversion_bollinger_strategy import MeanReversionBollingerStrategy
from ..strategies.strategy_factory import StrategyFactory


class BaseStrategy(ABC):
    """策略基类"""
    
    def __init__(self, strategy_id: str, name: str):
        self.strategy_id = strategy_id
        self.name = name
        self.is_active = False
        self.activation_count = 0
    
    @abstractmethod
    def generate_signal(self, market_data: Dict) -> Dict:
        """生成交易信号"""
        pass
    
    @abstractmethod
    def get_metadata(self) -> Dict:
        """获取策略元数据"""
        pass
    
    def activate(self):
        """激活策略"""
        self.is_active = True
        self.activation_count += 1
        logger.info(f"✅ 策略激活: {self.name} (第{self.activation_count}次)")
    
    def deactivate(self):
        """停用策略"""
        self.is_active = False
        logger.info(f"⏸️  策略停用: {self.name}")


class StrategyLibrary:
    """策略库管理器"""
    
    def __init__(self, performance_tracker=None):
        self.strategies: Dict[str, BaseStrategy] = {}
        self.current_strategy_id: Optional[str] = None
        self.performance_data: Dict[str, Dict] = {}
        # 🚀 P1-3: 保存performance_tracker引用以支持动态权重
        self.performance_tracker = performance_tracker
        
        # 注册默认策略
        self._register_default_strategies()
        
        logger.info(f"✅ StrategyLibrary初始化完成 - 已注册{len(self.strategies)}个策略")
    
    def _register_default_strategies(self):
        """注册默认策略"""
        
        # ===== Phase 1-2: 新开发的专业策略 (3个) =====
        
        # 1. 突破回调策略
        breakout_strategy = BreakoutPullbackStrategy()
        self.register_strategy(breakout_strategy)
        
        # 2. EMA趋势跟踪策略
        trend_strategy = TrendFollowingEMAStrategy()
        self.register_strategy(trend_strategy)
        
        # 3. 布林带均值回归策略
        mean_rev_strategy = MeanReversionBollingerStrategy()
        self.register_strategy(mean_rev_strategy)
        
        # ===== Phase 2.5: 迁移原有系统的11个策略 =====
        
        legacy_strategies = StrategyFactory.create_all_legacy_strategies()
        for strategy in legacy_strategies:
            self.register_strategy(strategy)
        
        logger.info(f"✅ 策略库初始化完成: {len(self.strategies)}个策略")
        logger.info(f"   - 新开发策略: 3个")
        logger.info(f"   - 迁移策略: 11个")
        logger.info(f"   - 总计: {len(self.strategies)}个")
    
    def register_strategy(self, strategy: BaseStrategy):
        """注册策略"""
        self.strategies[strategy.strategy_id] = strategy
        logger.info(f"📝 策略注册: {strategy.name} (ID: {strategy.strategy_id})")
    
    def get_strategy(self, strategy_id: str) -> Optional[BaseStrategy]:
        """获取策略"""
        return self.strategies.get(strategy_id)
    
    def get_all_strategies(self) -> List[BaseStrategy]:
        """获取所有策略"""
        return list(self.strategies.values())
    
    def select_best_strategy(self, market_regime: str) -> Optional[str]:
        """
        根据市场状态选择最优策略
        
        Args:
            market_regime: 市场体制 ('trending_up', 'trending_down', etc.)
            
        Returns:
            最优策略的ID，如果没有合适策略则返回None
        """
        
        if not self.performance_data:
            # 如果没有性能数据，使用策略的默认推荐
            logger.info("⚠️ 无性能数据，使用策略默认推荐")
            return self._select_by_default_recommendation(market_regime)
        
        # 🚀 P1-3: 尝试使用动态权重选择
        try:
            weights = self.performance_tracker.calculate_dynamic_weights(
                regime=market_regime,
                min_trades=10
            )
            
            if weights:
                # 选择权重最高的策略
                best_strategy_id = max(weights, key=weights.get)
                best_weight = weights[best_strategy_id]
                
                logger.info(
                    f"🎯 动态权重选择: {best_strategy_id} "
                    f"(权重: {best_weight:.3f}, 市场状态: {market_regime})"
                )
                return best_strategy_id
        except Exception as e:
            logger.warning(f"⚠️ 动态权重计算失败: {e}，回退到传统方法")
        
        # 回退到传统方法：查询各策略在该市场状态下的表现
        best_strategy_id = None
        best_score = -1
        
        for strategy_id, perf in self.performance_data.items():
            regime_perf = perf.get('by_regime', {}).get(market_regime, {})
            
            if regime_perf:
                win_rate = regime_perf.get('win_rate', 0)
                sample_size = regime_perf.get('sample_size', 0)
                
                # 要求最小样本数
                if sample_size >= 10:
                    # 评分 = 胜率 * 样本权重
                    score = win_rate * min(1.0, sample_size / 30)
                    
                    if score > best_score:
                        best_score = score
                        best_strategy_id = strategy_id
        
        if best_strategy_id:
            logger.info(
                f"🎯 选择最优策略: {best_strategy_id} "
                f"(市场状态: {market_regime}, 评分: {best_score:.2f})"
            )
            return best_strategy_id
        else:
            logger.warning(f"⚠️ 未找到适合 {market_regime} 的策略，使用默认")
            return self._select_by_default_recommendation(market_regime)
    
    def _select_by_default_recommendation(self, market_regime: str) -> Optional[str]:
        """根据策略的默认推荐选择"""
        
        for strategy_id, strategy in self.strategies.items():
            metadata = strategy.get_metadata()
            best_regimes = metadata.get('best_market_state', [])
            
            if market_regime in best_regimes:
                logger.info(f"📋 使用默认推荐策略: {strategy_id} (适合: {market_regime})")
                return strategy_id
        
        # 如果没有匹配的，返回第一个策略
        if self.strategies:
            first_id = list(self.strategies.keys())[0]
            logger.info(f"📋 使用默认策略: {first_id}")
            return first_id
        
        return None
    
    def activate_strategy(self, strategy_id: str) -> bool:
        """激活指定策略"""
        strategy = self.get_strategy(strategy_id)
        
        if strategy is None:
            logger.error(f"❌ 策略不存在: {strategy_id}")
            return False
        
        # 停用当前策略
        if self.current_strategy_id and self.current_strategy_id != strategy_id:
            current = self.get_strategy(self.current_strategy_id)
            if current:
                current.deactivate()
        
        # 激活新策略
        strategy.activate()
        self.current_strategy_id = strategy_id
        
        logger.info(f"✅ 策略切换: {strategy_id}")
        return True
    
    def get_current_strategy(self) -> Optional[BaseStrategy]:
        """获取当前活跃策略"""
        if self.current_strategy_id:
            return self.get_strategy(self.current_strategy_id)
        return None
    
    def update_performance(self, strategy_id: str, trade_result: Dict):
        """更新策略性能数据"""
        if strategy_id not in self.performance_data:
            self.performance_data[strategy_id] = {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'total_profit': 0.0,
                'by_regime': {}
            }
        
        perf = self.performance_data[strategy_id]
        perf['total_trades'] += 1
        
        pnl = trade_result.get('pnl', 0)
        if pnl > 0:
            perf['winning_trades'] += 1
        else:
            perf['losing_trades'] += 1
        
        perf['total_profit'] += pnl
        
        # 按市场状态分类统计
        regime = trade_result.get('market_regime', 'unknown')
        if regime not in perf['by_regime']:
            perf['by_regime'][regime] = []
        
        perf['by_regime'][regime].append(trade_result)
        
        logger.debug(f"📊 更新策略性能: {strategy_id} (总交易: {perf['total_trades']})")
    
    def get_performance_summary(self) -> Dict:
        """获取所有策略的性能摘要"""
        summary = {}
        
        for strategy_id, perf in self.performance_data.items():
            total = perf['total_trades']
            if total > 0:
                win_rate = perf['winning_trades'] / total
                avg_profit = perf['total_profit'] / total
            else:
                win_rate = 0
                avg_profit = 0
            
            summary[strategy_id] = {
                'total_trades': total,
                'win_rate': win_rate,
                'avg_profit': avg_profit,
                'total_profit': perf['total_profit']
            }
        
        return summary
