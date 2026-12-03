"""
信号生成器
独立的信号生成模块，与执行逻辑解耦

作者：AI Trading System
创建日期：2026-07-04
"""

from datetime import datetime
from typing import Dict, Optional

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class SignalGenerator:
    """
    信号生成器
    负责生成和优化交易信号
    """
    
    def __init__(self, agent, advanced_features, config: Dict = None):
        """
        初始化信号生成器
        
        Args:
            agent: Self-Improving Agent实例
            advanced_features: 高级功能模块实例
            config: 配置字典
        """
        self.agent = agent
        self.advanced_features = advanced_features
        self.config = config or {}
        
        # 配置参数
        self.confidence_threshold = self.config.get('entry_optimization', {}).get('confidence_threshold', 0.5)
        
        logger.info("✅ SignalGenerator 初始化完成")
    
    def generate(self, market_data: Dict) -> Dict:
        """
        生成交易信号
        
        Args:
            market_data: 市场数据
            
        Returns:
            Dict: 交易信号
        """
        try:
            # Step 1: Self-Improving Agent分析
            agent_result = self.agent.analyze(market_data=market_data)
            
            # 保存自我改进系统状态
            sia_state = {
                'market_regime': agent_result.get('market_regime', 'unknown'),
                'current_strategy': agent_result.get('strategy_name', '未初始化'),
                'strategy_score': agent_result.get('selected_strategy_score', 0.0),
                'learning_cycles': len(getattr(self.agent, 'evolution_log', []))
            }
            
            # Step 2: 如果有基础信号，使用高级功能优化入场点
            signal_type = agent_result.get('signal_type', 'HOLD')
            
            if signal_type in ['BUY', 'SELL']:
                # 调用入场点优化
                entry_optimization = self.advanced_features.optimize_entry_point(
                    market_data=market_data,
                    signal_type=signal_type
                )
                
                # 检查置信度
                if entry_optimization['confidence'] >= self.confidence_threshold:
                    # 信号有效，返回优化后的结果
                    signal = {
                        'type': signal_type,
                        'confidence': entry_optimization['confidence'],
                        'entry_price': entry_optimization.get('optimal_entry_price', market_data['current_price']),
                        'stop_loss': entry_optimization.get('suggested_stop_loss'),
                        'take_profit': entry_optimization.get('suggested_take_profit'),
                        'reasoning': entry_optimization.get('reasoning', ''),
                        'optimization_details': entry_optimization,
                        'sia_state': sia_state,
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    logger.info(f"📊 交易信号生成: {signal_type} (置信度: {entry_optimization['confidence']:.2%})")
                    return signal
                else:
                    logger.info(f"⚠️ 信号置信度不足: {entry_optimization['confidence']:.2%} < {self.confidence_threshold:.2%}")
                    return {'type': 'HOLD', 'reason': '低置信度', 'sia_state': sia_state}
            else:
                return {'type': 'HOLD', 'reason': agent_result.get('reasoning', ''), 'sia_state': sia_state}
                
        except Exception as e:
            logger.error(f"❌ 生成交易信号失败: {e}")
            import traceback
            traceback.print_exc()
            return {'type': 'HOLD', 'reason': f'错误: {str(e)}'}
    
    def get_sia_state(self) -> Dict:
        """获取自我改进系统状态"""
        return {
            'market_regime': getattr(self.agent, 'current_market_regime', 'unknown'),
            'current_strategy': getattr(self.agent, 'current_strategy_id', '未初始化'),
            'strategy_score': 0.0,
            'learning_cycles': len(getattr(self.agent, 'evolution_log', []))
        }
