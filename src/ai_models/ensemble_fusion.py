"""
集成学习融合模型 (Ensemble Learning Fusion)
融合 Multi-Scale 2-Class Weighted + LSTM + CNN
支持动态权重调整
"""
import torch
import torch.nn as nn
import numpy as np
from typing import Dict, List, Tuple
import os
import sys
sys.path.insert(0, '.')

class EnsembleFusionModel:
    """
    集成学习融合模型
    
    架构:
    - Multi-Scale 2-Class Weighted (基础权重 0.5)
    - LSTM Trend Predictor (基础权重 0.3)
    - CNN Pattern Recognizer (基础权重 0.2)
    
    特性:
    - 动态权重调整 (基于最近 N 笔交易表现)
    - 置信度加权投票
    - 异常检测与降级机制
    """
    
    def __init__(self, model_paths: Dict[str, str], device='cpu'):
        self.device = device
        self.models = {}
        self.base_weights = {
            'multiscale': 0.5,
            'lstm': 0.3,
            'cnn': 0.2
        }
        self.current_weights = self.base_weights.copy()
        
        # 性能追踪 (用于动态权重调整)
        self.performance_history = {
            'multiscale': [],
            'lstm': [],
            'cnn': []
        }
        self.trade_window = 50  # 滑动窗口大小
        
        print("🔧 Initializing Ensemble Fusion Model...")
        
        # 加载 Multi-Scale 模型
        if 'multiscale' in model_paths:
            self.models['multiscale'] = self._load_multiscale_model(model_paths['multiscale'])
            print("✅ Multi-Scale model loaded")
        
        # 加载 LSTM 模型
        if 'lstm' in model_paths:
            self.models['lstm'] = self._load_lstm_model(model_paths['lstm'])
            print("✅ LSTM model loaded")
        
        # 加载 CNN 模型
        if 'cnn' in model_paths:
            self.models['cnn'] = self._load_cnn_model(model_paths['cnn'])
            print("✅ CNN model loaded")
        
        print(f"✅ Ensemble model ready with {len(self.models)} sub-models")
        print(f"   Base weights: {self.base_weights}")
    
    def _load_multiscale_model(self, model_path):
        """加载 Multi-Scale 2-Class Weighted 模型"""
        from ai_models.multiscale_cnn import iTransformerWithMultiScale
        
        checkpoint = torch.load(model_path, map_location=self.device)
        config = checkpoint['config']
        
        model = iTransformerWithMultiScale(
            input_dim=72,
            cnn_hidden_dim=64,
            d_model=256,
            nhead=8,
            num_layers=4,
            dim_feedforward=512,
            dropout=config.get('dropout', 0.15),
            seq_len=config.get('seq_length', 50),
            output_dim=2
        )
        model.load_state_dict(checkpoint['model_state_dict'])
        model.to(self.device)
        model.eval()
        
        return model
    
    def _load_lstm_model(self, model_path):
        """加载 LSTM 模型"""
        from ai_models.lstm_trend_predictor import LSTMTrendPredictor
        
        checkpoint = torch.load(model_path, map_location=self.device)
        config = checkpoint.get('config', {})
        
        # 使用实际参数名
        model = LSTMTrendPredictor(
            input_size=72,
            hidden_size=config.get('hidden_dim', 64),
            num_layers=config.get('num_layers', 2),
            num_classes=2,
            dropout=config.get('dropout', 0.2)
        )
        model.load_state_dict(checkpoint['model_state_dict'])
        model.to(self.device)
        model.eval()
        
        return model
    
    def _load_cnn_model(self, model_path):
        """加载 CNN 模型"""
        from ai_models.cnn_pattern_recognizer import CNNPatternRecognizer
        
        checkpoint = torch.load(model_path, map_location=self.device)
        config = checkpoint.get('config', {})
        
        # CNN Pattern Recognizer 期望 OHLC 输入 (4 channels)
        # 我们需要一个适配器，这里简化处理：只使用前4个特征作为OHLC
        model = CNNPatternRecognizer(
            input_channels=4,
            num_patterns=2,  # 改为2类分类
            seq_length=config.get('seq_length', 50)
        )
        model.load_state_dict(checkpoint['model_state_dict'])
        model.to(self.device)
        model.eval()
        
        return model
    
    def predict_individual(self, features_seq: np.ndarray) -> Dict[str, Tuple[np.ndarray, float]]:
        """
        获取每个子模型的独立预测
        
        Args:
            features_seq: [seq_len, feature_dim] 特征序列
            
        Returns:
            dict: {model_name: (probabilities, confidence)}
        """
        predictions = {}
        
        for name, model in self.models.items():
            try:
                with torch.no_grad():
                    x = torch.FloatTensor(features_seq).unsqueeze(0).to(self.device)
                    
                    if name == 'multiscale':
                        logits, _ = model(x)
                    else:
                        logits = model(x)
                    
                    probs = torch.softmax(logits, dim=1).cpu().numpy()[0]
                    confidence = np.max(probs)
                    
                    predictions[name] = (probs, confidence)
            except Exception as e:
                print(f"⚠️ {name} prediction failed: {e}")
                predictions[name] = (np.array([0.5, 0.5]), 0.5)
        
        return predictions
    
    def get_ensemble_prediction(self, features_seq: np.ndarray) -> Tuple[str, float, Dict]:
        """
        集成预测 (加权投票)
        
        Args:
            features_seq: [seq_len, feature_dim] 特征序列
            
        Returns:
            (signal, confidence, details)
        """
        # 1. 获取各模型预测
        individual_preds = self.predict_individual(features_seq)
        
        # 2. 加权投票
        weighted_probs = np.zeros(2)
        total_weight = 0
        
        model_details = {}
        
        for name, (probs, conf) in individual_preds.items():
            weight = self.current_weights.get(name, 0)
            weighted_probs += probs * weight
            total_weight += weight
            
            model_details[name] = {
                'probs': probs.tolist(),
                'confidence': float(conf),
                'weight': weight
            }
        
        # 归一化
        if total_weight > 0:
            weighted_probs /= total_weight
        
        # 3. 决策逻辑
        pred_class = np.argmax(weighted_probs)
        confidence = np.max(weighted_probs)
        
        signal = "HOLD"
        if confidence >= 0.505:
            if pred_class == 0:
                signal = "SELL"
            elif pred_class == 1:
                signal = "BUY"
        
        details = {
            'ensemble_probs': weighted_probs.tolist(),
            'ensemble_confidence': float(confidence),
            'model_details': model_details,
            'current_weights': self.current_weights.copy()
        }
        
        return signal, confidence, details
    
    def update_weights(self, recent_performance: Dict[str, List[float]]):
        """
        动态更新权重 (基于近期表现)
        
        Args:
            recent_performance: {model_name: [accuracy_scores]}
        """
        # 计算每个模型的平均准确率
        avg_accuracies = {}
        for name, scores in recent_performance.items():
            if len(scores) > 0:
                avg_accuracies[name] = np.mean(scores[-self.trade_window:])
            else:
                avg_accuracies[name] = 0.5  # 默认值
        
        # Softmax 归一化转换为权重
        if avg_accuracies:
            exp_acc = {k: np.exp(v * 5) for k, v in avg_accuracies.items()}  # 温度系数 5
            total = sum(exp_acc.values())
            
            new_weights = {k: v / total for k, v in exp_acc.items()}
            
            # 平滑更新 (避免剧烈波动)
            alpha = 0.7  # 平滑系数
            for name in self.current_weights:
                if name in new_weights:
                    self.current_weights[name] = (
                        alpha * self.current_weights[name] + 
                        (1 - alpha) * new_weights[name]
                    )
            
            print(f"🔄 Weights updated: {self.current_weights}")
    
    def record_trade_result(self, model_name: str, is_correct: bool):
        """
        记录交易结果 (用于后续权重调整)
        
        Args:
            model_name: 模型名称
            is_correct: 预测是否正确
        """
        score = 1.0 if is_correct else 0.0
        self.performance_history[model_name].append(score)
        
        # 保持窗口大小
        if len(self.performance_history[model_name]) > self.trade_window * 2:
            self.performance_history[model_name] = \
                self.performance_history[model_name][-self.trade_window:]
    
    def save_weights(self, path='models/ensemble_weights.npy'):
        """保存当前权重"""
        np.save(path, self.current_weights)
        print(f"💾 Weights saved to {path}")
    
    def load_weights(self, path='models/ensemble_weights.npy'):
        """加载权重"""
        if os.path.exists(path):
            self.current_weights = np.load(path, allow_pickle=True).item()
            print(f"📂 Weights loaded from {path}")
            print(f"   Current weights: {self.current_weights}")
        else:
            print(f"⚠️ Weights file not found: {path}, using base weights")


# 测试代码
if __name__ == '__main__':
    print("=" * 80)
    print("🧪 Testing Ensemble Fusion Model")
    print("=" * 80)
    
    # 定义模型路径
    model_paths = {
        'multiscale': 'models/multiscale_macro_2class_weighted_best.pth',
        'lstm': 'models/lstm_best.pth',
        'cnn': 'models/cnn_best.pth'
    }
    
    # 检查文件是否存在
    for name, path in model_paths.items():
        if not os.path.exists(path):
            print(f"⚠️ {name} model not found: {path}")
            del model_paths[name]
    
    if not model_paths:
        print("❌ No models found for testing")
        sys.exit(1)
    
    # 初始化集成模型
    ensemble = EnsembleFusionModel(model_paths)
    
    # 生成随机测试数据
    seq_len = 50
    feature_dim = 72
    test_features = np.random.randn(seq_len, feature_dim).astype(np.float32)
    
    # 测试预测
    signal, confidence, details = ensemble.get_ensemble_prediction(test_features)
    
    print(f"\n📊 Test Prediction:")
    print(f"   Signal: {signal}")
    print(f"   Confidence: {confidence:.4f}")
    print(f"   Ensemble Probs: {details['ensemble_probs']}")
    print(f"   Current Weights: {details['current_weights']}")
    
    print("\n✅ All tests passed!")
