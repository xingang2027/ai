"""
🎯 Bayesian Optimizer - 贝叶斯优化器

使用贝叶斯优化算法进行策略参数优化：
- 高斯过程回归建模
- 采集函数选择下一个采样点
- 比网格搜索更高效
- 支持在线学习
"""

from typing import Dict, List, Optional, Callable, Tuple
import numpy as np
from scipy.special import erf, ndtr
from loguru import logger

try:
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import RBF, ConstantKernel
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logger.warning("⚠️ scikit-learn未安装，贝叶斯优化将使用简化版本")


class BayesianOptimizer:
    """贝叶斯优化器"""
    
    def __init__(self, n_initial_points: int = 5):
        """
        初始化贝叶斯优化器
        
        Args:
            n_initial_points: 初始随机采样点数
        """
        self.n_initial_points = n_initial_points
        self.observed_params: List[Dict] = []
        self.observed_scores: List[float] = []
        self.iteration_count = 0
        
        # 如果sklearn可用，初始化GP模型
        if SKLEARN_AVAILABLE:
            self.gp_model = self._create_gp_model()
        
        logger.info(f"✅ BayesianOptimizer初始化完成 (初始采样点: {n_initial_points})")
    
    def _create_gp_model(self):
        """创建高斯过程回归模型"""
        kernel = ConstantKernel(1.0) * RBF(length_scale=1.0)
        gp = GaussianProcessRegressor(
            kernel=kernel,
            n_restarts_optimizer=10,
            normalize_y=True,
            random_state=42
        )
        return gp
    
    def optimize(
        self,
        param_space: Dict[str, Tuple],
        objective_function: Callable,
        n_iterations: int = 20
    ) -> Dict:
        """
        执行贝叶斯优化
        
        Args:
            param_space: 参数空间，例如 {'ema_fast': (5, 30), 'sl_mult': (1.0, 3.0)}
                        格式为 {param_name: (min_value, max_value)}
            objective_function: 目标函数，返回性能指标（越高越好）
            n_iterations: 迭代次数
            
        Returns:
            最优参数字典
        """
        logger.info(f"🎯 开始贝叶斯优化 - 迭代次数: {n_iterations}")
        logger.info(f"📊 参数空间: {len(param_space)}个参数")
        
        # 重置观测数据
        self.observed_params = []
        self.observed_scores = []
        self.iteration_count = 0
        
        best_params = None
        best_score = -np.inf
        
        # 阶段1: 初始随机采样
        logger.info(f"🎲 阶段1: 初始随机采样 ({self.n_initial_points}个点)")
        for i in range(self.n_initial_points):
            params = self._sample_random(param_space)
            score = self._evaluate_objective(params, objective_function)
            
            self._add_observation(params, score)
            
            if score > best_score:
                best_score = score
                best_params = params.copy()
            
            logger.info(f"   [{i+1}/{self.n_initial_points}] Score: {score:.4f}")
        
        # 阶段2: 贝叶斯优化迭代
        logger.info(f"🔍 阶段2: 贝叶斯优化迭代 ({n_iterations}次)")
        for i in range(n_iterations):
            # 选择下一个采样点
            next_params = self._select_next_point(param_space)
            
            # 评估目标函数
            score = self._evaluate_objective(next_params, objective_function)
            
            # 添加观测
            self._add_observation(next_params, score)
            
            # 更新最优解
            if score > best_score:
                best_score = score
                best_params = next_params.copy()
                logger.info(f"   ✨ 新最优解! Iteration {i+1}: Score={best_score:.4f}")
            else:
                logger.debug(f"   Iteration {i+1}: Score={score:.4f} (当前最优: {best_score:.4f})")
            
            self.iteration_count += 1
        
        logger.info(
            f"✅ 贝叶斯优化完成!\n"
            f"   最优得分: {best_score:.4f}\n"
            f"   最优参数: {best_params}\n"
            f"   总迭代次数: {self.n_initial_points + n_iterations}"
        )
        
        return {
            'best_params': best_params,
            'best_score': best_score,
            'total_iterations': self.n_initial_points + n_iterations,
            'optimization_history': list(zip(self.observed_params, self.observed_scores))
        }
    
    def _sample_random(self, param_space: Dict[str, Tuple]) -> Dict:
        """随机采样参数"""
        params = {}
        for param_name, (min_val, max_val) in param_space.items():
            # 判断是否为整数类型
            if isinstance(min_val, int) and isinstance(max_val, int):
                params[param_name] = np.random.randint(min_val, max_val + 1)
            else:
                params[param_name] = np.random.uniform(min_val, max_val)
        
        return params
    
    def _evaluate_objective(self, params: Dict, objective_function: Callable) -> float:
        """评估目标函数"""
        try:
            score = objective_function(params)
            return float(score)
        except Exception as e:
            logger.warning(f"⚠️ 目标函数评估失败: {e}，返回-1000")
            return -1000.0
    
    def _add_observation(self, params: Dict, score: float):
        """添加观测数据"""
        self.observed_params.append(params)
        self.observed_scores.append(score)
    
    def _select_next_point(self, param_space: Dict[str, Tuple]) -> Dict:
        """
        选择下一个采样点（使用EI采集函数）
        
        Returns:
            下一个要评估的参数点
        """
        if not SKLEARN_AVAILABLE or len(self.observed_params) < 2:
            # 如果sklearn不可用或数据不足，随机采样
            return self._sample_random(param_space)
        
        try:
            # 准备训练数据
            X_train = self._params_to_array(self.observed_params, param_space)
            y_train = np.array(self.observed_scores)
            
            # 拟合GP模型
            self.gp_model.fit(X_train, y_train)
            
            # 生成候选点
            n_candidates = 1000
            candidates = [self._sample_random(param_space) for _ in range(n_candidates)]
            X_candidates = self._params_to_array(candidates, param_space)
            
            # 预测均值和方差
            mu, sigma = self.gp_model.predict(X_candidates, return_std=True)
            
            # 计算EI (Expected Improvement)
            best_f = np.max(y_train)
            improvement = mu - best_f
            z = improvement / (sigma + 1e-8)
            
            ei = improvement * self._norm_cdf(z) + sigma * self._norm_pdf(z)
            
            # 选择EI最大的点
            best_idx = np.argmax(ei)
            return candidates[best_idx]
            
        except Exception as e:
            logger.warning(f"⚠️ EI计算失败: {e}，回退到随机采样")
            return self._sample_random(param_space)
    
    def _params_to_array(self, params_list: List[Dict], param_space: Dict[str, Tuple]) -> np.ndarray:
        """将参数字典列表转换为numpy数组"""
        param_names = list(param_space.keys())
        X = np.zeros((len(params_list), len(param_names)))
        
        for i, params in enumerate(params_list):
            for j, name in enumerate(param_names):
                X[i, j] = params.get(name, 0)
        
        return X
    
    def _norm_cdf(self, x: np.ndarray) -> np.ndarray:
        """标准正态分布CDF"""
        return ndtr(x)
    
    def _norm_pdf(self, x: np.ndarray) -> np.ndarray:
        """标准正态分布PDF"""
        return np.exp(-0.5 * x**2) / np.sqrt(2 * np.pi)
    
    def get_optimization_summary(self) -> Dict:
        """获取优化摘要"""
        if not self.observed_scores:
            return {}
        
        return {
            'total_iterations': len(self.observed_scores),
            'best_score': max(self.observed_scores),
            'worst_score': min(self.observed_scores),
            'avg_score': np.mean(self.observed_scores),
            'std_score': np.std(self.observed_scores)
        }
