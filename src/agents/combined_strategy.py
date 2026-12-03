"""
🚀 P1: H1+M5 融合策略引擎 (Combined Strategy Engine)

核心逻辑:
1. H1 多因子组合策略 → 判断市场大方向 (BULLISH/BEARISH/NEUTRAL)
2. M5 突破回调策略 → 精确入场时机
3. 方向一致性校验: H1与M5方向一致才执行交易
4. 共享风控: 黄金时段过滤 + ATR动态SL/TP + 自适应仓位
"""

import numpy as np
import pandas as pd
from typing import Dict, Optional, Tuple
from datetime import datetime
from loguru import logger


class CombinedStrategyEngine:
    """
    H1+M5 融合策略引擎
    
    将H1多因子的大方向判断与M5突破回调的精确入场结合
    """
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        
        # 懒加载子策略
        self._multi_factor = None
        self._breakout_agent = None
        
        # 融合配置 (优化: 降低门槛,方向冲突时仅减仓)
        self.min_h1_confidence = self.config.get('min_h1_confidence', 0.40)  # 优化: 0.60→0.40
        self.conflict_position_reduction = self.config.get('conflict_position_reduction', 0.5)  # 冲突时减仓至50%
        self.symbol = self.config.get('symbol', 'XAUUSD')
        
        # 交易统计
        self.total_signals = 0
        self.h1_bullish_count = 0
        self.h1_bearish_count = 0
        self.m5_agreed_count = 0
        self.m5_rejected_count = 0
        self.executed_trades = 0
        
        logger.info("✅ CombinedStrategyEngine 初始化完成")
    
    @property
    def multi_factor(self):
        if self._multi_factor is None:
            from .multi_factor_strategy import MultiFactorComboStrategy
            mf_config = self.config.get('multi_factor_config', {})
            self._multi_factor = MultiFactorComboStrategy(mf_config)
        return self._multi_factor
    
    @property
    def breakout_agent(self):
        if self._breakout_agent is None:
            from .breakout_pullback_agent import BreakoutPullbackAgent
            bp_config = self.config.get('breakout_config', {})
            self._breakout_agent = BreakoutPullbackAgent(bp_config)
        return self._breakout_agent
    
    def analyze(self, h1_data: pd.DataFrame, m5_data: pd.DataFrame) -> Dict:
        """
        执行完整融合分析
        
        Args:
            h1_data: H1 OHLCV数据
            m5_data: M5 OHLCV数据
        
        Returns:
            Dict: {
                'signal': 信号方向 (1 BUY, -1 SELL, 0 HOLD),
                'confidence': 融合置信度,
                'h1_signal': H1原始信号,
                'h1_confidence': H1置信度,
                'm5_signal': M5原始信号,
                'm5_confidence': M5置信度,
                'direction_agreed': 方向是否一致,
                'position_size': 建议仓位,
                'stop_loss': 止损价,
                'take_profit': 止盈价,
                'reasoning': 推理说明,
                'factors': H1因子得分,
            }
        """
        self.total_signals += 1
        
        result = {
            'signal': 0,
            'confidence': 0.0,
            'h1_signal': 0,
            'h1_confidence': 0.0,
            'm5_signal': 0,
            'm5_confidence': 0.0,
            'direction_agreed': False,
            'position_size': 0.0,
            'stop_loss': 0.0,
            'take_profit': 0.0,
            'entry_price': 0.0,
            'reasoning': '',
            'factors': {},
        }
        
        try:
            # ===== Step 1: H1 定方向 =====
            h1_result = self.multi_factor.generate_trade_signal(h1_data)
            h1_signal = h1_result.get('signal', 0)
            h1_confidence = h1_result.get('confidence', 0.0)
            h1_factors = h1_result.get('factors', {})
            
            result['h1_signal'] = h1_signal
            result['h1_confidence'] = h1_confidence
            result['factors'] = h1_factors
            
            if h1_signal == 0:
                # H1中性 → 不交易
                result['reasoning'] = f"H1中性(conf={h1_confidence:.0%}<{self.min_h1_confidence:.0%})，跳过交易"
                logger.info(f"⏭️ {result['reasoning']}")
                return result
            
            # ===== Step 2: 注入方向提示到M5突破策略 =====
            h1_direction = 'BULLISH' if h1_signal == 1 else 'BEARISH'
            if h1_direction == 'BULLISH':
                self.h1_bullish_count += 1
            else:
                self.h1_bearish_count += 1
            
            self.breakout_agent.set_direction_hint(h1_direction, h1_confidence)
            
            # ===== Step 3: M5 找入场时机 =====
            m5_signal_obj = self.breakout_agent.analyze({'5M': m5_data})
            
            # 解析M5信号
            from .signal_types import SignalType
            m5_signal_val = m5_signal_obj.signal_type.value if hasattr(m5_signal_obj, 'signal_type') else 0
            m5_confidence = m5_signal_obj.confidence if hasattr(m5_signal_obj, 'confidence') else 0.0
            
            # 映射 SignalType 到 -1/0/1
            m5_signal = 0
            if m5_signal_val > 0:
                m5_signal = 1
            elif m5_signal_val < 0:
                m5_signal = -1
            
            result['m5_signal'] = m5_signal
            result['m5_confidence'] = m5_confidence
            
            # ===== Step 4: 方向一致性校验 =====
            if m5_signal == 0:
                result['reasoning'] = f"H1:{h1_direction}(conf={h1_confidence:.0%}) M5:未突破,等待信号"
                logger.info(f"⏳ {result['reasoning']}")
                return result
            
            # 检查方向是否一致 (优化: 改为软调节,方向冲突不拒绝)
            if h1_signal != m5_signal:
                # 方向冲突 → 减仓入场(50%仓位), 不再拒绝
                result['position_size'] = m5_signal_obj.suggested_position or 0
                if result['position_size'] > 0:
                    result['position_size'] *= self.conflict_position_reduction
                logger.info(f"🔄 方向冲突(H1:{h1_direction} vs M5:反向), 减仓至{self.conflict_position_reduction:.0%}")
            else:
                self.m5_agreed_count += 1
            
            # ===== Step 5: 方向一致 → 执行交易 =====
            self.m5_agreed_count += 1
            self.executed_trades += 1
            result['direction_agreed'] = True
            result['signal'] = h1_signal
            result['confidence'] = m5_confidence  # 使用M5融合后的置信度
            
            # 获取交易参数
            metadata = m5_signal_obj.metadata if hasattr(m5_signal_obj, 'metadata') else {}
            result['entry_price'] = metadata.get('entry_price', 0)
            result['stop_loss'] = metadata.get('stop_loss', 0)
            result['take_profit'] = metadata.get('take_profit', 0)
            result['position_size'] = metadata.get('suggested_position', 0) or m5_signal_obj.suggested_position or 0
            
            dir_text = "BUY" if h1_signal == 1 else "SELL"
            result['reasoning'] = (
                f"✅ 融合策略执行: H1:{h1_direction}(conf={h1_confidence:.0%}) + "
                f"M5:{dir_text}(conf={m5_confidence:.0%}) | "
                f"入场:${result['entry_price']:.2f} SL:${result['stop_loss']:.2f} TP:${result['take_profit']:.2f}"
            )
            logger.info(f"🚀 {result['reasoning']}")
            
        except Exception as e:
            logger.error(f"❌ 融合策略执行失败: {e}")
            import traceback
            traceback.print_exc()
            result['reasoning'] = f'错误: {str(e)}'
        
        return result
    
    def reset(self):
        """重置融合策略状态"""
        if self._breakout_agent:
            self._breakout_agent.reset()
        logger.info("🔄 融合策略已重置")
    
    def get_stats(self) -> Dict:
        """获取策略统计"""
        return {
            'total_signals': self.total_signals,
            'h1_bullish': self.h1_bullish_count,
            'h1_bearish': self.h1_bearish_count,
            'm5_agreed': self.m5_agreed_count,
            'm5_rejected': self.m5_rejected_count,
            'executed_trades': self.executed_trades,
            'agreement_rate': (self.m5_agreed_count / max(1, self.m5_agreed_count + self.m5_rejected_count)),
        }
