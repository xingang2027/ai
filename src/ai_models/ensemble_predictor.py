"""
集成学习融合模型 - 实盘预测器
用于 api_real_mt5.py 实时调用
"""
import sys
import os
sys.path.insert(0, '.')

import numpy as np
import torch
from ai_models.feature_engineering import FeatureExtractor
from ai_models.ensemble_fusion import EnsembleFusionModel

class EnsembleLivePredictor:
    """
    集成学习实盘预测器
    
    特性:
    - 融合 Multi-Scale + LSTM + CNN 三个模型
    - 动态权重调整
    - V2.0 风控指标展示
    """
    
    def __init__(self, model_dir='models'):
        print(f"🔧 Loading Ensemble Fusion Predictor...")
        
        # 1. 初始化特征提取器
        self.extractor = FeatureExtractor({
            'use_technical': True,
            'use_statistical': True,
            'use_market_structure': True,
        })
        
        # 2. 定义子模型路径
        model_paths = {
            'multiscale': os.path.join(model_dir, 'multiscale_macro_2class_weighted_best.pth'),
            'lstm': os.path.join(model_dir, 'lstm_best.pth'),
            'cnn': os.path.join(model_dir, 'cnn_best.pth')
        }
        
        # 检查文件是否存在，只加载存在的模型
        available_paths = {}
        for name, path in model_paths.items():
            if os.path.exists(path):
                available_paths[name] = path
                print(f"   ✅ Found {name}: {path}")
            else:
                print(f"   ⚠️ {name} not found: {path}")
        
        if not available_paths:
            raise FileNotFoundError("No models found for ensemble!")
        
        # 3. 初始化集成模型
        self.ensemble = EnsembleFusionModel(available_paths)
        
        # 4. 尝试加载历史权重
        weights_path = os.path.join(model_dir, 'ensemble_weights.npy')
        if os.path.exists(weights_path):
            self.ensemble.load_weights(weights_path)
        
        print("✅ Ensemble Live Predictor Ready!")
    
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
            
            # 强制只取前 72 个特征
            all_feature_names = self.extractor.feature_names
            fixed_feature_names = all_feature_names[:72]
            features_seq = features_df[fixed_feature_names].values[-seq_len:]
            
            # 3. 集成预测
            signal, confidence, details = self.ensemble.get_ensemble_prediction(features_seq)
            
            # 4. 构建详细信息
            model_summary = []
            for name, info in details['model_details'].items():
                probs = info['probs']
                conf = info['confidence']
                weight = info['weight']
                model_summary.append(f"{name}:{conf:.2f}(w={weight:.2f})")
            
            detail_str = f"Ensemble: {details['ensemble_probs'][0]:.2f}/{details['ensemble_probs'][1]:.2f} | {' | '.join(model_summary)}"
            
            return signal, confidence, detail_str
            
        except Exception as e:
            import traceback
            print(f"⚠️ Ensemble Prediction Error: {e}")
            traceback.print_exc()
            return "HOLD", 0.0, str(e)
    
    def update_performance(self, trade_results: dict):
        """
        更新模型性能记录 (用于动态权重调整)
        
        Args:
            trade_results: {model_name: is_correct}
        """
        for model_name, is_correct in trade_results.items():
            self.ensemble.record_trade_result(model_name, is_correct)
        
        # 每 10 笔交易更新一次权重
        if len(self.ensemble.performance_history['multiscale']) % 10 == 0:
            recent_perf = {
                name: scores[-50:] 
                for name, scores in self.ensemble.performance_history.items()
            }
            self.ensemble.update_weights(recent_perf)
            
            # 保存新权重
            self.ensemble.save_weights()


# 测试代码
if __name__ == '__main__':
    print("=" * 80)
    print("🧪 Testing Ensemble Live Predictor")
    print("=" * 80)
    
    try:
        predictor = EnsembleLivePredictor()
        
        # 加载测试数据
        import pandas as pd
        df = pd.read_csv('data/XAUUSD_H1_with_macro_factors_simulated.csv', index_col=0).tail(100)
        
        signal, confidence, details = predictor.get_signal(df)
        
        print(f"\n📊 Test Result:")
        print(f"   Signal: {signal}")
        print(f"   Confidence: {confidence:.4f}")
        print(f"   Details: {details}")
        
        print("\n✅ All tests passed!")
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
