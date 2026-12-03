"""
📋 Base Strategy - 策略基类定义
"""

from typing import Dict, Optional
from abc import ABC, abstractmethod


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
    
    def deactivate(self):
        """停用策略"""
        self.is_active = False
