"""
参数同步器
同步回测最优参数到实盘系统，保持策略一致性

作者：AI Trading System
创建日期：2026-07-04
"""

from datetime import datetime, timedelta
from typing import Dict, Optional, List
import json
import os

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class ParameterSyncer:
    """
    参数同步器
    同步回测最优参数到实盘系统
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化参数同步器
        
        Args:
            config: 同步配置字典
        """
        self.config = config or {}
        
        # 回测结果路径
        self.backtest_results_path = self.config.get('backtest_results_path', 'src/backtest/results')
        
        # 同步频率（小时）
        self.sync_frequency_hours = self.config.get('sync_frequency_hours', 24)
        
        # 上次同步时间
        self.last_sync_time = None
        
        # 同步历史
        self.sync_history = []
        
        # 参数映射
        self.parameter_mapping = self.config.get('parameter_mapping', {})
        
        logger.info("✅ ParameterSyncer 初始化完成")
    
    def sync(self, live_engine) -> bool:
        """
        同步回测最优参数到实盘
        
        Args:
            live_engine: 实盘引擎实例
            
        Returns:
            bool: 是否成功同步
        """
        # 检查是否需要同步
        if self.last_sync_time and (datetime.now() - self.last_sync_time).total_seconds() < self.sync_frequency_hours * 3600:
            logger.info(f"⏭️ 同步频率未到，上次同步: {self.last_sync_time}")
            return False
        
        # 获取最优参数
        best_params = self._get_best_backtest_params()
        if not best_params:
            logger.warning("⚠️ 未找到最优回测参数")
            return False
        
        # 更新实盘引擎参数
        try:
            self._update_live_params(live_engine, best_params)
            
            # 记录同步
            self.last_sync_time = datetime.now()
            self._record_sync(best_params)
            
            logger.info(f"✅ 参数同步成功: {best_params}")
            return True
        except Exception as e:
            logger.error(f"❌ 参数同步失败: {e}")
            return False
    
    def _get_best_backtest_params(self) -> Optional[Dict]:
        """获取最优回测参数"""
        try:
            # 查找最新的回测结果文件
            result_files = []
            if os.path.exists(self.backtest_results_path):
                for filename in os.listdir(self.backtest_results_path):
                    if filename.endswith('.json'):
                        filepath = os.path.join(self.backtest_results_path, filename)
                        result_files.append((filepath, os.path.getmtime(filepath)))
            
            if not result_files:
                return None
            
            # 按修改时间排序，取最新的
            result_files.sort(key=lambda x: x[1], reverse=True)
            
            # 解析回测结果
            latest_file = result_files[0][0]
            with open(latest_file, 'r', encoding='utf-8') as f:
                backtest_result = json.load(f)
            
            # 提取最优参数
            best_params = {}
            
            # 尝试从不同结构中提取
            if 'optimized_params' in backtest_result:
                best_params = backtest_result['optimized_params']
            elif 'best_params' in backtest_result:
                best_params = backtest_result['best_params']
            elif 'params' in backtest_result:
                best_params = backtest_result['params']
            
            # 提取性能指标
            if 'performance' in backtest_result:
                best_params['_performance'] = backtest_result['performance']
            elif 'total_return' in backtest_result:
                best_params['_total_return'] = backtest_result['total_return']
            
            logger.info(f"📊 从 {latest_file} 获取最优参数")
            
            return best_params
        
        except Exception as e:
            logger.error(f"❌ 读取回测结果失败: {e}")
            return None
    
    def _update_live_params(self, live_engine, params: Dict):
        """更新实盘引擎参数"""
        # 应用参数映射
        mapped_params = {}
        for param_name, value in params.items():
            # 跳过内部字段
            if param_name.startswith('_'):
                continue
            
            # 应用映射
            if param_name in self.parameter_mapping:
                mapped_name = self.parameter_mapping[param_name]
            else:
                mapped_name = param_name
            
            mapped_params[mapped_name] = value
        
        # 更新策略参数
        if hasattr(live_engine, 'config'):
            if 'self_improving_agent' in live_engine.config:
                if 'strategy_params' in live_engine.config['self_improving_agent']:
                    live_engine.config['self_improving_agent']['strategy_params'].update(mapped_params)
        
        # 更新智能体参数
        if hasattr(live_engine, 'agent'):
            if hasattr(live_engine.agent, 'strategy_library'):
                for strategy_id, strategy in live_engine.agent.strategy_library.items():
                    if 'params' in strategy:
                        strategy['params'].update(mapped_params)
        
        # 更新风控参数
        if hasattr(live_engine, 'risk_controller'):
            if hasattr(live_engine.risk_controller, 'config'):
                live_engine.risk_controller.config.update(mapped_params)
        
        logger.info(f"📝 已更新 {len(mapped_params)} 个参数")
    
    def _record_sync(self, params: Dict):
        """记录同步历史"""
        sync_record = {
            'timestamp': datetime.now().isoformat(),
            'params': {k: v for k, v in params.items() if not k.startswith('_')},
            'performance': params.get('_performance', {}),
            'total_return': params.get('_total_return')
        }
        
        self.sync_history.append(sync_record)
        
        # 保持历史记录在合理范围内
        if len(self.sync_history) > 50:
            self.sync_history = self.sync_history[-50:]
    
    def get_sync_history(self) -> List[Dict]:
        """获取同步历史"""
        return self.sync_history
    
    def get_current_params(self, live_engine) -> Dict:
        """获取当前实盘参数"""
        params = {}
        
        # 从配置获取
        if hasattr(live_engine, 'config'):
            if 'self_improving_agent' in live_engine.config:
                if 'strategy_params' in live_engine.config['self_improving_agent']:
                    params.update(live_engine.config['self_improving_agent']['strategy_params'])
        
        # 从智能体获取
        if hasattr(live_engine, 'agent'):
            if hasattr(live_engine.agent, 'strategy_library'):
                # 获取当前策略的参数
                current_strategy_id = getattr(live_engine.agent, 'current_strategy_id', None)
                if current_strategy_id and current_strategy_id in live_engine.agent.strategy_library:
                    current_strategy = live_engine.agent.strategy_library[current_strategy_id]
                    if 'params' in current_strategy:
                        params.update(current_strategy['params'])
        
        return params
    
    def compare_params(self, live_engine) -> Dict:
        """比较回测最优参数和当前实盘参数"""
        best_params = self._get_best_backtest_params()
        current_params = self.get_current_params(live_engine)
        
        if not best_params:
            return {'error': '未找到回测最优参数'}
        
        comparison = {
            'best_params': {},
            'current_params': {},
            'differences': {}
        }
        
        # 合并所有参数名
        all_param_names = set(best_params.keys()) | set(current_params.keys())
        
        for param_name in all_param_names:
            # 跳过内部字段
            if param_name.startswith('_'):
                continue
            
            best_value = best_params.get(param_name)
            current_value = current_params.get(param_name)
            
            comparison['best_params'][param_name] = best_value
            comparison['current_params'][param_name] = current_value
            
            if best_value != current_value:
                comparison['differences'][param_name] = {
                    'best': best_value,
                    'current': current_value
                }
        
        comparison['has_differences'] = len(comparison['differences']) > 0
        comparison['difference_count'] = len(comparison['differences'])
        
        return comparison
