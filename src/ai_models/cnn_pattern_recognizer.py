"""
CNN 模式识别模型
识别 K 线形态并预测成功率

架构:
- Input (50 timesteps, 4 features: OHLC)
- Conv1D (32 filters, kernel=3)
- MaxPooling1D
- Conv1D (64 filters, kernel=3)
- GlobalAveragePooling1D
- Dense (64 units)
- Output (num_patterns classes)
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class CNNPatternRecognizer(nn.Module):
    """CNN 形态识别模型"""
    
    def __init__(self, input_channels: int = 4, num_patterns: int = 7, 
                 seq_length: int = 50, device: str = 'auto',
                 use_attention: bool = False, num_heads: int = 8):
        super(CNNPatternRecognizer, self).__init__()
        
        # 设备选择
        if device == 'auto':
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        else:
            self.device = torch.device(device)
        
        self.seq_length = seq_length
        # ✅ 增强版结构：3 层卷积 + 多头自注意力（对应 cnn_enhanced_augmented_*.pth）
        self.use_attention = use_attention
        self.num_heads = num_heads
        
        # CNN 层
        self.conv1 = nn.Conv1d(input_channels, 32, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm1d(32)
        self.pool1 = nn.MaxPool1d(kernel_size=2, stride=2)
        
        self.conv2 = nn.Conv1d(32, 64, kernel_size=3, padding=1)
        self.bn2 = nn.BatchNorm1d(64)
        self.pool2 = nn.MaxPool1d(kernel_size=2, stride=2)
        
        attention_dim = 128
        if self.use_attention:
            self.conv3 = nn.Conv1d(64, attention_dim, kernel_size=3, padding=1)
            self.bn3 = nn.BatchNorm1d(attention_dim)
            self.pool3 = nn.MaxPool1d(kernel_size=2, stride=2)
            self.attention = nn.MultiheadAttention(
                embed_dim=attention_dim, num_heads=num_heads, batch_first=True
            )
            fc_in_features = attention_dim
        else:
            fc_in_features = 64
        
        # 全局平均池化
        self.global_pool = nn.AdaptiveAvgPool1d(1)
        
        # 全连接层
        self.fc1 = nn.Linear(fc_in_features, 64)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(0.3)
        self.fc2 = nn.Linear(64, num_patterns)
        
        self.to(self.device)
        
        # 模式名称
        self.pattern_names = [
            'Doji',           # 十字星
            'Hammer',         # 锤子线
            'Shooting Star',  # 流星线
            'Bull Engulfing', # 看涨吞没
            'Bear Engulfing', # 看跌吞没
            'Inside Bar',     # 孕线
            'Outside Bar'     # 包容线
        ]
        
        logger.info(f"🕸️ CNNPatternRecognizer 初始化完成 (device={self.device})")
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, channels=4, seq_len=50)
        
        # Conv1 + Pooling
        x = self.conv1(x)
        x = self.bn1(x)
        x = self.relu(x)
        x = self.pool1(x)  # (batch, 32, 25)
        
        # Conv2 + Pooling
        x = self.conv2(x)
        x = self.bn2(x)
        x = self.relu(x)
        x = self.pool2(x)  # (batch, 64, 12)
        
        # 增强版：第 3 层卷积 + 多头自注意力（沿时间维）
        if self.use_attention:
            x = self.conv3(x)
            x = self.bn3(x)
            x = self.relu(x)
            x = self.pool3(x)          # (batch, 128, 6)
            x = x.transpose(1, 2)      # (batch, 6, 128)
            x, _ = self.attention(x, x, x)
            x = x.transpose(1, 2)      # (batch, 128, 6)
        
        # 全局平均池化
        x = self.global_pool(x)  # (batch, C, 1)
        x = x.squeeze(-1)  # (batch, C)
        
        # 全连接层
        x = self.fc1(x)
        x = self.relu(x)
        x = self.dropout(x)
        x = self.fc2(x)  # (batch, num_patterns)
        
        return x
    
    def predict_pattern(self, ohlc_data: np.ndarray) -> Tuple[str, float]:
        """
        识别 K 线形态
        
        Args:
            ohlc_data: OHLC 数据 (seq_len, 4)
        
        Returns:
            (pattern_name, confidence)
        """
        self.eval()
        
        with torch.no_grad():
            # 准备输入数据
            if len(ohlc_data.shape) == 2:
                ohlc_data = ohlc_data.T  # (4, seq_len)
                ohlc_data = ohlc_data[np.newaxis, :, :]  # (1, 4, seq_len)
            
            x_tensor = torch.FloatTensor(ohlc_data).to(self.device)
            outputs = self.forward(x_tensor)
            probabilities = torch.softmax(outputs, dim=1)
            
            confidence, predicted = torch.max(probabilities, 1)
            
            pattern_idx = predicted.item()
            pattern_name = self.pattern_names[pattern_idx] if pattern_idx < len(self.pattern_names) else 'Unknown'
            
            return pattern_name, confidence.item()
    
    def save(self, path: str):
        """保存模型"""
        # ✅ 修复：保存 input_channels，确保加载时维度匹配
        torch.save({
            'model_state_dict': self.state_dict(),
            'input_channels': self.conv1.in_channels,
            'num_patterns': len(self.pattern_names),
            'seq_length': self.seq_length,
            'use_attention': self.use_attention,
            'num_heads': self.num_heads
        }, path)
        logger.info(f"✅ CNN 模型已保存到 {path} (input_channels={self.conv1.in_channels})")
    
    @classmethod
    def load(cls, path: str, device: str = 'auto', num_heads: int = 8) -> 'CNNPatternRecognizer':
        """加载模型（自动识别标准版 / 增强版结构）"""
        checkpoint = torch.load(path, map_location=device if device != 'auto' else None, weights_only=False)
        state_dict = checkpoint['model_state_dict']
        
        # ✅ 修复：从 checkpoint 读取实际的 input_channels，避免维度不匹配
        # 优先使用保存的 input_channels，否则从 conv1.weight 形状推断
        if 'input_channels' in checkpoint:
            input_channels = checkpoint['input_channels']
        else:
            # 从 conv1.weight 形状推断: [out_channels, in_channels, kernel_size]
            conv1_weight_shape = state_dict['conv1.weight'].shape
            input_channels = conv1_weight_shape[1]  # 第二个维度是 in_channels
            logger.info(f"⚠️ Checkpoint 未保存 input_channels，从权重形状推断为 {input_channels}")
        
        num_patterns = checkpoint.get('num_patterns', 7)
        seq_length = checkpoint.get('seq_length', 50)
        
        # ✅ 增强版结构自动识别：存在 conv3 / attention 权重即视为 3 层卷积 + 注意力结构
        use_attention = bool(
            checkpoint.get('use_attention', False)
            or 'conv3.weight' in state_dict
            or 'attention.in_proj_weight' in state_dict
        )
        
        if use_attention:
            saved_heads = checkpoint.get('num_heads')
            if saved_heads:
                num_heads = saved_heads
            # 注意力头数必须能整除 embed_dim
            embed_dim = state_dict['attention.in_proj_weight'].shape[1] if 'attention.in_proj_weight' in state_dict else 128
            if num_heads <= 0 or embed_dim % num_heads != 0:
                num_heads = 8
                logger.warning(f"⚠️ 注意力头数不可用，回退为 {num_heads}")
            logger.info(f"🔎 检测到增强版 CNN 结构 (conv3 + attention, embed_dim={embed_dim}, heads={num_heads})")
        
        model = cls(input_channels=input_channels, num_patterns=num_patterns, seq_length=seq_length,
                    use_attention=use_attention, num_heads=num_heads)
        model.load_state_dict(state_dict)
        
        logger.info(f"✅ CNN 模型已从 {path} 加载 (input_channels={input_channels}, num_patterns={num_patterns}, "
                    f"use_attention={use_attention})")
        return model


class PatternDetector:
    """
    传统 K 线形态检测器（基于规则）
    用于生成训练数据和验证 CNN 预测
    """
    
    @staticmethod
    def detect_doji(open_price: float, high: float, low: float, close: float, 
                    threshold: float = 0.001) -> bool:
        """检测十字星"""
        body = abs(close - open_price)
        total_range = high - low
        return body < threshold * total_range and total_range > 0
    
    @staticmethod
    def detect_hammer(open_price: float, high: float, low: float, close: float) -> bool:
        """检测锤子线"""
        body = abs(close - open_price)
        lower_wick = min(open_price, close) - low
        upper_wick = high - max(open_price, close)
        total_range = high - low
        
        if total_range == 0:
            return False
        
        return (lower_wick > 2 * body and 
                upper_wick < body and 
                close > open_price)  # 阳线
    
    @staticmethod
    def detect_shooting_star(open_price: float, high: float, low: float, close: float) -> bool:
        """检测流星线"""
        body = abs(close - open_price)
        lower_wick = min(open_price, close) - low
        upper_wick = high - max(open_price, close)
        
        if high - low == 0:
            return False
        
        return (upper_wick > 2 * body and 
                lower_wick < body and 
                close < open_price)  # 阴线
    
    @staticmethod
    def detect_engulfing(prev_open: float, prev_high: float, prev_low: float, prev_close: float,
                         curr_open: float, curr_high: float, curr_low: float, curr_close: float) -> str:
        """
        检测吞没形态
        
        Returns:
            'bullish', 'bearish', or ''
        """
        # 前一根 K 线的实体
        prev_body = abs(prev_close - prev_open)
        prev_bullish = prev_close > prev_open
        
        # 当前 K 线的实体
        curr_body = abs(curr_close - curr_open)
        curr_bullish = curr_close > curr_open
        
        if curr_body <= prev_body:
            return ''
        
        # 看涨吞没：前阴后阳，且完全包裹
        if not prev_bullish and curr_bullish:
            if (curr_open < prev_close and curr_close > prev_open):
                return 'bullish'
        
        # 看跌吞没：前阳后阴，且完全包裹
        if prev_bullish and not curr_bullish:
            if (curr_open > prev_high and curr_close < prev_open):
                return 'bearish'
        
        return ''
    
    @staticmethod
    def detect_inside_bar(prev_open: float, prev_high: float, prev_low: float, prev_close: float,
                          curr_open: float, curr_high: float, curr_low: float, curr_close: float) -> bool:
        """检测孕线"""
        return (curr_high < prev_high and curr_low > prev_low)
    
    @staticmethod
    def detect_outside_bar(prev_open: float, prev_high: float, prev_low: float, prev_close: float,
                           curr_open: float, curr_high: float, curr_low: float, curr_close: float) -> bool:
        """检测包容线"""
        return (curr_high > prev_high and curr_low < prev_low)


class CNNPatternWrapper:
    """CNN 模式识别封装类"""
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.seq_length = self.config.get('seq_length', 50)
        
        self.model: Optional[CNNPatternRecognizer] = None
        self.detector = PatternDetector()
        
        logger.info("🔍 CNNPatternWrapper 初始化完成")
    
    def prepare_training_data(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        准备训练数据（使用规则检测器生成标签）
        
        Args:
            df: OHLCV 数据
        
        Returns:
            (X_sequences, y_labels)
        """
        X_seq, y_seq = [], []
        
        for i in range(len(df) - self.seq_length):
            window = df.iloc[i:i + self.seq_length]
            
            # 提取 OHLC 数据
            ohlc = window[['open', 'high', 'low', 'close']].values
            
            # 使用规则检测器标注最后一根 K 线
            last_row = window.iloc[-1]
            prev_row = window.iloc[-2]
            
            label = self._detect_and_label(
                prev_row['open'], prev_row['high'], prev_row['low'], prev_row['close'],
                last_row['open'], last_row['high'], last_row['low'], last_row['close']
            )
            
            X_seq.append(ohlc.T)  # (4, seq_len)
            y_seq.append(label)
        
        return np.array(X_seq), np.array(y_seq)
    
    def _detect_and_label(self, prev_o, prev_h, prev_l, prev_c, curr_o, curr_h, curr_l, curr_c) -> int:
        """使用规则检测器生成标签"""
        
        # 十字星
        if self.detector.detect_doji(curr_o, curr_h, curr_l, curr_c):
            return 0
        
        # 锤子线
        if self.detector.detect_hammer(curr_o, curr_h, curr_l, curr_c):
            return 1
        
        # 流星线
        if self.detector.detect_shooting_star(curr_o, curr_h, curr_l, curr_c):
            return 2
        
        # 吞没形态
        engulfing = self.detector.detect_engulfing(prev_o, prev_h, prev_l, prev_c, curr_o, curr_h, curr_l, curr_c)
        if engulfing == 'bullish':
            return 3
        elif engulfing == 'bearish':
            return 4
        
        # 孕线
        if self.detector.detect_inside_bar(prev_o, prev_h, prev_l, prev_c, curr_o, curr_h, curr_l, curr_c):
            return 5
        
        # 包容线
        if self.detector.detect_outside_bar(prev_o, prev_h, prev_l, prev_c, curr_o, curr_h, curr_l, curr_c):
            return 6
        
        # 无明确形态
        return 0  # 默认归为 Doji 类
    
    def train(self, X_train: np.ndarray, y_train: np.ndarray,
              X_val: np.ndarray = None, y_val: np.ndarray = None, epochs: int = 30) -> Dict:
        """
        训练模型

        Args:
            X_train: 训练特征
            y_train: 训练标签
            X_val: 验证特征（可选）
            y_val: 验证标签（可选）
            epochs: 训练轮数

        Returns:
            训练历史记录
        """
        input_channels = X_train.shape[1]  # 通常是 4 (OHLC)
        self.model = CNNPatternRecognizer(input_channels=input_channels)
        
        # 数据加载器
        train_dataset = TensorDataset(
            torch.FloatTensor(X_train),
            torch.LongTensor(y_train)
        )
        train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
        
        # 验证集准备
        if X_val is not None and y_val is not None:
            val_dataset = TensorDataset(
                torch.FloatTensor(X_val),
                torch.LongTensor(y_val)
            )
            val_loader = DataLoader(val_dataset, batch_size=32, shuffle=False)
        
        # 损失函数和优化器
        criterion = nn.CrossEntropyLoss()
        optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        
        history = {'loss': [], 'accuracy': [], 'val_loss': [], 'val_accuracy': []}
        
        logger.info(f"开始训练 CNN，共 {epochs} 轮...")
        
        for epoch in range(epochs):
            self.model.train()
            total_loss = 0
            correct = 0
            total = 0
            
            for batch_X, batch_y in train_loader:
                batch_X, batch_y = batch_X.to(self.model.device), batch_y.to(self.model.device)
                
                outputs = self.model(batch_X)
                loss = criterion(outputs, batch_y)
                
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
            if X_val is not None and y_val is not None:
                self.model.eval()
                val_loss = 0.0
                val_correct = 0
                val_total = 0
                with torch.no_grad():
                    for batch_X, batch_y in val_loader:
                        batch_X, batch_y = batch_X.to(self.model.device), batch_y.to(self.model.device)
                        outputs = self.model(batch_X)
                        loss = criterion(outputs, batch_y)
                        val_loss += loss.item()
                        _, predicted = torch.max(outputs, 1)
                        val_correct += (predicted == batch_y).sum().item()
                        val_total += batch_y.size(0)
                val_avg_loss = val_loss / len(val_loader)
                val_accuracy = val_correct / val_total
                history['val_loss'].append(val_avg_loss)
                history['val_accuracy'].append(val_accuracy)
                
                if (epoch + 1) % 10 == 0:
                    logger.info(f"Epoch [{epoch+1}/{epochs}] Loss: {avg_loss:.4f}, Acc: {accuracy:.4f}, "
                                f"Val Loss: {val_avg_loss:.4f}, Val Acc: {val_accuracy:.4f}")
            else:
                if (epoch + 1) % 10 == 0:
                    logger.info(f"Epoch [{epoch+1}/{epochs}] Loss: {avg_loss:.4f}, Acc: {accuracy:.4f}")
        
        logger.info("✅ CNN 训练完成!")
        return history
    
    def recognize_pattern(self, ohlc_data: np.ndarray) -> Dict:
        """
        识别 K 线形态
        
        Args:
            ohlc_data: OHLC 数据 (seq_len, 4)
        
        Returns:
            {
                'pattern': str,
                'confidence': float,
                'suggested_entry': float,
                'suggested_stop': float
            }
        """
        if self.model is None:
            raise ValueError("模型未训练")
        
        pattern_name, confidence = self.model.predict_pattern(ohlc_data)
        
        # 计算建议入场和止损位
        latest_price = ohlc_data[-1, 3]  # 最新收盘价
        
        suggested_entry = latest_price
        if 'Bull' in pattern_name or 'Hammer' in pattern_name:
            suggested_stop = ohlc_data[-1, 2]  # 最低价作为止损
        elif 'Bear' in pattern_name or 'Shooting' in pattern_name:
            suggested_stop = ohlc_data[-1, 1]  # 最高价作为止损
        else:
            suggested_stop = latest_price
        
        result = {
            'pattern': pattern_name,
            'confidence': confidence,
            'suggested_entry': suggested_entry,
            'suggested_stop': suggested_stop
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
    print("CNN 模式识别模型模块")
    print("请参考文档进行使用")
