"""
AI 模型包初始化
提供统一的导入接口
"""

from src.ai_models.feature_engineering import FeatureExtractor, DatasetBuilder, extract_features
from src.ai_models.lstm_trend_predictor import LSTMTrendPredictor, LSTMPredictorWrapper
from src.ai_models.cnn_pattern_recognizer import CNNPatternRecognizer, CNNPatternWrapper, PatternDetector
from src.ai_models.reinforcement_learning import PPOAgent, PositionOptimizer, TradingEnv
from src.ai_models.model_ensemble import ModelEnsemble, create_ensemble
from src.ai_models.model_trainer import ModelTrainer, create_trainer

__version__ = "1.0.0"

__all__ = [
    # 特征工程
    'FeatureExtractor',
    'DatasetBuilder', 
    'extract_features',
    
    # LSTM 趋势预测
    'LSTMTrendPredictor',
    'LSTMPredictorWrapper',
    
    # CNN 模式识别
    'CNNPatternRecognizer',
    'CNNPatternWrapper',
    'PatternDetector',
    
    # 强化学习
    'PPOAgent',
    'PositionOptimizer',
    'TradingEnv',
    
    # 模型集成
    'ModelEnsemble',
    'create_ensemble',
    
    # 模型训练
    'ModelTrainer',
    'create_trainer'
]
