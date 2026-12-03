"""
卡尔曼滤波器模块 - 金融时间序列降噪

基于卡尔曼滤波的递归状态估计，用于消除黄金市场微观结构噪声
（流动性瞬时枯竭、报价跳跃等）

参考：卡尔曼增强PPO实验显示可将夏普比率提升29倍，回撤降低96%
"""

import numpy as np
import pandas as pd
from typing import Dict, Optional, Tuple
from loguru import logger


class KalmanFilter:
    """
    标准卡尔曼滤波器
    
    状态空间模型:
        x_k = F * x_{k-1} + w_k  (状态转移)
        z_k = H * x_k + v_k      (观测方程)
    
    where:
        w_k ~ N(0, Q)  过程噪声
        v_k ~ N(0, R)  观测噪声
    """
    
    def __init__(self, 
                 initial_state: np.ndarray = None,
                 process_noise: float = 1e-5,
                 measurement_noise: float = 1e-2,
                 initial_covariance: float = 1.0):
        """
        初始化卡尔曼滤波器
        
        Args:
            initial_state: 初始状态向量 [position, velocity]
            process_noise: 过程噪声方差 Q
            measurement_noise: 观测噪声方差 R
            initial_covariance: 初始协方差 P
        """
        # 状态维度: [位置, 速度]
        self.dim_state = 2
        
        # 初始状态
        if initial_state is not None:
            self.x = initial_state.reshape(-1, 1)
        else:
            self.x = np.zeros((self.dim_state, 1))
        
        # 状态转移矩阵 (恒定速度模型)
        self.F = np.array([[1, 1],
                          [0, 1]], dtype=np.float64)
        
        # 观测矩阵 (只观测位置)
        self.H = np.array([[1, 0]], dtype=np.float64)
        
        # 过程噪声协方差
        self.Q = np.eye(self.dim_state) * process_noise
        
        # 观测噪声协方差
        self.R = np.array([[measurement_noise]], dtype=np.float64)
        
        # 初始协方差
        self.P = np.eye(self.dim_state) * initial_covariance
        
        logger.info(f"✅ Kalman Filter initialized")
        logger.debug(f"   Process noise Q: {process_noise}")
        logger.debug(f"   Measurement noise R: {measurement_noise}")
    
    def predict(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        预测步骤
        
        Returns:
            predicted_state: 预测状态
            predicted_covariance: 预测协方差
        """
        # 状态预测
        self.x = self.F @ self.x
        
        # 协方差预测
        self.P = self.F @ self.P @ self.F.T + self.Q
        
        return self.x.copy(), self.P.copy()
    
    def update(self, measurement: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        更新步骤
        
        Args:
            measurement: 观测值
            
        Returns:
            updated_state: 更新后的状态
            updated_covariance: 更新后的协方差
        """
        # 计算卡尔曼增益
        S = self.H @ self.P @ self.H.T + self.R  # 创新协方差
        K = self.P @ self.H.T @ np.linalg.inv(S)  # 卡尔曼增益
        
        # 状态更新
        y = measurement.reshape(-1, 1) - self.H @ self.x  # 创新
        self.x = self.x + K @ y
        
        # 协方差更新
        I = np.eye(self.dim_state)
        self.P = (I - K @ self.H) @ self.P
        
        return self.x.copy(), self.P.copy()
    
    def filter_single(self, measurement: float) -> float:
        """
        对单个观测值进行滤波
        
        Args:
            measurement: 观测值
            
        Returns:
            filtered_value: 滤波后的值
        """
        # 预测
        self.predict()
        
        # 更新
        updated_state, _ = self.update(np.array([measurement]))
        
        return updated_state[0, 0]
    
    def filter_sequence(self, measurements: np.ndarray) -> np.ndarray:
        """
        对序列数据进行滤波
        
        Args:
            measurements: 观测序列
            
        Returns:
            filtered_sequence: 滤波后的序列
        """
        filtered = np.zeros_like(measurements)
        
        for i, m in enumerate(measurements):
            filtered[i] = self.filter_single(m)
        
        return filtered
    
    def reset(self):
        """重置滤波器状态"""
        self.x = np.zeros((self.dim_state, 1))
        self.P = np.eye(self.dim_state)


class AdaptiveKalmanFilter(KalmanFilter):
    """
    自适应卡尔曼滤波器
    
    根据残差动态调整噪声参数，适应市场波动率变化
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        # 自适应参数
        self.residual_window = 20  # 残差窗口大小
        self.residuals = []
        self.adaptation_rate = 0.1  #  adaptation rate
        
        # 基础噪声参数
        self.base_Q = self.Q.copy()
        self.base_R = self.R.copy()
        
        logger.info("✅ Adaptive Kalman Filter initialized")
    
    def update(self, measurement: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        带自适应机制的更新步骤
        """
        # 计算创新（残差）
        y = measurement.reshape(-1, 1) - self.H @ self.x
        residual = float(y[0, 0])
        
        # 记录残差
        self.residuals.append(residual ** 2)
        if len(self.residuals) > self.residual_window:
            self.residuals.pop(0)
        
        # 自适应调整噪声参数
        if len(self.residuals) >= 10:
            avg_residual = np.mean(self.residuals[-10:])
            
            # 如果残差大，增加过程噪声（更相信观测）
            # 如果残差小，减少过程噪声（更相信模型）
            adaptation_factor = 1.0 + self.adaptation_rate * (avg_residual - self.base_R[0, 0])
            adaptation_factor = np.clip(adaptation_factor, 0.5, 2.0)
            
            self.Q = self.base_Q * adaptation_factor
            self.R = self.base_R * (2.0 - adaptation_factor)
        
        # 标准更新
        return super().update(measurement)


class KalmanFilterEnhancer:
    """
    卡尔曼滤波增强器
    
    对 OHLCV 数据应用卡尔曼滤波降噪
    """
    
    def __init__(self, use_adaptive: bool = True):
        """
        初始化增强器
        
        Args:
            use_adaptive: 是否使用自适应卡尔曼滤波
        """
        self.use_adaptive = use_adaptive
        self.filters: Dict[str, KalmanFilter] = {}
        
        logger.info(f"✅ KalmanFilterEnhancer initialized (adaptive={use_adaptive})")
    
    def _get_filter(self, column: str) -> KalmanFilter:
        """获取或创建指定列的滤波器"""
        if column not in self.filters:
            if self.use_adaptive:
                self.filters[column] = AdaptiveKalmanFilter(
                    process_noise=1e-5,
                    measurement_noise=1e-2
                )
            else:
                self.filters[column] = KalmanFilter(
                    process_noise=1e-5,
                    measurement_noise=1e-2
                )
        
        return self.filters[column]
    
    def filter_ohlc(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        对 OHLC 数据应用卡尔曼滤波
        
        Args:
            df: 包含 open, high, low, close 的 DataFrame
            
        Returns:
            filtered_df: 滤波后的 DataFrame
        """
        df_filtered = df.copy()
        
        # 对每个价格列应用滤波
        for col in ['open', 'high', 'low', 'close']:
            if col in df.columns:
                filter_obj = self._get_filter(col)
                df_filtered[col] = filter_obj.filter_sequence(df[col].values)
        
        # 确保高低点关系正确
        df_filtered['high'] = df_filtered[['open', 'high', 'low', 'close']].max(axis=1)
        df_filtered['low'] = df_filtered[['open', 'high', 'low', 'close']].min(axis=1)
        
        logger.debug(f"✅ OHLC filtered: {len(df)} bars")
        
        return df_filtered
    
    def filter_volume(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        对成交量数据应用卡尔曼滤波
        
        Args:
            df: 包含 volume 的 DataFrame
            
        Returns:
            filtered_df: 滤波后的 DataFrame
        """
        df_filtered = df.copy()
        
        if 'volume' in df.columns:
            filter_obj = self._get_filter('volume')
            df_filtered['volume'] = filter_obj.filter_sequence(df['volume'].values)
            
            # 成交量应为非负整数
            df_filtered['volume'] = df_filtered['volume'].clip(lower=0).astype(int)
        
        logger.debug(f"✅ Volume filtered: {len(df)} bars")
        
        return df_filtered
    
    def filter_ohlcv(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        对完整 OHLCV 数据应用卡尔曼滤波
        
        Args:
            df: 包含 open, high, low, close, volume 的 DataFrame
            
        Returns:
            filtered_df: 滤波后的 DataFrame
        """
        logger.info("🔄 Applying Kalman filter to OHLCV data...")
        
        # 滤波 OHLC
        df_filtered = self.filter_ohlc(df)
        
        # 滤波 Volume
        df_filtered = self.filter_volume(df_filtered)
        
        logger.info(f"✅ OHLCV filtering completed: {len(df_filtered)} bars")
        
        return df_filtered
    
    def reset_all(self):
        """重置所有滤波器"""
        for filter_obj in self.filters.values():
            filter_obj.reset()
        self.filters.clear()
        logger.info("✅ All filters reset")


def test_kalman_filter():
    """测试卡尔曼滤波器"""
    import matplotlib.pyplot as plt
    
    print("=" * 80)
    print("🧪 Testing Kalman Filter")
    print("=" * 80)
    
    # 生成测试数据（带噪声的正弦波）
    np.random.seed(42)
    t = np.linspace(0, 10, 200)
    true_signal = np.sin(t)
    noisy_signal = true_signal + np.random.normal(0, 0.3, len(t))
    
    # 应用卡尔曼滤波
    kf = KalmanFilter(process_noise=1e-4, measurement_noise=0.1)
    filtered_signal = kf.filter_sequence(noisy_signal)
    
    # 计算误差
    original_mse = np.mean((noisy_signal - true_signal) ** 2)
    filtered_mse = np.mean((filtered_signal - true_signal) ** 2)
    
    print(f"\n📊 Results:")
    print(f"   Original MSE:  {original_mse:.4f}")
    print(f"   Filtered MSE:  {filtered_mse:.4f}")
    print(f"   Improvement:   {(1 - filtered_mse/original_mse)*100:.2f}%")
    
    # 可视化
    plt.figure(figsize=(12, 6))
    plt.plot(t, true_signal, 'g-', label='True Signal', linewidth=2)
    plt.plot(t, noisy_signal, 'r.', label='Noisy Signal', alpha=0.5)
    plt.plot(t, filtered_signal, 'b-', label='Filtered Signal', linewidth=2)
    plt.legend()
    plt.title('Kalman Filter Test')
    plt.xlabel('Time')
    plt.ylabel('Value')
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig('kalman_filter_test.png', dpi=150)
    print(f"\n✅ Plot saved to: kalman_filter_test.png")
    
    return filtered_mse < original_mse


if __name__ == '__main__':
    import sys
    if sys.platform == 'win32':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    success = test_kalman_filter()
    
    if success:
        print("\n✅ Kalman filter test PASSED!")
    else:
        print("\n❌ Kalman filter test FAILED!")
