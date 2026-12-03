"""
🚀 Self-Improving Strategy System - 主系统类

整合所有组件，提供统一的接口：
1. 市场状态识别
2. 策略选择与激活
3. 信号生成
4. 执行管理
5. 性能追踪
"""

from typing import Dict, Optional
from loguru import logger

from .market_state_detector import AdvancedMarketStateDetector
from .strategy_library import StrategyLibrary
from .performance_tracker import PerformanceTracker
from .strategy_optimizer import StrategyOptimizer
from .q_learning_selector import QLearningStrategySelector
from ..execution.execution_manager import ExecutionManager


class SelfImprovingStrategySystem:
    """自我改进策略系统主类"""
    
    def __init__(self, symbol: str = 'XAUUSD', config: Optional[Dict] = None):
        self.symbol = symbol
        self.config = config or {}
        
        # 初始化核心组件
        self.market_detector = AdvancedMarketStateDetector(symbol=symbol)
        self.performance_tracker = PerformanceTracker()
        # 传递performance_tracker给StrategyLibrary以支持动态权重
        self.strategy_library = StrategyLibrary(performance_tracker=self.performance_tracker)
        self.strategy_optimizer = StrategyOptimizer()
        # 传递config给ExecutionManager以支持V2.0组件
        self.execution_manager = ExecutionManager(config=self.config)
        
        # ✅ 初始化Q-learning选择器
        strategy_ids = list(self.strategy_library.strategies.keys())
        self.q_learning_selector = QLearningStrategySelector(
            strategies=strategy_ids,
            learning_rate=0.1,
            discount_factor=0.9,
            epsilon=0.1
        )
        
        # WebSocket服务器引用（稍后由外部设置）
        self.ws_server = None
        
        # 当前状态
        self.current_regime = None
        self.current_strategy_id = None
        self.last_state = None  # 用于Q-learning更新
        self.last_action = None  # 用于Q-learning更新
        
        logger.info(f"✅ SelfImprovingStrategySystem初始化完成 - Symbol: {symbol}")
        logger.info(f"🎮 Q-learning已启用 | 学习率: 0.1 | 折扣因子: 0.9 | ε: 0.1")
    
    def run_analysis_cycle(self, market_data: Optional[Dict] = None) -> Dict:
        """
        运行完整的分析周期
        
        Args:
            market_data: 可选的市场数据
            
        Returns:
            分析结果字典
        """
        try:
            logger.info("🔄 开始分析周期")
            
            # Step 1: 识别市场状态
            regime_result = self.market_detector.identify_regime(market_data)
            old_regime = self.current_regime
            self.current_regime = regime_result['regime']
            
            logger.info(f"📊 市场状态: {self.current_regime} (置信度: {regime_result['confidence']:.2f})")
            
            # ✅ WebSocket推送: 市场状态变化
            if self.ws_server and self.current_regime != old_regime:
                try:
                    self.ws_server.emit_market_state_update(
                        regime=self.current_regime,
                        confidence=regime_result['confidence'],
                        features=regime_result.get('features', {})
                    )
                except Exception as e:
                    logger.warning(f"⚠️ WebSocket推送失败: {e}")
            
            # Step 2: 选择最优策略 - 使用Q-learning
            # ✅ 保存旧状态用于Q值更新
            old_state = self.last_state
            old_action = self.last_action
            
            # 使用Q-learning选择策略
            best_strategy_id = self.q_learning_selector.select_action(
                state=self.current_regime
            )
            
            # 保存当前状态和动作用于下次更新
            self.last_state = self.current_regime
            self.last_action = best_strategy_id
            
            if best_strategy_id is None:
                logger.warning("⚠️ 未找到合适的策略")
                return {
                    'success': False,
                    'reason': 'No suitable strategy found',
                    'market_regime': self.current_regime
                }
            
            # Step 3: 激活策略（如果需要切换）
            if best_strategy_id != self.current_strategy_id:
                success = self.strategy_library.activate_strategy(best_strategy_id)
                if success:
                    old_strategy = self.current_strategy_id
                    self.current_strategy_id = best_strategy_id
                    logger.info(f"✅ 策略切换至: {best_strategy_id} (from {old_strategy})")
                    
                    # ✅ WebSocket推送: 策略切换
                    if self.ws_server:
                        try:
                            self.ws_server.emit_strategy_switch(
                                strategy_id=best_strategy_id,
                                market_regime=self.current_regime
                            )
                        except Exception as e:
                            logger.warning(f"⚠️ WebSocket推送失败: {e}")
            
            # Step 4: 生成交易信号
            current_strategy = self.strategy_library.get_current_strategy()
            if current_strategy is None:
                logger.error("❌ 当前策略为空")
                return {
                    'success': False,
                    'reason': 'Current strategy is None'
                }
            
            signal = current_strategy.generate_signal(market_data)
            
            logger.info(
                f"📡 信号: {signal['signal_type']} "
                f"(置信度: {signal['confidence']:.2f})"
            )
            
            # Step 5: 执行信号（如果不是HOLD）
            execution_result = None
            if signal['signal_type'] != 'HOLD':
                execution_result = self.execution_manager.execute_signal(
                    signal=signal,
                    market_data=market_data or {}
                )
            
            # ✅ Step 6: Q-learning更新
            if old_state and old_action:
                # 计算奖励：基于信号置信度和市场匹配度
                reward = self._calculate_q_reward(signal, regime_result)
                
                # 更新Q值
                self.q_learning_selector.update_q_value(
                    state=old_state,
                    action=old_action,
                    reward=reward,
                    next_state=self.current_regime
                )
                
                # ✅ 增加训练轮次
                self.q_learning_selector.total_episodes += 1
                
                # 推送到前端
                if self.ws_server:
                    try:
                        q_values = self.q_learning_selector.q_table[self.current_regime]
                        learning_rate = self.q_learning_selector.learning_rate
                        stats = self.q_learning_selector.get_learning_stats()
                        
                        self.ws_server.emit_q_value_update(
                            state=self.current_regime,
                            q_values=dict(q_values),
                            learning_rate=learning_rate,
                            episodes=stats['total_episodes'],  # ✅ 新增
                            avg_reward=stats['avg_reward']      # ✅ 新增
                        )
                        logger.info(f"🎮 Q值已更新并推送: {self.current_regime} | 学习率: {learning_rate} | 轮次: {stats['total_episodes']} | 平均奖励: {stats['avg_reward']:.3f}")
                    except Exception as e:
                        logger.warning(f"⚠️ Q值推送失败: {e}")
            
            # 构建结果
            result = {
                'success': True,
                'timestamp': regime_result['timestamp'],
                'market_regime': self.current_regime,
                'regime_confidence': regime_result['confidence'],
                'strategy_id': self.current_strategy_id,
                'signal': signal,
                'execution': execution_result,
                'market_features': regime_result['features']
            }
            
            logger.info("✅ 分析周期完成")
            return result
            
        except Exception as e:
            logger.error(f"❌ 分析周期失败: {e}")
            return {
                'success': False,
                'reason': str(e)
            }
    
    def _calculate_q_reward(self, signal: Dict, regime_result: Dict) -> float:
        """
        计算Q-learning奖励
        
        Args:
            signal: 交易信号
            regime_result: 市场状态识别结果
            
        Returns:
            奖励值 (-1.0 到 1.0)
        """
        reward = 0.0
        
        # 1. 基于信号置信度
        confidence = signal.get('confidence', 0.5)
        if signal['signal_type'] != 'HOLD':
            # 有明确信号且置信度高，给予正奖励
            reward += (confidence - 0.5) * 2  # 范围: -1.0 到 1.0
        else:
            # HOLD信号，中性奖励
            reward += 0.0
        
        # 2. 基于市场状态置信度
        regime_confidence = regime_result.get('confidence', 0.5)
        reward += (regime_confidence - 0.5) * 0.5  # 权重较低
        
        # 3. 限制奖励范围
        reward = max(-1.0, min(1.0, reward))
        
        return reward
    
    def record_trade_result(self, trade_result: Dict):
        """记录交易结果"""
        self.performance_tracker.record_trade(trade_result)
    
    def get_system_status(self) -> Dict:
        """获取系统状态"""
        return {
            'symbol': self.symbol,
            'current_regime': self.current_regime,
            'current_strategy': self.current_strategy_id,
            'total_strategies': len(self.strategy_library.strategies),
            'performance_summary': self.performance_tracker.get_all_summaries(),
            'execution_summary': self.execution_manager.get_execution_summary()
        }
    
    def optimize_current_strategy(self, param_space: Dict, 
                                 objective_function) -> Dict:
        """优化当前策略参数"""
        if self.current_strategy_id is None:
            return {
                'success': False,
                'reason': 'No active strategy'
            }
        
        return self.strategy_optimizer.grid_search_optimize(
            strategy_id=self.current_strategy_id,
            param_space=param_space,
            objective_function=objective_function
        )
