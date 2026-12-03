"""
Multi-Scale+Macro 2-Class 实盘预测器

特性:
1. 不对称置信度阈值
   - DOWN (做空): 较低阈值 (0.60)
   - UP (做多): 较高阈值 (0.75)
2. HOLD 决策基于低置信度
3. 集成到 api_real_mt5.py
"""
import sys
import os
sys.path.insert(0, '.')

import numpy as np
import torch
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MultiScaleMacro2ClassPredictor:
    """
    2-Class 实盘预测器
    
    决策逻辑:
    - 如果置信度 < hold_threshold → HOLD
    - 如果预测 DOWN 且置信度 > down_threshold → SELL
    - 如果预测 UP 且置信度 > up_threshold → BUY
    - 否则 → HOLD
    """
    
    def __init__(self, 
                 model_path='models/multiscale_macro_2class_best.pth',
                 hold_threshold=0.65,
                 down_threshold=0.60,
                 up_threshold=0.75):
        """
        Args:
            model_path: 模型文件路径
            hold_threshold: HOLD 决策阈值
            down_threshold: DOWN (SELL) 信号置信度阈值
            up_threshold: UP (BUY) 信号置信度阈值（更高，因为 UP 准确率较低）
        """
        self.model_path = model_path
        self.hold_threshold = hold_threshold
        self.down_threshold = down_threshold
        self.up_threshold = up_threshold
        
        # 加载模型
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = self._load_model()
        
        logger.info(f"✅ MultiScaleMacro2ClassPredictor initialized")
        logger.info(f"   Model: {model_path}")
        logger.info(f"   HOLD threshold: {hold_threshold}")
        logger.info(f"   DOWN threshold: {down_threshold}")
        logger.info(f"   UP threshold:   {up_threshold}")
    
    def _load_model(self):
        """加载训练好的模型"""
        from ai_models.multiscale_cnn import iTransformerWithMultiScale
        
        # 创建模型架构
        model = iTransformerWithMultiScale(
            input_dim=72,  # 60 技术 + 12 宏观
            cnn_hidden_dim=64,
            d_model=256,
            nhead=8,
            num_layers=4,
            dim_feedforward=512,
            dropout=0.2,
            seq_len=50,
            output_dim=2,  # 2-Class
        )
        
        # 加载权重
        checkpoint = torch.load(self.model_path, map_location=self.device)
        model.load_state_dict(checkpoint['model_state_dict'])
        model.to(self.device)
        model.eval()
        
        logger.info(f"✅ Model loaded from {self.model_path}")
        
        return model
    
    def predict_with_confidence(self, features: np.ndarray) -> tuple:
        """
        预测并返回决策和置信度
        
        Args:
            features: Input features, shape [batch_size, seq_len, n_features]
        
        Returns:
            decisions: List of ['HOLD', 'BUY', 'SELL']
            confidences: Array of confidence scores
            probabilities: Raw probability distributions
        """
        if not isinstance(features, torch.Tensor):
            features_tensor = torch.FloatTensor(features).to(self.device)
        else:
            features_tensor = features.to(self.device)
        
        with torch.no_grad():
            outputs, _ = self.model(features_tensor)
            probabilities = torch.softmax(outputs, dim=1)
            _, predictions = torch.max(outputs, 1)
            
            predictions = predictions.cpu().numpy()
            probabilities = probabilities.cpu().numpy()
            confidences = np.max(probabilities, axis=1)
        
        # 应用不对称阈值决策
        decisions = []
        for pred, conf in zip(predictions, confidences):
            if conf < self.hold_threshold:
                # 低置信度 → HOLD
                decisions.append("HOLD")
            elif pred == 0:
                # 预测 DOWN
                if conf >= self.down_threshold:
                    decisions.append("SELL")
                else:
                    decisions.append("HOLD")
            else:
                # 预测 UP
                if conf >= self.up_threshold:
                    decisions.append("BUY")
                else:
                    decisions.append("HOLD")
        
        return decisions, confidences, probabilities
    
    def predict_single(self, features: np.ndarray) -> dict:
        """
        单样本预测（用于实盘）
        
        Args:
            features: Input features, shape [seq_len, n_features]
        
        Returns:
            Dict with decision, confidence, probabilities
        """
        # 添加 batch 维度
        if features.ndim == 2:
            features = features[np.newaxis, :]
        
        decisions, confidences, probabilities = self.predict_with_confidence(features)
        
        result = {
            'decision': decisions[0],
            'confidence': float(confidences[0]),
            'probabilities': probabilities[0].tolist(),
            'prediction_class': int(np.argmax(probabilities[0])),
            'timestamp': datetime.now().isoformat(),
        }
        
        return result
    
    def update_thresholds(self, hold=None, down=None, up=None):
        """动态调整阈值"""
        if hold is not None:
            self.hold_threshold = hold
        if down is not None:
            self.down_threshold = down
        if up is not None:
            self.up_threshold = up
        
        logger.info(f"🔄 Thresholds updated: HOLD={self.hold_threshold}, "
                   f"DOWN={self.down_threshold}, UP={self.up_threshold}")


# ==================== 测试代码 ====================
if __name__ == "__main__":
    print("=" * 80)
    print("🧪 Testing MultiScaleMacro2ClassPredictor")
    print("=" * 80)
    
    # 初始化预测器
    predictor = MultiScaleMacro2ClassPredictor()
    
    # 生成随机测试数据
    batch_size = 5
    seq_len = 50
    n_features = 72
    
    test_features = np.random.randn(batch_size, seq_len, n_features).astype(np.float32)
    
    # 预测
    decisions, confidences, probabilities = predictor.predict_with_confidence(test_features)
    
    print(f"\n📊 Test Results:")
    print(f"{'Sample':<10s} {'Decision':<10s} {'Confidence':<12s} {'Prob(DOWN)':<12s} {'Prob(UP)':<12s}")
    print("-" * 60)
    
    for i in range(batch_size):
        print(f"{i:<10d} {decisions[i]:<10s} {confidences[i]:<12.4f} "
              f"{probabilities[i][0]:<12.4f} {probabilities[i][1]:<12.4f}")
    
    # 统计
    from collections import Counter
    decision_counts = Counter(decisions)
    
    print(f"\n📈 Decision Distribution:")
    for decision, count in decision_counts.items():
        print(f"   {decision}: {count} ({count/batch_size*100:.1f}%)")
    
    print("\n✅ Predictor test completed!")
    print("=" * 80)
