"""
Multi-Scale 2-Class Weighted 实盘预测器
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
        
        # 2. 加载模型 (Multi-Scale 2-Class Weighted 使用 iTransformerWithMultiScale)
        checkpoint = torch.load(model_path, map_location='cpu')
        config = checkpoint['config']
        
        self.model = iTransformerWithMultiScale(
            input_dim=72,          # 训练时的特征数
            cnn_hidden_dim=64,
            d_model=256,
            nhead=8,
            num_layers=4,
            dim_feedforward=512,
            dropout=config.get('dropout', 0.15),
            seq_len=config.get('seq_length', 50),
            output_dim=2           # DOWN vs UP
        )
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()
        
        # 3. 决策阈值 (方案 C: 不对称置信度)
        self.hold_threshold = 0.505
        self.down_threshold = 0.505
        self.up_threshold = 0.505
        
        print("✅ Live Trading Predictor Ready!")

    def get_signal(self, df):
        """
        输入: 包含历史 K 线的 DataFrame
        输出: 'BUY', 'SELL', 或 'HOLD'
        """
        try:
            # 1. 特征工程
            features_df = self.extractor.extract_all_features(df)
            
            # 2. 准备输入数据 (取最后 50 条作为序列)
            seq_len = 50
            if len(features_df) < seq_len:
                return "HOLD", 0.5, "Insufficient data"
            
            # 使用固定的特征名列表（与训练时一致）
            feature_names = self.extractor.feature_names
            all_features = features_df[feature_names].values[-seq_len:]  # [50, input_dim]
            
            # 3. 模型推理
            with torch.no_grad():
                x = torch.FloatTensor(all_features).unsqueeze(0) # [1, 50, input_dim]
                
                logits, _ = self.model(x)  # iTransformerWithMultiScale 返回 (logits, attn_weights)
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
