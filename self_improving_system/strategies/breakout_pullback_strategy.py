"""
🚀 Breakout Pullback Strategy - 突破回调策略封装

将原有的BreakoutPullbackAgent封装为策略库中的标准策略
"""

from typing import Dict, Optional
import sys
import os
import pandas as pd

# 添加项目根目录到路径，以便导入原有Agent
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from loguru import logger

try:
    from agents.breakout_pullback_agent import BreakoutPullbackAgent
    from agents.signal_types import SignalType
except ImportError as e:
    logger.warning(f"⚠️ 无法导入BreakoutPullbackAgent: {e}")
    BreakoutPullbackAgent = None
    SignalType = None

from .base_strategy import BaseStrategy


class BreakoutPullbackStrategy(BaseStrategy):
    """突破回调策略 - Sunrise Ogle Strategy"""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(
            strategy_id='breakout_pullback',
            name='Sunrise Ogle Breakout Pullback'
        )
        
        # 初始化底层Agent
        if BreakoutPullbackAgent is not None:
            self.agent = BreakoutPullbackAgent(config=config)
            logger.info("✅ BreakoutPullbackAgent初始化成功")
        else:
            self.agent = None
            logger.error("❌ BreakoutPullbackAgent不可用")
        
        # 策略元数据
        self.metadata = {
            'name': 'Sunrise Ogle Breakout Pullback',
            'description': '4阶段状态机突破回调策略，基于EMA三均线和ATR风险管理',
            'best_market_state': ['trending_up', 'trending_down'],
            'avg_win_rate': 0.55,
            'avg_profit_factor': 1.64,
            'timeframe': 'M5',
            'version': '1.0.0'
        }
    
    def _preprocess_market_data(self, market_data: Dict) -> Dict:
        """
        预处理市场数据，确保BreakoutPullbackAgent能正确接收
        
        Args:
            market_data: 原始市场数据（可能是list、dict或DataFrame）
            
        Returns:
            处理后的市场数据字典，包含'5M'键
        """
        # 如果已经是正确的格式（包含'5M'键的dict），直接返回
        if isinstance(market_data, dict) and '5M' in market_data:
            return market_data
        
        # 如果是dict但不包含'5M'，尝试从其他键获取
        if isinstance(market_data, dict):
            # 尝试从'H1'或其他时间框架获取
            for key in ['H1', 'records']:
                if key in market_data:
                    data = market_data[key]
                    if isinstance(data, pd.DataFrame):
                        return {'5M': data}
                    elif isinstance(data, list):
                        df = pd.DataFrame(data)
                        return {'5M': df}
        
        # 如果是list，转换为DataFrame并包装为dict
        if isinstance(market_data, list):
            if len(market_data) > 0:
                df = pd.DataFrame(market_data)
                return {'5M': df}
        
        # 如果是DataFrame，直接包装
        if isinstance(market_data, pd.DataFrame):
            return {'5M': market_data}
        
        # 未知格式，返回空dict
        logger.warning(f"⚠️ 未知的市场数据格式: {type(market_data)}")
        return {}
    
    def generate_signal(self, market_data: Dict) -> Dict:
        """
        生成交易信号
        
        Args:
            market_data: 市场数据字典，应包含'M5'键
            
        Returns:
            交易信号字典
        """
        if self.agent is None:
            logger.error("❌ Agent未初始化，无法生成信号")
            return self._create_error_signal("Agent未初始化")
        
        try:
            # 数据预处理：支持多种格式
            processed_data = self._preprocess_market_data(market_data)
            
            # 调用原有Agent的分析方法
            signal = self.agent.analyze(processed_data)
            
            # 转换为标准格式
            # SignalType枚举值: BUY=1, SELL=-1, HOLD=0，需要转换为字符串
            signal_type_map = {
                1: 'BUY',
                -1: 'SELL',
                0: 'HOLD',
                2: 'BUY',   # STRONG_BUY
                -2: 'SELL'  # STRONG_SELL
            }
            
            signal_type_value = signal.signal_type.value if hasattr(signal.signal_type, 'value') else int(signal.signal_type)
            signal_type_str = signal_type_map.get(signal_type_value, 'HOLD')
            
            result = {
                'strategy_id': self.strategy_id,
                'signal_type': signal_type_str,  # 'BUY', 'SELL', 'HOLD'
                'confidence': signal.confidence,
                'suggested_position': signal.suggested_position,
                'reasoning': signal.reasoning,
                'metadata': {
                    **signal.metadata,
                    'strategy_name': self.name,
                    'state_machine_phase': getattr(self.agent, 'current_state', 'UNKNOWN')
                }
            }
            
            # 记录日志
            if signal.signal_type != SignalType.HOLD:
                logger.info(
                    f"🚀 {self.name} 生成信号: {signal.signal_type.value} "
                    f"(置信度: {signal.confidence:.2f})"
                )
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 策略执行失败: {e}")
            return self._create_error_signal(str(e))
    
    def get_metadata(self) -> Dict:
        """获取策略元数据"""
        return self.metadata
    
    def _create_error_signal(self, error_msg: str) -> Dict:
        """创建错误信号"""
        return {
            'strategy_id': self.strategy_id,
            'signal_type': 'HOLD',
            'confidence': 0.0,
            'suggested_position': 0.0,
            'reasoning': f'错误: {error_msg}',
            'metadata': {
                'strategy_name': self.name,
                'error': error_msg
            }
        }
