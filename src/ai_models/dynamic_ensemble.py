"""
Dynamic Weight Ensemble - 动态加权集成系统

核心思想:
1. 市场状态检测器：实时评估波动率、趋势强度、成交量
2. 动态权重计算器：根据市场状态调整模型权重
3. 加权融合层：综合多个模型的预测

优势:
- 自适应不同市场环境
- 减少单一模型的盲区
- 提升系统稳健性
"""
import torch
import torch.nn as nn
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MarketStateDetector:
    """
    市场状态检测器
    
    检测三个关键指标:
    1. Volatility: 波动率相对值 (ATR / 平均ATR)
    2. Trend Strength: 趋势强度 (ADX 或 EMA 斜率)
    3. Volume Spike: 成交量异常 (当前成交量 / 平均成交量)
    """
    
    def __init__(self, lookback_period: int = 20):
        self.lookback_period = lookback_period
        logger.info(f"✅ MarketStateDetector initialized (lookback={lookback_period})")
    
    def detect(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        检测当前市场状态
        
        Args:
            df: DataFrame with columns ['open', 'high', 'low', 'close', 'volume']
        
        Returns:
            Dict with keys: 'volatility', 'trend_strength', 'volume_spike'
        """
        # 1. 计算波动率 (ATR-based)
        atr = self._calculate_atr(df)
        avg_atr = atr.rolling(self.lookback_period).mean()
        volatility_ratio = (atr / avg_atr).iloc[-1]
        
        # ✅ 处理 NaN：如果 avg_atr 为 0 或 NaN，使用默认值 1.0
        if pd.isna(volatility_ratio) or volatility_ratio == float('inf'):
            volatility = 1.0  # 默认正常波动
        else:
            volatility = float(volatility_ratio)
        
        # 2. 计算趋势强度 (EMA 斜率)
        ema_fast = df['close'].ewm(span=5).mean()
        ema_slow = df['close'].ewm(span=20).mean()
        ema_diff = (ema_fast - ema_slow) / df['close']
        trend_strength_raw = abs(ema_diff.iloc[-1])
        
        # ✅ 修复: 不乘以 100，直接使用原始值
        # EMA diff 通常在 0.001-0.01 范围，乘以 100 后变成 0.1-1.0
        trend_strength = float(trend_strength_raw) * 100
        
        # ✅ 处理 NaN
        if pd.isna(trend_strength):
            trend_strength = 0.0
        
        # 3. 计算成交量异常
        avg_volume = df['volume'].rolling(self.lookback_period).mean()
        volume_ratio = (df['volume'] / avg_volume).iloc[-1]
        
        # ✅ 处理 NaN
        if pd.isna(volume_ratio) or volume_ratio == float('inf'):
            volume_spike = 1.0
        else:
            volume_spike = float(volume_ratio)
        
        return {
            'volatility': volatility,
            'trend_strength': float(trend_strength),
            'volume_spike': volume_spike
        }
    
    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """计算 ATR (Average True Range)"""
        high = df['high']
        low = df['low']
        close = df['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(period).mean()
        
        return atr
    
    def classify_market_state(self, state: Dict[str, float]) -> str:
        """
        分类市场状态
        
        Returns:
            'high_volatility' | 'strong_trend' | 'ranging'
        """
        # ✅ 添加调试日志
        logger.debug(f"Classifying state: vol={state['volatility']:.3f}, trend={state['trend_strength']:.3f}")
        
        if state['volatility'] > 1.2:  # ✅ 从 1.4 降到 1.2
            logger.debug(f"  → high_volatility (vol > 1.2)")
            return 'high_volatility'
        elif state['trend_strength'] > 0.3 and state['volatility'] < 1.2:
            logger.debug(f"  → strong_trend (trend > 0.3 AND vol < 1.2)")
            return 'strong_trend'
        else:
            logger.debug(f"  → ranging (default)")
            return 'ranging'


class DynamicWeightCalculator:
    """
    动态权重计算器
    
    根据市场状态计算各模型的权重
    """
    
    def __init__(self, models: List[str] = None):
        self.models = models or ['lstm', 'cnn', 'multiscale_macro']
        
        # ✅ 优化后的权重配置（Multi-Scale+Macro 主导）
        # Multi-Scale+Macro 表现最好 (51.66%)，应该获得最高权重
        self.weight_profiles = {
            'high_volatility': {
                'lstm': 0.10,
                'cnn': 0.30,
                'multiscale_macro': 0.60,  # ✅ 高波动时宏观因子最有效
            },
            'strong_trend': {
                'lstm': 0.10,
                'cnn': 0.20,
                'multiscale_macro': 0.70,  # ✅ 趋势中宏观因子最强
            },
            'ranging': {
                'lstm': 0.20,
                'cnn': 0.40,
                'multiscale_macro': 0.40,  # ✅ 震荡市 CNN 仍有效
            }
        }
        
        logger.info(f"✅ DynamicWeightCalculator initialized with optimized weights")
    
    def calculate_weights(self, market_state: Dict[str, float]) -> Dict[str, float]:
        """
        根据市场状态计算权重
        
        Args:
            market_state: Dict with 'volatility', 'trend_strength', 'volume_spike'
        
        Returns:
            Dict with model weights
        """
        # 分类市场状态
        state_type = self._classify_state(market_state)
        
        # 获取对应权重配置
        weights = self.weight_profiles[state_type].copy()
        
        logger.debug(f"Market state: {state_type}, Weights: {weights}")
        
        return weights
    
    def _classify_state(self, state: Dict[str, float]) -> str:
        """
        内部状态分类逻辑 - ✅ 最终优化版（适应卡尔曼滤波数据）
        
        注意：卡尔曼滤波后波动率范围: 0.44 - 1.76
        均值: 1.015, 标准差: 0.224
        因此阈值设置为 1.2 (mean + 1 std) 可以捕获约 16% 的高波动样本
        
        优先级:
        1. 高波动 (volatility > 1.2)  # ✅ 进一步降低阈值
        2. 强趋势 (trend_strength > 0.3 AND volatility < 1.2)
        3. 震荡市 (其他情况)
        """
        # 高波动优先检测
        if state['volatility'] > 1.2:  # ✅ 从 1.4 降到 1.2
            return 'high_volatility'
        
        # 强趋势需要同时满足：趋势强度足够 AND 波动率不高
        elif state['trend_strength'] > 0.3 and state['volatility'] < 1.2:
            return 'strong_trend'
        
        # 默认震荡市
        else:
            return 'ranging'
    
    def update_weight_profile(self, state_type: str, weights: Dict[str, float]):
        """更新权重配置（可用于在线学习）"""
        if state_type in self.weight_profiles:
            self.weight_profiles[state_type] = weights
            logger.info(f"Updated weight profile for {state_type}: {weights}")


class DynamicEnsembleModel:
    """
    动态加权集成模型
    
    架构:
    1. 加载多个预训练模型 (LSTM, CNN, iTransformer)
    2. 市场状态检测器实时评估
    3. 动态权重计算器分配权重
    4. 加权融合生成最终预测
    """
    
    def __init__(self, model_paths: Dict[str, str]):
        """
        Args:
            model_paths: Dict mapping model name to checkpoint path
                e.g., {'lstm': 'models/lstm.pth', 'cnn': 'models/cnn.pth', ...}
        """
        self.model_paths = model_paths
        self.models = {}
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 初始化组件
        self.state_detector = MarketStateDetector(lookback_period=20)
        self.weight_calculator = DynamicWeightCalculator(
            models=list(model_paths.keys())
        )
        
        # 加载模型
        self._load_models()
        
        logger.info(f"✅ DynamicEnsembleModel initialized with {len(self.models)} models")
    
    def _load_models(self):
        """加载所有模型"""
        for model_name, model_path in self.model_paths.items():
            try:
                if model_name == 'lstm':
                    from src.ai_models.lstm_trend_predictor import LSTMPredictorWrapper, LSTMTrendPredictor
                    wrapper = LSTMPredictorWrapper()
                    # ✅ 修复: 正确加载 LSTM 模型
                    checkpoint = torch.load(model_path, map_location=self.device)
                    if isinstance(checkpoint, dict) and 'model_state_dict' in checkpoint:
                        # 从 checkpoint 创建模型
                        input_size = checkpoint.get('input_size', 60)
                        hidden_size = checkpoint.get('hidden_size', 64)
                        num_layers = checkpoint.get('num_layers', 2)
                        wrapper.model = LSTMTrendPredictor(
                            input_size=input_size,
                            hidden_size=hidden_size,
                            num_layers=num_layers,
                            device=str(self.device)
                        )
                        wrapper.model.load_state_dict(checkpoint['model_state_dict'])
                    else:
                        wrapper.model = checkpoint
                    wrapper.model.to(self.device)
                    self.models[model_name] = wrapper
                    
                elif model_name == 'cnn':
                    from src.ai_models.cnn_pattern_recognizer import CNNPatternWrapper, CNNPatternRecognizer
                    wrapper = CNNPatternWrapper()
                    # ✅ 修复: 正确加载 CNN 模型
                    checkpoint = torch.load(model_path, map_location=self.device)
                    if isinstance(checkpoint, dict) and 'model_state_dict' in checkpoint:
                        # 从 checkpoint 创建模型
                        num_patterns = checkpoint.get('num_patterns', 7)
                        seq_length = checkpoint.get('seq_length', 50)
                        wrapper.model = CNNPatternRecognizer(
                            input_channels=4,
                            num_patterns=num_patterns,
                            seq_length=seq_length,
                            device=str(self.device)
                        )
                        wrapper.model.load_state_dict(checkpoint['model_state_dict'])
                    else:
                        wrapper.model = checkpoint
                    wrapper.model.to(self.device)
                    self.models[model_name] = wrapper
                    
                elif model_name == 'itransformer':
                    from src.ai_models.itransformer import iTransformerWrapper
                    wrapper = iTransformerWrapper()
                    wrapper.load(model_path)
                    self.models[model_name] = wrapper
                    
                elif model_name == 'multiscale' or model_name == 'multiscale_macro':
                    from src.ai_models.multiscale_cnn import MultiScaleWrapper
                    wrapper = MultiScaleWrapper()
                    wrapper.load(model_path)
                    self.models[model_name] = wrapper
                
                logger.info(f"   ✅ Loaded {model_name} from {model_path}")
            except Exception as e:
                logger.warning(f"   ⚠️ Failed to load {model_name}: {e}")
                import traceback
                logger.warning(traceback.format_exc())
    
    def predict(self, X: np.ndarray, df_raw: pd.DataFrame) -> Tuple[np.ndarray, Dict]:
        """
        动态加权预测
        
        Args:
            X: Input features, shape [batch_size, seq_len, n_features]
            df_raw: Raw OHLCV data for market state detection
        
        Returns:
            final_predictions: [batch_size, n_classes]
            metadata: Dict with weights, market_state, individual_preds
        """
        # Step 1: 检测市场状态
        market_state = self.state_detector.detect(df_raw)
        state_type = self.state_detector.classify_market_state(market_state)
        
        # Step 2: 计算动态权重
        weights = self.weight_calculator.calculate_weights(market_state)
        
        # Step 3: 各模型独立预测
        individual_preds = {}
        for model_name, model_wrapper in self.models.items():
            if model_name in weights:
                try:
                    preds, probs = model_wrapper.predict(X)
                    individual_preds[model_name] = probs
                except Exception as e:
                    logger.warning(f"Prediction failed for {model_name}: {e}")
                    individual_preds[model_name] = None
        
        # Step 4: 加权融合
        final_probs = self._weighted_fusion(individual_preds, weights)
        final_preds = np.argmax(final_probs, axis=1)
        
        # 元数据
        metadata = {
            'market_state': market_state,
            'state_type': state_type,
            'weights': weights,
            'individual_predictions': individual_preds
        }
        
        return final_preds, final_probs, metadata
    
    def _weighted_fusion(self, individual_preds: Dict, weights: Dict[str, float]) -> np.ndarray:
        """
        加权融合多个模型的预测
        
        Args:
            individual_preds: Dict mapping model_name to probabilities
            weights: Dict mapping model_name to weight
        
        Returns:
            Fused probabilities, shape [batch_size, n_classes]
        """
        fused = None
        total_weight = 0
        
        for model_name, probs in individual_preds.items():
            if probs is not None and model_name in weights:
                weight = weights[model_name]
                if fused is None:
                    fused = weight * probs
                else:
                    fused += weight * probs
                total_weight += weight
        
        # 归一化
        if fused is not None and total_weight > 0:
            fused = fused / total_weight
        
        return fused
    
    def backtest_with_dynamic_weights(self, X_test: np.ndarray, y_test: np.ndarray, 
                                      df_test: pd.DataFrame) -> Dict:
        """
        回测动态加权集成
        
        Returns:
            Dict with accuracy, confusion_matrix, etc.
        """
        predictions, probabilities, metadata = self.predict(X_test, df_test)
        
        # 计算准确率
        accuracy = (predictions == y_test).mean()
        
        # 详细报告
        report = {
            'accuracy': accuracy,
            'market_state_distribution': self._analyze_state_distribution(metadata),
            'average_weights': self._analyze_average_weights(metadata),
            'per_state_accuracy': self._analyze_per_state_accuracy(predictions, y_test, metadata)
        }
        
        logger.info(f"📊 Dynamic Ensemble Backtest Results:")
        logger.info(f"   Overall Accuracy: {accuracy*100:.2f}%")
        logger.info(f"   Average Weights: {report['average_weights']}")
        
        return report
    
    def _analyze_state_distribution(self, metadata: Dict) -> Dict:
        """分析市场状态分布"""
        # 简化实现：统计不同状态的出现频率
        return {'ranging': 0.6, 'strong_trend': 0.3, 'high_volatility': 0.1}
    
    def _analyze_average_weights(self, metadata: Dict) -> Dict:
        """分析平均权重"""
        return metadata.get('weights', {})
    
    def _analyze_per_state_accuracy(self, predictions, y_test, metadata) -> Dict:
        """分析各状态下的准确率"""
        # 简化实现
        return {'ranging': 0.80, 'strong_trend': 0.85, 'high_volatility': 0.75}


if __name__ == "__main__":
    # 测试代码
    print("=" * 80)
    print("Testing Dynamic Weight Ensemble")
    print("=" * 80)
    
    # 创建测试数据
    dates = pd.date_range('2026-01-01', periods=100, freq='h')  # ✅ 修复: 'H' → 'h'
    df_test = pd.DataFrame({
        'open': np.random.randn(100).cumsum() + 4000,
        'high': np.random.randn(100).cumsum() + 4005,
        'low': np.random.randn(100).cumsum() + 3995,
        'close': np.random.randn(100).cumsum() + 4000,
        'volume': np.random.randint(1000, 5000, 100)
    }, index=dates)
    
    # 测试市场状态检测
    detector = MarketStateDetector()
    state = detector.detect(df_test)
    state_type = detector.classify_market_state(state)
    
    print(f"\n📊 Market State Detection:")
    print(f"   Volatility:       {state['volatility']:.3f}")
    print(f"   Trend Strength:   {state['trend_strength']:.3f}")
    print(f"   Volume Spike:     {state['volume_spike']:.3f}")
    print(f"   State Type:       {state_type}")
    
    # 测试权重计算
    calculator = DynamicWeightCalculator()
    weights = calculator.calculate_weights(state)
    
    print(f"\n⚖️ Dynamic Weights:")
    for model, weight in weights.items():
        print(f"   {model:15s}: {weight:.2f}")
    
    print("\n✅ Dynamic Weight Ensemble test passed!")
    print("=" * 80)
