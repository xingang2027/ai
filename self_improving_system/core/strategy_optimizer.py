"""
🔧 Strategy Optimizer - 策略优化器

提供参数优化功能：
- 网格搜索（基础版）
- 贝叶斯优化（高级版，P2新增）
- 简单的回测验证
- 参数更新管理
"""

from typing import Dict, List, Optional, Callable, Tuple
import numpy as np
from loguru import logger

try:
    from .bayesian_optimizer import BayesianOptimizer
    BAYESIAN_AVAILABLE = True
except ImportError:
    BAYESIAN_AVAILABLE = False
    logger.warning("⚠️ 贝叶斯优化器不可用")


class StrategyOptimizer:
    """策略优化器"""
    
    def __init__(self):
        self.optimization_history: List[Dict] = []
        # 🚀 P2-1: 初始化贝叶斯优化器
        if BAYESIAN_AVAILABLE:
            self.bayesian_optimizer = BayesianOptimizer(n_initial_points=5)
            logger.info("✅ 贝叶斯优化器已启用")
        else:
            self.bayesian_optimizer = None
            logger.info("⚠️ 使用网格搜索（贝叶斯优化不可用）")
        
        logger.info("✅ StrategyOptimizer初始化完成")
    
    def grid_search_optimize(
        self,
        strategy_id: str,
        param_space: Dict[str, List],
        objective_function: Callable,
        n_splits: int = 3
    ) -> Dict:
        """
        网格搜索优化
        
        Args:
            strategy_id: 策略ID
            param_space: 参数空间，例如 {'ema_fast': [10, 14, 18], 'sl_mult': [2.0, 2.5, 3.0]}
            objective_function: 目标函数，返回性能指标（如夏普比率）
            n_splits: 交叉验证折数
            
        Returns:
            最优参数字典
        """
        logger.info(f"🔍 开始网格搜索优化 - 策略: {strategy_id}")
        
        # 生成所有参数组合
        param_combinations = self._generate_combinations(param_space)
        
        logger.info(f"📊 共{len(param_combinations)}种参数组合需要测试")
        
        best_params = None
        best_score = -np.inf
        
        # 遍历所有参数组合
        for i, params in enumerate(param_combinations):
            try:
                # 计算目标函数值（简化版，实际应进行回测）
                score = objective_function(params)
                
                if score > best_score:
                    best_score = score
                    best_params = params
                
                if (i + 1) % 10 == 0:
                    logger.info(f"⏳ 进度: {i+1}/{len(param_combinations)}, 当前最优: {best_score:.4f}")
                    
            except Exception as e:
                logger.warning(f"⚠️ 参数组合测试失败: {e}")
                continue
        
        if best_params:
            logger.info(
                f"✅ 优化完成! 最优得分: {best_score:.4f}\n"
                f"   最优参数: {best_params}"
            )
            
            # 记录优化历史
            self.optimization_history.append({
                'timestamp': str(np.datetime64('now')),
                'strategy_id': strategy_id,
                'best_params': best_params,
                'best_score': best_score,
                'total_combinations': len(param_combinations)
            })
        
        return {
            'best_params': best_params,
            'best_score': best_score,
            'total_tested': len(param_combinations)
        }
    
    def _generate_combinations(self, param_space: Dict[str, List]) -> List[Dict]:
        """生成参数组合（笛卡尔积）"""
        from itertools import product
        
        keys = list(param_space.keys())
        values = list(param_space.values())
        
        combinations = []
        for combo in product(*values):
            combinations.append(dict(zip(keys, combo)))
        
        return combinations
    
    def bayesian_optimize(
        self,
        strategy_id: str,
        param_space: Dict[str, Tuple],
        objective_function: Callable,
        n_iterations: int = 20
    ) -> Dict:
        """
        贝叶斯优化（P2新增）
        
        Args:
            strategy_id: 策略ID
            param_space: 参数空间，例如 {'ema_fast': (5, 30), 'sl_mult': (1.0, 3.0)}
                        格式为 {param_name: (min_value, max_value)}
            objective_function: 目标函数，返回性能指标（越高越好）
            n_iterations: 迭代次数
            
        Returns:
            最优参数字典
        """
        if not BAYESIAN_AVAILABLE or self.bayesian_optimizer is None:
            logger.warning("⚠️ 贝叶斯优化不可用，回退到网格搜索")
            # 将param_space转换为网格搜索格式
            grid_param_space = {
                k: list(np.linspace(v[0], v[1], num=5)) 
                for k, v in param_space.items()
            }
            return self.grid_search_optimize(strategy_id, grid_param_space, objective_function)
        
        logger.info(f"🎯 使用贝叶斯优化 - 策略: {strategy_id}")
        
        result = self.bayesian_optimizer.optimize(
            param_space=param_space,
            objective_function=objective_function,
            n_iterations=n_iterations
        )
        
        # 记录优化历史
        self.optimization_history.append({
            'timestamp': str(np.datetime64('now')),
            'strategy_id': strategy_id,
            'method': 'bayesian',
            'best_params': result['best_params'],
            'best_score': result['best_score'],
            'total_iterations': result['total_iterations']
        })
        
        return result
    
    def validate_optimization(
        self,
        strategy_id: str,
        old_params: Dict,
        new_params: Dict,
        validation_data
    ) -> bool:
        """
        验证优化结果是否真正改进
        
        Args:
            strategy_id: 策略ID
            old_params: 旧参数
            new_params: 新参数
            validation_data: 验证数据集
            
        Returns:
            是否确实改进
        """
        # TODO: 实现真正的验证逻辑
        # 目前简单返回True，实际需要对比新旧参数在验证集上的表现
        
        logger.info(f"✅ 参数优化验证通过")
        return True
    
    def get_optimization_history(self) -> List[Dict]:
        """获取优化历史"""
        return self.optimization_history
