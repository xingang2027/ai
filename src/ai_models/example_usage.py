"""
AI 模型快速使用示例
演示如何使用特征工程、LSTM、CNN 和强化学习模块
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# ============================================
# 示例 1: 特征工程
# ============================================
def example_feature_engineering():
    """特征工程示例"""
    print("\n" + "="*60)
    print("示例 1: 特征工程")
    print("="*60)
    
    from src.ai_models.feature_engineering import FeatureExtractor
    
    # 生成模拟 OHLCV 数据
    dates = pd.date_range(start=datetime.now() - timedelta(days=100), periods=100, freq='4h')
    close = pd.Series(2000 + np.cumsum(np.random.randn(100) * 5))
    high = close + pd.Series(np.abs(np.random.randn(100)) * 2)
    low = close - pd.Series(np.abs(np.random.randn(100)) * 2)
    open_price = close.shift(1).fillna(close.iloc[0])
    volume = pd.Series(np.random.randint(100, 1000, 100))
    
    df = pd.DataFrame({
        'timestamp': dates,
        'open': open_price,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    })
    
    # 提取特征
    extractor = FeatureExtractor()
    features_df = extractor.extract_all_features(df)
    
    print(f"\n原始数据形状：{df.shape}")
    print(f"特征数据形状：{features_df.shape}")
    print(f"特征数量：{len(extractor.feature_names)}")
    print(f"\n部分特征:")
    print(features_df.columns[-10:].tolist())
    
    return features_df


# ============================================
# 示例 2: LSTM 趋势预测（简化版）
# ============================================
def example_lstm_prediction():
    """LSTM 预测示例"""
    print("\n" + "="*60)
    print("示例 2: LSTM 趋势预测")
    print("="*60)
    
    from src.ai_models.lstm_trend_predictor import LSTMTrendPredictor
    import torch
    
    # 创建模拟输入
    batch_size = 10
    seq_length = 20
    num_features = 30
    
    X = np.random.randn(batch_size, seq_length, num_features).astype(np.float32)
    
    # 初始化模型
    model = LSTMTrendPredictor(input_size=num_features, hidden_size=64)
    
    # 前向传播
    with torch.no_grad():
        x_tensor = torch.FloatTensor(X)
        outputs = model(x_tensor)
        probabilities = torch.softmax(outputs, dim=1)
        confidence, predicted = torch.max(probabilities, 1)
    
    print(f"\n输入形状：{X.shape}")
    print(f"输出形状：{outputs.shape}")
    print(f"预测类别：{predicted.numpy()}")
    print(f"置信度：{confidence.numpy()}")
    
    # 单样本预测
    sample = X[0]  # (seq_len, features)
    pred_class, conf = model.predict(sample)
    print(f"\n单样本预测：类别={pred_class}, 置信度={conf:.3f}")
    
    return model


# ============================================
# 示例 3: CNN 模式识别（简化版）
# ============================================
def example_cnn_pattern():
    """CNN 模式识别示例"""
    print("\n" + "="*60)
    print("示例 3: CNN 模式识别")
    print("="*60)
    
    from src.ai_models.cnn_pattern_recognizer import CNNPatternRecognizer, PatternDetector
    
    # 生成模拟 OHLC 数据
    seq_length = 50
    ohlc_data = np.random.randn(seq_length, 4) * 10 + 2000  # (50, 4)
    
    # 初始化模型
    model = CNNPatternRecognizer(input_channels=4, num_patterns=7)
    
    # 模式检测
    pattern_name, confidence = model.predict_pattern(ohlc_data)
    
    print(f"\n输入形状：{ohlc_data.shape}")
    print(f"识别结果：{pattern_name}")
    print(f"置信度：{confidence:.3f}")
    
    # 规则检测器
    detector = PatternDetector()
    last_bar = ohlc_data[-1]
    prev_bar = ohlc_data[-2]
    
    is_doji = detector.detect_doji(last_bar[0], last_bar[1], last_bar[2], last_bar[3])
    is_hammer = detector.detect_hammer(last_bar[0], last_bar[1], last_bar[2], last_bar[3])
    
    print(f"\n规则检测结果:")
    print(f"十字星：{'是' if is_doji else '否'}")
    print(f"锤子线：{'是' if is_hammer else '否'}")
    
    return model


# ============================================
# 示例 4: 强化学习仓位优化
# ============================================
def example_rl_optimization():
    """强化学习仓位优化示例"""
    print("\n" + "="*60)
    print("示例 4: 强化学习仓位优化")
    print("="*60)
    
    from src.ai_models.reinforcement_learning import PPOAgent, PositionOptimizer, TradingEnv
    
    # 创建环境
    env = TradingEnv(initial_balance=10000.0, max_position=0.5)
    
    # 重置环境
    state = env.reset()
    print(f"\n初始状态：{state}")
    
    # 创建 Agent
    agent = PPOAgent(state_dim=7)
    
    # 选择动作
    action, info = agent.select_action(state)
    print(f"选择动作：{action:.3f}")
    
    # 执行一步
    next_state, reward, done = env.step(action, price_change=0.01)
    print(f"奖励：{reward:.4f}")
    print(f"新状态：{next_state}")
    
    # 仓位优化器
    optimizer = PositionOptimizer()
    
    account_info = {
        'balance': 10000,
        'equity': 10200,
        'daily_pnl': 200,
        'drawdown': 0.01,
        'win_rate': 0.55,
        'profit_ratio': 1.5
    }
    
    market_info = {
        'volatility': 0.015
    }
    
    result = optimizer.optimize_position(account_info, market_info)
    print(f"\n优化结果:")
    print(f"建议仓位：{result['position_size']:.2f}手")
    print(f"置信度：{result['confidence']:.2f}")
    print(f"推理：{result['reasoning']}")
    
    return optimizer


# ============================================
# 主函数
# ============================================
def main():
    """运行所有示例"""
    print("\n" + "="*60)
    print("AI 模型快速使用示例")
    print("="*60)
    
    try:
        # 示例 1: 特征工程
        features_df = example_feature_engineering()
        
        # 示例 2: LSTM 预测
        lstm_model = example_lstm_prediction()
        
        # 示例 3: CNN 模式识别
        cnn_model = example_cnn_pattern()
        
        # 示例 4: 强化学习
        rl_optimizer = example_rl_optimization()
        
        print("\n" + "="*60)
        print("✅ 所有示例运行完成!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ 运行失败：{e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
