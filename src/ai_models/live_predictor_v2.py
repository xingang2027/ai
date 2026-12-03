"""
Multi-Scale 2-Class Weighted 实盘预测器 (最终版)
用于 api_real_mt5.py 实时调用
"""
import sys
import os
sys.path.insert(0, '.')

import numpy as np
import torch
from ai_models.feature_engineering import FeatureExtractor
from ai_models.multiscale_cnn import iTransformerWithMultiScale

class LiveTradingPredictor:
    def __init__(self, model_path='models/multiscale_macro_2class_weighted_best.pth'):
        print(f"🔧 Loading Live Trading Predictor from {model_path}...")
        
        # 1. 初始化特征提取器
        self.extractor = FeatureExtractor({
            'use_technical': True,
            'use_statistical': True,
            'use_market_structure': True,
        })
        
        # 2. 加载模型 (V3.0 v1: 87 维特征)
        checkpoint = torch.load(model_path, map_location='cpu', weights_only=False)
        config = checkpoint['config']
        
        # ⚠️ 关键：使用 87 维特征（包含新增的 15 个高级特征）
        input_dim = config.get('input_dim', 87)
        
        self.model = iTransformerWithMultiScale(
            input_dim=input_dim,
            cnn_hidden_dim=64,
            d_model=256,
            nhead=8,
            num_layers=4,
            dim_feedforward=512,
            dropout=config.get('dropout', 0.2),
            seq_len=config.get('seq_length', 50),
            output_dim=2
        )
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()
        
        # 3. 决策阈值 (不对称阈值策略 - 优化版)
        # V3.0 v1 回测最优配置: DOWN=0.52, UP=0.48
        # 性能: 收益率 148.25%, 胜率 48.50%, 回撤 1.78%
        self.hold_threshold = 0.48
        self.down_threshold = 0.52   # DOWN 类小幅提高 (保持较高质量)
        self.up_threshold = 0.48     # UP 类小幅降低 (增加 BUY 信号)
        
        print("✅ Live Trading Predictor Ready!")

    def get_signal(self, df):
        """
        输入: 包含历史 K 线的 DataFrame
        输出: 'BUY', 'SELL', 或 'HOLD'
        """
        try:
            # 1. 特征工程
            features_df = self.extractor.extract_all_features(df)
            
            # 2. 准备输入数据
            seq_len = 50
            if len(features_df) < seq_len:
                return "HOLD", 0.5, "Insufficient data"
            
            # ✅ 使用所有 87 维特征
            feature_names = self.extractor.feature_names
            all_features = features_df[feature_names].values[-seq_len:]
            
            # 3. 模型推理
            with torch.no_grad():
                x = torch.FloatTensor(all_features).unsqueeze(0)
                logits, _ = self.model(x)
                probs = torch.softmax(logits, dim=1).numpy()[0]
                pred_class = np.argmax(probs)
                confidence = np.max(probs)
            
            # 4. 决策逻辑
            signal = "HOLD"
            if confidence >= self.hold_threshold:
                if pred_class == 0 and confidence >= self.down_threshold:
                    signal = "SELL"
                elif pred_class == 1 and confidence >= self.up_threshold:
                    signal = "BUY"
            
            return signal, confidence, f"P(DOWN)={probs[0]:.2f}, P(UP)={probs[1]:.2f}"
            
        except Exception as e:
            import traceback
            print(f"⚠️ Prediction Error: {e}")
            traceback.print_exc()
            return "HOLD", 0.0, str(e)
