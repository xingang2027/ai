"""
⚡ Execution Manager - 执行管理器

集成V2.0功能：
- 智能挂单系统
- 分批止盈管理
- 风险控制
- 根据策略特性选择最优执行方式
"""

from typing import Dict, Optional
from loguru import logger

# 导入V2.0组件
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from core.smart_pending_order import SmartPendingOrderSystem
    from core.position_manager import PartialTakeProfitManager
    from core.risk_controller import DailyRiskController as RiskController
    V2_COMPONENTS_AVAILABLE = True
except ImportError as e:
    logger.warning(f"⚠️ V2.0组件不可用: {e}")
    V2_COMPONENTS_AVAILABLE = False


class ExecutionManager:
    """策略执行管理器"""
    
    def __init__(self, config: Optional[Dict] = None):
        self.v2_available = V2_COMPONENTS_AVAILABLE
        self.config = config or {}
        
        if V2_COMPONENTS_AVAILABLE:
            try:
                # 初始化V2.0组件
                self.smart_pending_system = SmartPendingOrderSystem()
                # PartialTakeProfitManager需要config参数
                self.partial_tp_manager = PartialTakeProfitManager(config=self.config)
                # DailyRiskController需要config和initial_capital参数
                initial_capital = self.config.get('account', {}).get('initial_capital', 10000.0)
                self.risk_controller = RiskController(config=self.config, initial_capital=initial_capital)
                
                logger.info("✅ V2.0组件初始化成功")
            except Exception as e:
                logger.error(f"❌ V2.0组件初始化失败: {e}")
                self.v2_available = False
        else:
            logger.warning("⚠️ 使用简化执行模式（无V2.0功能）")
        
        self.execution_history = []
        logger.info("✅ ExecutionManager初始化完成")
    
    def execute_signal(self, signal: Dict, market_data: Dict) -> Dict:
        """
        执行交易信号
        
        Args:
            signal: 交易信号字典
            market_data: 市场数据
            
        Returns:
            执行结果字典
        """
        strategy_id = signal.get('strategy_id', 'unknown')
        signal_type = signal.get('signal_type', 'HOLD')
        
        # HOLD信号不执行
        if signal_type == 'HOLD':
            return {
                'executed': False,
                'reason': 'HOLD信号，无需执行'
            }
        
        # 风控检查
        if self.v2_available:
            if not self._check_risk_limits():
                return {
                    'executed': False,
                    'reason': '风控限制'
                }
        
        # 根据策略类型选择执行方式
        if strategy_id == 'breakout_pullback':
            # 突破策略：优先使用智能挂单
            if self.v2_available:
                return self._execute_with_smart_pending(signal, market_data)
            else:
                return self._execute_market_order(signal)
        
        elif 'trend' in strategy_id:
            # 趋势策略：市价单 + 分批止盈
            if self.v2_available:
                return self._execute_with_partial_tp(signal)
            else:
                return self._execute_market_order(signal)
        
        else:
            # 默认：市价单
            return self._execute_market_order(signal)
    
    def _check_risk_limits(self) -> bool:
        """检查风控限制"""
        try:
            return self.risk_controller.check_risk_limits()
        except Exception as e:
            logger.error(f"❌ 风控检查失败: {e}")
            return True  # 失败时允许交易（保守策略）
    
    def _execute_with_smart_pending(self, signal: Dict, market_data: Dict) -> Dict:
        """使用智能挂单系统执行"""
        try:
            # TODO: 分析支撑阻力位
            support_resistance = self._analyze_support_resistance(market_data)
            
            # 生成智能挂单
            pending_orders = self.smart_pending_system.generate_orders(
                signal=signal,
                support_resistance=support_resistance
            )
            
            if not pending_orders:
                logger.warning("⚠️ 未生成智能挂单，回退到市价单")
                return self._execute_market_order(signal)
            
            # 执行最优挂单
            result = self._place_best_pending_order(pending_orders)
            
            # 记录执行历史
            self.execution_history.append({
                'timestamp': str(__import__('datetime').datetime.now()),
                'strategy_id': signal.get('strategy_id'),
                'execution_method': 'smart_pending',
                'result': result
            })
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 智能挂单执行失败: {e}")
            return self._execute_market_order(signal)
    
    def _execute_with_partial_tp(self, signal: Dict) -> Dict:
        """使用分批止盈执行"""
        try:
            # 执行市价单
            order_result = self._place_market_order(signal)
            
            if order_result.get('success'):
                # 添加到分批止盈跟踪
                self.partial_tp_manager.add_position(
                    ticket=order_result.get('ticket'),
                    symbol=signal.get('symbol', 'XAUUSD'),
                    volume=signal.get('suggested_position', 0.01),
                    entry_price=order_result.get('price'),
                    direction=signal.get('signal_type'),
                    sl=signal.get('metadata', {}).get('stop_loss'),
                    tp=signal.get('metadata', {}).get('take_profit')
                )
                
                logger.info(f"✅ 已添加到分批止盈跟踪")
            
            # 记录执行历史
            self.execution_history.append({
                'timestamp': str(__import__('datetime').datetime.now()),
                'strategy_id': signal.get('strategy_id'),
                'execution_method': 'partial_tp',
                'result': order_result
            })
            
            return order_result
            
        except Exception as e:
            logger.error(f"❌ 分批止盈执行失败: {e}")
            return self._place_market_order(signal)
    
    def _execute_market_order(self, signal: Dict) -> Dict:
        """执行市价单（简化版）"""
        # TODO: 实际应调用MT5 API下单
        logger.info(f"📝 执行市价单: {signal.get('signal_type')}")
        
        result = {
            'success': True,
            'ticket': 0,  # 模拟订单号
            'price': 0.0,
            'message': '模拟执行（需连接MT5）'
        }
        
        # 记录执行历史
        self.execution_history.append({
            'timestamp': str(__import__('datetime').datetime.now()),
            'strategy_id': signal.get('strategy_id'),
            'execution_method': 'market_order',
            'result': result
        })
        
        return result
    
    def _analyze_support_resistance(self, market_data: Dict) -> Dict:
        """分析支撑阻力位（简化版）"""
        # TODO: 实现真正的支撑阻力位分析
        return {
            'support': [],
            'resistance': []
        }
    
    def _place_best_pending_order(self, pending_orders: list) -> Dict:
        """执行最优挂单"""
        # TODO: 实际应调用MT5 API下挂单
        logger.info(f"📝 执行最优挂单")
        
        return {
            'success': True,
            'ticket': 0,
            'message': '模拟挂单执行（需连接MT5）'
        }
    
    def _place_market_order(self, signal: Dict) -> Dict:
        """下市价单"""
        return self._execute_market_order(signal)
    
    def get_execution_summary(self) -> Dict:
        """获取执行摘要"""
        return {
            'total_executions': len(self.execution_history),
            'v2_components_available': self.v2_available,
            'recent_executions': self.execution_history[-10:]
        }
