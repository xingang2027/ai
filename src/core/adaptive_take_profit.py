"""
自适应智能止盈策略管理器
根据市场状态自动切换止盈配置，实现动态止盈策略执行
"""

from typing import Dict, List, Optional
from datetime import datetime
import yaml
import os
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

import MetaTrader5 as mt5


class MarketStateAnalyzer:
    """市场状态分析器"""
    
    def __init__(self, symbol: str = 'XAUUSD'):
        self.symbol = symbol
        self.volatility_thresholds = {
            'low': 100,      # 低波动：< 100点/小时
            'medium': 300,   # 中等波动：100-300点/小时
            'high': 500      # 高波动：> 500点/小时
        }
        self.trend_strength_thresholds = {
            'weak': 20,      # 弱趋势：< 20点/10根K线
            'medium': 50,    # 中等趋势：20-50点
            'strong': 100    # 强趋势：> 100点
        }
    
    def analyze_volatility(self, period: int = 20) -> Dict:
        """
        分析市场波动性
        
        Args:
            period: 分析周期（K线数量）
            
        Returns:
            Dict: {
                'volatility_points': float,  # 波动点数
                'level': str,                # 'low', 'medium', 'high'
                'atr': float                 # ATR值
            }
        """
        try:
            # 获取最近K线数据
            rates = mt5.copy_rates_from_pos(self.symbol, mt5.TIMEFRAME_H1, 0, period)
            if rates is None or len(rates) == 0:
                return {'volatility_points': 0, 'level': 'medium', 'atr': 0}
            
            # 计算平均真实波幅 (ATR)
            true_ranges = []
            for i in range(1, len(rates)):
                high = rates[i]['high']
                low = rates[i]['low']
                prev_close = rates[i-1]['close']
                
                tr = max(
                    high - low,
                    abs(high - prev_close),
                    abs(low - prev_close)
                )
                true_ranges.append(tr)
            
            atr = sum(true_ranges) / len(true_ranges) if true_ranges else 0
            
            # 转换为点数（黄金0.01 = 1点）
            volatility_points = atr / 0.01
            
            # 判断波动等级
            if volatility_points < self.volatility_thresholds['low']:
                level = 'low'
            elif volatility_points < self.volatility_thresholds['high']:
                level = 'medium'
            else:
                level = 'high'
            
            return {
                'volatility_points': volatility_points,
                'level': level,
                'atr': atr
            }
        
        except Exception as e:
            logger.error(f"❌ 波动性分析失败: {e}")
            return {'volatility_points': 0, 'level': 'medium', 'atr': 0}
    
    def analyze_trend(self, period: int = 10) -> Dict:
        """
        分析趋势强度
        
        Args:
            period: 分析周期
            
        Returns:
            Dict: {
                'trend_direction': str,     # 'up', 'down', 'sideways'
                'trend_strength': float,    # 趋势强度（点数）
                'level': str                # 'weak', 'medium', 'strong'
            }
        """
        try:
            rates = mt5.copy_rates_from_pos(self.symbol, mt5.TIMEFRAME_M15, 0, period)
            if rates is None or len(rates) < 2:
                return {'trend_direction': 'sideways', 'trend_strength': 0, 'level': 'weak'}
            
            # 计算价格变化
            start_price = rates[0]['close']
            end_price = rates[-1]['close']
            price_change = end_price - start_price
            change_points = abs(price_change) / 0.01
            
            # 判断趋势方向
            if abs(price_change) < 10 * 0.01:  # 小于10点视为横盘
                direction = 'sideways'
            elif price_change > 0:
                direction = 'up'
            else:
                direction = 'down'
            
            # 判断趋势强度
            if change_points < self.trend_strength_thresholds['weak']:
                strength_level = 'weak'
            elif change_points < self.trend_strength_thresholds['strong']:
                strength_level = 'medium'
            else:
                strength_level = 'strong'
            
            return {
                'trend_direction': direction,
                'trend_strength': change_points,
                'level': strength_level
            }
        
        except Exception as e:
            logger.error(f"❌ 趋势分析失败: {e}")
            return {'trend_direction': 'sideways', 'trend_strength': 0, 'level': 'weak'}
    
    def get_market_state(self) -> Dict:
        """
        获取综合市场状态
        
        Returns:
            Dict: 完整的市场状态信息
        """
        volatility = self.analyze_volatility()
        trend = self.analyze_trend()
        
        # 确定推荐策略
        strategy = self._recommend_strategy(volatility, trend)
        
        return {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'symbol': self.symbol,
            'volatility': volatility,
            'trend': trend,
            'recommended_strategy': strategy
        }
    
    def _recommend_strategy(self, volatility: Dict, trend: Dict) -> str:
        """
        根据市场状态推荐策略
        
        Args:
            volatility: 波动性分析结果
            trend: 趋势分析结果
            
        Returns:
            str: 推荐的策略名称 ('conservative', 'balanced', 'aggressive', 'simple')
        """
        vol_level = volatility['level']
        trend_level = trend['level']
        trend_dir = trend['trend_direction']
        
        # 策略推荐逻辑
        if vol_level == 'high':
            # 高波动：保守策略，快速锁定利润
            return 'conservative'
        
        elif vol_level == 'low' and trend_level == 'strong':
            # 低波动 + 强趋势：激进策略，让利润奔跑
            return 'aggressive'
        
        elif trend_dir == 'sideways':
            # 横盘：简化策略，快速进出
            return 'simple'
        
        else:
            # 其他情况：平衡策略
            return 'balanced'


class AdaptiveTakeProfitManager:
    """自适应止盈策略管理器"""
    
    def __init__(self, config_dir: str = 'config'):
        self.config_dir = config_dir
        self.market_analyzer = MarketStateAnalyzer('XAUUSD')
        
        # 加载所有预设配置
        self.strategies = {
            'conservative': self._load_config('risk_config_conservative.yaml'),
            'balanced': self._load_config('risk_config.yaml'),
            'aggressive': self._load_config('risk_config_aggressive.yaml'),
            'simple': self._load_config('risk_config_simple.yaml')
        }
        
        # 当前激活的策略
        self.current_strategy = 'balanced'
        self.current_config = self.strategies['balanced']
        
        # 策略切换历史
        self.switch_history = []
        
        # 上次检查时间
        self.last_check_time = None
        self.check_interval = 300  # 5分钟检查一次市场状态
        
        logger.info("✅ 自适应止盈策略管理器初始化完成")
        logger.info(f"   可用策略: {list(self.strategies.keys())}")
        logger.info(f"   当前策略: {self.current_strategy}")
    
    def _load_config(self, filename: str) -> Optional[Dict]:
        """加载配置文件"""
        try:
            filepath = os.path.join(self.config_dir, filename)
            if not os.path.exists(filepath):
                logger.warning(f"⚠️ 配置文件不存在: {filepath}")
                return None
            
            with open(filepath, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            logger.info(f"✅ 加载配置: {filename}")
            return config
        
        except Exception as e:
            logger.error(f"❌ 加载配置失败 {filename}: {e}")
            return None
    
    def check_and_switch_strategy(self) -> bool:
        """
        检查市场状态并决定是否切换策略
        
        Returns:
            bool: 是否发生了策略切换
        """
        now = datetime.now()
        
        # 检查是否需要更新（避免频繁检查）
        if self.last_check_time and (now - self.last_check_time).total_seconds() < self.check_interval:
            return False
        
        self.last_check_time = now
        
        # 分析市场状态
        market_state = self.market_analyzer.get_market_state()
        recommended = market_state['recommended_strategy']
        
        logger.info(f"📊 市场状态分析:")
        logger.info(f"   波动性: {market_state['volatility']['level']} "
                   f"({market_state['volatility']['volatility_points']:.0f}点)")
        logger.info(f"   趋势: {market_state['trend']['trend_direction']} "
                   f"(强度: {market_state['trend']['trend_strength']:.0f}点, "
                   f"{market_state['trend']['level']})")
        logger.info(f"   推荐策略: {recommended}")
        
        # 判断是否需要切换
        if recommended != self.current_strategy:
            success = self.switch_strategy(recommended, market_state)
            return success
        
        return False
    
    def switch_strategy(self, new_strategy: str, reason: Dict = None) -> bool:
        """
        切换到新策略
        
        Args:
            new_strategy: 新策略名称
            reason: 切换原因（市场状态）
            
        Returns:
            bool: 是否成功切换
        """
        if new_strategy not in self.strategies:
            logger.error(f"❌ 未知策略: {new_strategy}")
            return False
        
        if new_strategy == self.current_strategy:
            logger.debug(f"ℹ️ 策略未变化: {new_strategy}")
            return False
        
        old_strategy = self.current_strategy
        
        # 执行切换
        self.current_strategy = new_strategy
        self.current_config = self.strategies[new_strategy]
        
        # 记录切换历史
        switch_record = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'from': old_strategy,
            'to': new_strategy,
            'reason': reason
        }
        self.switch_history.append(switch_record)
        
        # 限制历史记录长度
        if len(self.switch_history) > 100:
            self.switch_history = self.switch_history[-50:]
        
        logger.info(f"🔄 策略切换: {old_strategy} → {new_strategy}")
        logger.info(f"   原因: 波动性={reason['volatility']['level']}, "
                   f"趋势={reason['trend']['trend_direction']}")
        
        # 输出新策略的关键参数
        tp_config = self.current_config.get('partial_take_profit', {})
        levels = tp_config.get('levels', [])
        trailing = self.current_config.get('trailing_stop', {})
        
        logger.info(f"   新策略参数:")
        for level in levels:
            logger.info(f"     级别{level['level']}: {level['profit_points']}点 "
                       f"→ 平仓{level['close_percentage']}%")
        logger.info(f"     移动止损: distance={trailing.get('trailing_distance_points', 0)}点, "
                   f"step={trailing.get('step_size_points', 0)}点")
        
        return True
    
    def get_current_config(self) -> Dict:
        """获取当前激活的配置"""
        return self.current_config
    
    def get_status_report(self) -> Dict:
        """获取状态报告"""
        return {
            'current_strategy': self.current_strategy,
            'available_strategies': list(self.strategies.keys()),
            'last_check': self.last_check_time.strftime('%Y-%m-%d %H:%M:%S') if self.last_check_time else None,
            'check_interval': self.check_interval,
            'switch_count': len(self.switch_history),
            'recent_switches': self.switch_history[-5:],  # 最近5次切换
            'current_config_summary': self._summarize_config()
        }
    
    def _summarize_config(self) -> Dict:
        """总结当前配置的关键参数"""
        tp_config = self.current_config.get('partial_take_profit', {})
        trailing = self.current_config.get('trailing_stop', {})
        
        levels_summary = []
        for level in tp_config.get('levels', []):
            levels_summary.append({
                'level': level['level'],
                'profit_points': level['profit_points'],
                'close_percentage': level['close_percentage']
            })
        
        return {
            'levels': levels_summary,
            'trailing_enabled': trailing.get('enabled', False),
            'trailing_distance': trailing.get('trailing_distance_points', 0),
            'check_interval': tp_config.get('check_interval', 10)
        }
    
    def manual_switch(self, strategy_name: str) -> bool:
        """
        手动切换策略
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            bool: 是否成功
        """
        if strategy_name not in self.strategies:
            logger.error(f"❌ 未知策略: {strategy_name}")
            logger.info(f"   可用策略: {list(self.strategies.keys())}")
            return False
        
        return self.switch_strategy(strategy_name, {'manual': True})


# 全局实例
adaptive_tp_manager = None


def initialize_adaptive_tp_manager(config_dir: str = 'config') -> AdaptiveTakeProfitManager:
    """初始化自适应止盈管理器"""
    global adaptive_tp_manager
    adaptive_tp_manager = AdaptiveTakeProfitManager(config_dir)
    return adaptive_tp_manager
