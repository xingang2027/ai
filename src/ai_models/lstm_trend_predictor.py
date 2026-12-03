"""
LSTM 趋势预测模型
基于历史价格和特征预测未来趋势方向

架构:
- Input (20 timesteps, N features)
- LSTM Layer 1 (64 units)
- Dropout (0.2)
- LSTM Layer 2 (32 units)
- Attention Mechanism
- Dense (32 units)
- Output (3 classes: up/down/sideways)
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class Attention(nn.Module):
    """注意力机制"""
    
    def __init__(self, hidden_size: int):
        super(Attention, self).__init__()
        self.attention = nn.Linear(hidden_size, 1)
        
    def forward(self, lstm_output: torch.Tensor) -> torch.Tensor:
        # lstm_output: (batch, seq_len, hidden_size)
        attention_weights = torch.softmax(self.attention(lstm_output), dim=1)
        context_vector = torch.sum(attention_weights * lstm_output, dim=1)
        return context_vector


class LSTMTrendPredictor(nn.Module):
    """LSTM 趋势预测模型"""
    
    def __init__(self, input_size: int, hidden_size: int = 64, num_layers: int = 2, 
                 num_classes: int = 3, dropout: float = 0.2, device: str = 'auto'):
        super(LSTMTrendPredictor, self).__init__()
        
        # 设备选择
        if device == 'auto':
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        else:
            self.device = torch.device(device)
        
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        
        # LSTM 层
        self.lstm1 = nn.LSTM(input_size, hidden_size, batch_first=True, dropout=dropout if num_layers > 1 else 0)
        self.lstm2 = nn.LSTM(hidden_size, hidden_size // 2, batch_first=True, dropout=dropout)
        
        # 注意力机制
        self.attention = Attention(hidden_size // 2)
        
        # 全连接层
        self.fc1 = nn.Linear(hidden_size // 2, 32)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(dropout)
        self.fc2 = nn.Linear(32, num_classes)
        
        self.to(self.device)
        logger.info(f"🧠 LSTMTrendPredictor 初始化完成 (device={self.device})")
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, seq_len, features)
        
        # LSTM 层 1
        lstm_out1, _ = self.lstm1(x)  # (batch, seq_len, hidden_size)
        
        # LSTM 层 2
        lstm_out2, _ = self.lstm2(lstm_out1)  # (batch, seq_len, hidden_size//2)
        
        # 注意力机制
        context = self.attention(lstm_out2)  # (batch, hidden_size//2)
        
        # 全连接层
        out = self.fc1(context)
        out = self.relu(out)
        out = self.dropout(out)
        out = self.fc2(out)  # (batch, num_classes)
        
        return out
    
    def predict(self, x: np.ndarray) -> Tuple[int, float]:
        """
        预测单样本
        
        Args:
            x: 输入特征 (seq_len, features) 或 (batch, seq_len, features)
        
        Returns:
            (predicted_class, confidence)
        """
        self.eval()
        
        with torch.no_grad():
            if len(x.shape) == 2:
                x = x.unsqueeze(0)  # 添加 batch 维度
            
            x_tensor = torch.FloatTensor(x).to(self.device)
            outputs = self.forward(x_tensor)
            probabilities = torch.softmax(outputs, dim=1)
            
            confidence, predicted = torch.max(probabilities, 1)
            
            return predicted.item(), confidence.item()
    
    def save(self, path: str):
        """保存模型"""
        torch.save({
            'model_state_dict': self.state_dict(),
            'input_size': self.input_size,
            'hidden_size': self.hidden_size,
            'num_layers': self.num_layers
        }, path)
        logger.info(f"✅ 模型已保存到 {path}")
    
    @classmethod
    def load(cls, path: str, device: str = 'auto') -> 'LSTMTrendPredictor':
        """加载模型"""
        checkpoint = torch.load(path, map_location=device if device != 'auto' else None)
        
        model = cls(
            input_size=checkpoint['input_size'],
            hidden_size=checkpoint['hidden_size'],
            num_layers=checkpoint['num_layers']
        )
        model.load_state_dict(checkpoint['model_state_dict'])
        
        logger.info(f"✅ 模型已从 {path} 加载")
        return model


class LSTMPredictorWrapper:
    """
    LSTM 预测器封装
    提供完整的训练、预测和评估功能
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        
        # 超参数
        self.seq_length = self.config.get('seq_length', 20)
        self.hidden_size = self.config.get('hidden_size', 64)
        self.learning_rate = self.config.get('learning_rate', 0.001)
        self.batch_size = self.config.get('batch_size', 32)
        self.epochs = self.config.get('epochs', 50)
        
        # 类别映射
        self.class_names = ['下跌', '震荡', '上涨']
        self.class_map = {'下跌': -1, '震荡': 0, '上涨': 1}
        
        # 模型实例
        self.model: Optional[LSTMTrendPredictor] = None
        self.feature_extractor = None
        
        logger.info("🤖 LSTMPredictorWrapper 初始化完成")
    
    def prepare_data(self, df: pd.DataFrame, feature_extractor) -> Tuple[np.ndarray, np.ndarray]:
        """
        准备训练数据
        
        Args:
            df: OHLCV 数据
            feature_extractor: 特征提取器
        
        Returns:
            (X_sequences, y_labels)
        """
        from src.ai_models.feature_engineering import DatasetBuilder
        
        # 1. 提取特征
        features_df = feature_extractor.extract_all_features(df)
        
        # 2. 创建目标变量（未来 20 期收益率）
        lookback = 20
        future_return = features_df['close'].shift(-lookback).pct_change(lookback)
        
        # 3. 分类标签
        threshold = 0.01  # 1% 阈值
        labels = []
        for ret in future_return:
            if pd.isna(ret):
                labels.append(np.nan)
            elif ret > threshold:
                labels.append(2)  # 上涨
            elif ret < -threshold:
                labels.append(0)  # 下跌
            else:
                labels.append(1)  # 震荡
        
        features_df['label'] = labels
        
        # 4. 删除 NaN
        features_df = features_df.dropna()
        
        # 5. 构建序列
        feature_cols = feature_extractor.feature_names
        X = features_df[feature_cols].values
        
        # 创建序列
        X_seq, y_seq = [], []
        for i in range(len(X) - self.seq_length):
            X_seq.append(X[i:i + self.seq_length])
            y_seq.append(features_df['label'].iloc[i + self.seq_length])
        
        X_seq = np.array(X_seq, dtype=np.float32)
        y_seq = np.array(y_seq, dtype=np.int64)
        
        logger.info(f"✅ 数据准备完成：X={X_seq.shape}, y={y_seq.shape}")
        
        return X_seq, y_seq
    
    def train(self, X_train: np.ndarray, y_train: np.ndarray, 
              X_val: np.ndarray = None, y_val: np.ndarray = None) -> Dict:
        """
        训练模型
        
        Args:
            X_train: 训练特征 (batch, seq_len, features)
            y_train: 训练标签
            X_val: 验证特征
            y_val: 验证标签
        
        Returns:
            训练历史记录
        """
        # 初始化模型
        input_size = X_train.shape[2]
        self.model = LSTMTrendPredictor(input_size=input_size, hidden_size=self.hidden_size)
        
        # 数据加载器
        train_dataset = TensorDataset(
            torch.FloatTensor(X_train),
            torch.LongTensor(y_train)
        )
        train_loader = DataLoader(train_dataset, batch_size=self.batch_size, shuffle=True)
        
        # 损失函数和优化器
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(self.model.parameters(), lr=self.learning_rate)
        
        # 【优化1】添加学习率调度器 - 当验证准确率不再提升时降低学习率
        scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode='max', patience=5, factor=0.5, min_lr=1e-6
        )
        
        # 训练循环
        history = {'loss': [], 'accuracy': []}
        
        logger.info(f"开始训练，共 {self.epochs} 轮...")
        
        for epoch in range(self.epochs):
            self.model.train()
            total_loss = 0
            correct = 0
            total = 0
            
            for batch_X, batch_y in train_loader:
                batch_X, batch_y = batch_X.to(self.model.device), batch_y.to(self.model.device)
                
                # 前向传播
                outputs = self.model(batch_X)
                loss = criterion(outputs, batch_y)
                
                # 反向传播
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                
                total_loss += loss.item()
                _, predicted = torch.max(outputs, 1)
                correct += (predicted == batch_y).sum().item()
                total += batch_y.size(0)
            
            avg_loss = total_loss / len(train_loader)
            accuracy = correct / total
            history['loss'].append(avg_loss)
            history['accuracy'].append(accuracy)
            
            # 验证
            val_acc = None
            if X_val is not None and y_val is not None:
                val_acc = self.evaluate(X_val, y_val)
                # 【优化1】更新学习率调度器
                scheduler.step(val_acc)
            
            if (epoch + 1) % 10 == 0 or epoch == 0:
                logger.info(f"Epoch [{epoch+1}/{self.epochs}] "
                          f"Loss: {avg_loss:.4f}, Acc: {accuracy:.4f}"
                          f"{f', Val Acc: {val_acc:.4f}' if val_acc else ''}")
        
        logger.info("✅ 训练完成!")
        return history
    
    def evaluate(self, X_test: np.ndarray, y_test: np.ndarray) -> float:
        """评估模型准确率"""
        if self.model is None:
            raise ValueError("模型未训练")
        
        self.model.eval()
        
        with torch.no_grad():
            X_tensor = torch.FloatTensor(X_test).to(self.model.device)
            outputs = self.model(X_tensor)
            _, predicted = torch.max(outputs, 1)
            
            correct = (predicted.cpu() == y_test).sum().item()
            accuracy = correct / len(y_test)
        
        logger.info(f"测试集准确率：{accuracy:.4f}")
        return accuracy
    
    def predict_trend(self, features: np.ndarray) -> Dict:
        """
        预测趋势
        
        Args:
            features: 特征序列 (seq_len, features)
        
        Returns:
            {
                'direction': 1/-1/0,
                'confidence': float,
                'class_name': str,
                'probabilities': dict
            }
        """
        if self.model is None:
            raise ValueError("模型未训练")
        
        pred_class, confidence = self.model.predict(features)
        class_name = self.class_names[pred_class]
        direction = self.class_map[class_name]
        
        # 计算各类别概率
        with torch.no_grad():
            x_tensor = torch.FloatTensor(features).unsqueeze(0).to(self.model.device)
            outputs = self.model(x_tensor)
            probs = torch.softmax(outputs, dim=1).cpu().numpy()[0]
        
        result = {
            'direction': direction,
            'confidence': confidence,
            'class_name': class_name,
            'probabilities': {
                '上涨': probs[2],
                '震荡': probs[1],
                '下跌': probs[0]
            }
        }
        
        return result
    
    def predict(self, X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        标准化预测接口 - 用于动态集成
        
        Args:
            X: Input features, shape [batch_size, seq_len, n_features]
        
        Returns:
            predictions: class indices, shape [batch_size]
            probabilities: probability distribution, shape [batch_size, n_classes]
        """
        if self.model is None:
            raise ValueError("Model not trained yet")
        
        self.model.eval()
        
        with torch.no_grad():
            X_tensor = torch.FloatTensor(X).to(self.model.device)
            outputs = self.model(X_tensor)
            probabilities = torch.softmax(outputs, dim=1)
            _, predicted = torch.max(outputs, 1)
        
        return predicted.cpu().numpy(), probabilities.cpu().numpy()


# 使用示例
if __name__ == "__main__":
    # 示例用法
    print("LSTM 趋势预测模型模块")
    print("请参考文档进行使用")
