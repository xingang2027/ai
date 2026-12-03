"""
iTransformer: Inverted Transformer for Financial Time Series

核心创新:
1. 变量Token化: 将每个特征(价格、成交量、RSI等)作为独立Token
2. 自注意力机制: 学习特征间关联(如价格与成交量的关系)
3. 更长序列建模: 支持seq_length=50-100(LSTM仅20)

参考论文: "iTransformer: Inverted Transformers Are Effective for Time Series Forecasting"
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
from typing import Optional, Dict, Tuple
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PositionalEncoding(nn.Module):
    """位置编码 - 为时间步添加位置信息"""
    
    def __init__(self, d_model: int, max_len: int = 5000, dropout: float = 0.1):
        super().__init__()
        self.dropout = nn.Dropout(p=dropout)
        
        # 创建位置编码矩阵
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-np.log(10000.0) / d_model))
        
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        pe = pe.unsqueeze(0)  # (1, max_len, d_model)
        
        self.register_buffer('pe', pe)
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: Tensor, shape [batch_size, seq_len, d_model]
        """
        x = x + self.pe[:, :x.size(1), :]
        return self.dropout(x)


class VariableEmbedding(nn.Module):
    """变量嵌入层 - 将每个特征映射到高维空间"""
    
    def __init__(self, input_dim: int, d_model: int):
        super().__init__()
        self.embedding = nn.Linear(input_dim, d_model)
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: Tensor, shape [batch_size, seq_len, n_features]
        Returns:
            Tensor, shape [batch_size, seq_len, d_model]
        """
        return self.embedding(x)


class iTransformerBlock(nn.Module):
    """iTransformer 核心块 - 变量级别的自注意力"""
    
    def __init__(self, d_model: int, nhead: int, dim_feedforward: int = 256, 
                 dropout: float = 0.1, activation: str = 'relu'):
        super().__init__()
        
        # 多头自注意力 (在变量维度上)
        self.self_attn = nn.MultiheadAttention(
            embed_dim=d_model,
            num_heads=nhead,
            dropout=dropout,
            batch_first=True
        )
        
        # 前馈网络
        self.linear1 = nn.Linear(d_model, dim_feedforward)
        self.dropout = nn.Dropout(dropout)
        self.linear2 = nn.Linear(dim_feedforward, d_model)
        
        # 归一化层
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)
        
        # Dropout
        self.dropout1 = nn.Dropout(dropout)
        self.dropout2 = nn.Dropout(dropout)
        
        # 激活函数
        self.activation = F.relu if activation == 'relu' else F.gelu
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: Tensor, shape [batch_size, n_variables, d_model]
                注意: 这里是变量维度,不是时间维度!
        Returns:
            Tensor, shape [batch_size, n_variables, d_model]
        """
        # 自注意力 (变量间交互)
        attn_output, _ = self.self_attn(x, x, x)
        x = x + self.dropout1(attn_output)
        x = self.norm1(x)
        
        # 前馈网络
        ff_output = self.linear2(self.dropout(self.activation(self.linear1(x))))
        x = x + self.dropout2(ff_output)
        x = self.norm2(x)
        
        return x


class iTransformer(nn.Module):
    """
    iTransformer 主模型
    
    关键区别 vs 传统 Transformer:
    - 传统: 时间步作为Token, 自注意力在时间维度
    - iTransformer: 变量作为Token, 自注意力在变量维度
    
    优势:
    1. 更好地捕捉特征间关联(如价格-成交量关系)
    2. 对长序列更鲁棒
    3. 计算效率更高
    """
    
    def __init__(self, 
                 input_dim: int,        # 输入特征数 (如60个技术指标)
                 d_model: int = 128,    # 模型维度
                 nhead: int = 4,        # 注意力头数
                 num_layers: int = 3,   # Transformer层数
                 dim_feedforward: int = 256,
                 dropout: float = 0.1,
                 seq_len: int = 20,     # 时间序列长度
                 output_dim: int = 3):  # 输出类别数 (DOWN/HOLD/UP)
        super().__init__()
        
        self.input_dim = input_dim
        self.d_model = d_model
        self.seq_len = seq_len
        
        # 变量嵌入: 将每个时间步的特征映射到d_model
        self.var_embedding = VariableEmbedding(seq_len, d_model)
        
        # 位置编码: 为变量添加位置信息
        self.pos_encoding = PositionalEncoding(d_model, max_len=input_dim, dropout=dropout)
        
        # Transformer编码器层
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=dim_feedforward,
            dropout=dropout,
            batch_first=True,
            activation='gelu'
        )
        self.transformer_encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        
        # 全局池化 + 分类头
        self.global_pool = nn.AdaptiveAvgPool1d(1)
        self.classifier = nn.Sequential(
            nn.Linear(d_model, d_model // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_model // 2, output_dim)
        )
        
        # 初始化权重
        self._init_weights()
        
        logger.info(f"🤖 iTransformer initialized: input_dim={input_dim}, d_model={d_model}, "
                   f"nhead={nhead}, layers={num_layers}, seq_len={seq_len}")
    
    def _init_weights(self):
        """权重初始化"""
        for module in self.modules():
            if isinstance(module, nn.Linear):
                nn.init.xavier_uniform_(module.weight)
                if module.bias is not None:
                    nn.init.constant_(module.bias, 0)
            elif isinstance(module, nn.LayerNorm):
                nn.init.constant_(module.bias, 0)
                nn.init.constant_(module.weight, 1.0)
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: Input tensor, shape [batch_size, seq_len, n_features]
               例如: [32, 20, 60] 表示32个样本,每个样本20个时间步,60个特征
        
        Returns:
            Output logits, shape [batch_size, output_dim]
               例如: [32, 3] 表示32个样本的3类别预测
        """
        batch_size, seq_len, n_features = x.shape
        
        # Step 1: 转置 - 将变量作为主要维度
        # [batch, seq_len, n_features] -> [batch, n_features, seq_len]
        x = x.permute(0, 2, 1)
        
        # Step 2: 变量嵌入 - 每个变量的完整时间序列作为一个Token
        # [batch, n_features, seq_len] -> [batch, n_features, d_model]
        x = self.var_embedding(x)
        
        # Step 3: 位置编码
        # [batch, n_features, d_model]
        x = self.pos_encoding(x)
        
        # Step 4: Transformer编码 - 自注意力在变量维度
        # [batch, n_features, d_model] -> [batch, n_features, d_model]
        x = self.transformer_encoder(x)
        
        # Step 5: 全局池化 - 聚合所有变量信息
        # [batch, n_features, d_model] -> [batch, d_model, 1] -> [batch, d_model]
        x = self.global_pool(x.permute(0, 2, 1)).squeeze(-1)
        
        # Step 6: 分类
        # [batch, d_model] -> [batch, output_dim]
        output = self.classifier(x)
        
        return output


class iTransformerWrapper:
    """
    iTransformer 包装器 - 提供与现有系统兼容的接口
    
    功能:
    1. 数据预处理
    2. 模型训练
    3. 模型评估
    4. 模型保存/加载
    5. 预测接口
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 模型参数
        self.input_dim = self.config.get('input_dim', 60)
        self.d_model = self.config.get('d_model', 128)
        self.nhead = self.config.get('nhead', 4)
        self.num_layers = self.config.get('num_layers', 3)
        self.dim_feedforward = self.config.get('dim_feedforward', 256)
        self.dropout = self.config.get('dropout', 0.1)
        self.seq_len = self.config.get('seq_length', 20)
        self.output_dim = self.config.get('output_dim', 3)
        
        # 训练参数
        self.learning_rate = self.config.get('learning_rate', 0.001)
        self.batch_size = self.config.get('batch_size', 32)
        self.epochs = self.config.get('epochs', 50)
        
        # 初始化模型
        self.model = iTransformer(
            input_dim=self.input_dim,
            d_model=self.d_model,
            nhead=self.nhead,
            num_layers=self.num_layers,
            dim_feedforward=self.dim_feedforward,
            dropout=self.dropout,
            seq_len=self.seq_len,
            output_dim=self.output_dim
        ).to(self.device)
        
        # 优化器
        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.learning_rate,
            weight_decay=1e-5
        )
        
        # 学习率调度器
        self.scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            self.optimizer,
            mode='min',
            factor=0.5,
            patience=5,
            verbose=True
        )
        
        # 损失函数
        self.criterion = nn.CrossEntropyLoss()
        
        logger.info(f"✅ iTransformerWrapper initialized on {self.device}")
    
    def _validate_input_dim(self, actual_n_features: int):
        """验证输入特征维度与配置一致"""
        if actual_n_features != self.input_dim:
            logger.warning(
                f"⚠️ iTransformer 特征维度不匹配！"
                f"实际输入={actual_n_features}, 配置={self.input_dim}"
            )
    
    def train(self, X_train: np.ndarray, y_train: np.ndarray, 
              X_val: Optional[np.ndarray] = None, y_val: Optional[np.ndarray] = None,
              epochs: Optional[int] = None) -> Dict:
        """
        训练模型
        
        Args:
            X_train: Training data, shape [n_samples, seq_len, n_features]
            y_train: Training labels, shape [n_samples]
            X_val: Validation data (optional)
            y_val: Validation labels (optional)
            epochs: Number of epochs (overrides config)
        
        Returns:
            Training history dict
        """
        epochs = epochs or self.epochs
        
        # 验证特征维度
        self._validate_input_dim(X_train.shape[2])
        
        # 转换为Tensor
        X_train_tensor = torch.FloatTensor(X_train).to(self.device)
        y_train_tensor = torch.LongTensor(y_train).to(self.device)
        
        if X_val is not None and y_val is not None:
            X_val_tensor = torch.FloatTensor(X_val).to(self.device)
            y_val_tensor = torch.LongTensor(y_val).to(self.device)
        
        # 创建DataLoader
        train_dataset = torch.utils.data.TensorDataset(X_train_tensor, y_train_tensor)
        train_loader = torch.utils.data.DataLoader(
            train_dataset,
            batch_size=self.batch_size,
            shuffle=True
        )
        
        history = {
            'train_loss': [],
            'train_acc': [],
            'val_loss': [],
            'val_acc': []
        }
        
        logger.info(f"🚀 Starting iTransformer training for {epochs} epochs...")
        
        for epoch in range(epochs):
            # 训练阶段
            self.model.train()
            train_loss = 0.0
            train_correct = 0
            train_total = 0
            
            for batch_X, batch_y in train_loader:
                # 前向传播
                outputs = self.model(batch_X)
                loss = self.criterion(outputs, batch_y)
                
                # 反向传播
                self.optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                self.optimizer.step()
                
                # 统计
                train_loss += loss.item() * batch_X.size(0)
                _, predicted = torch.max(outputs, 1)
                train_total += batch_y.size(0)
                train_correct += (predicted == batch_y).sum().item()
            
            # 计算平均损失和准确率
            avg_train_loss = train_loss / train_total
            train_acc = train_correct / train_total
            
            history['train_loss'].append(avg_train_loss)
            history['train_acc'].append(train_acc)
            
            # 验证阶段
            val_loss = 0.0
            val_acc = 0.0
            if X_val is not None and y_val is not None:
                self.model.eval()
                with torch.no_grad():
                    val_outputs = self.model(X_val_tensor)
                    val_loss = self.criterion(val_outputs, y_val_tensor).item()
                    _, val_predicted = torch.max(val_outputs, 1)
                    val_acc = (val_predicted == y_val_tensor).float().mean().item()
                
                history['val_loss'].append(val_loss)
                history['val_acc'].append(val_acc)
                
                # 更新学习率
                self.scheduler.step(val_loss)
            
            # 打印进度
            if (epoch + 1) % 10 == 0 or epoch == 0:
                log_msg = f"Epoch [{epoch+1}/{epochs}] "
                log_msg += f"Train Loss: {avg_train_loss:.4f}, Train Acc: {train_acc:.4f}"
                if X_val is not None:
                    log_msg += f", Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.4f}"
                logger.info(log_msg)
        
        logger.info("✅ iTransformer training completed!")
        return history
    
    def evaluate(self, X_test: np.ndarray, y_test: np.ndarray) -> float:
        """
        评估模型
        
        Args:
            X_test: Test data, shape [n_samples, seq_len, n_features]
            y_test: Test labels, shape [n_samples]
        
        Returns:
            Test accuracy
        """
        self.model.eval()
        
        X_test_tensor = torch.FloatTensor(X_test).to(self.device)
        y_test_tensor = torch.LongTensor(y_test).to(self.device)
        
        with torch.no_grad():
            outputs = self.model(X_test_tensor)
            _, predicted = torch.max(outputs, 1)
            accuracy = (predicted == y_test_tensor).float().mean().item()
        
        logger.info(f"📊 Test Accuracy: {accuracy*100:.2f}%")
        return accuracy
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """
        预测
        
        Args:
            X: Input data, shape [n_samples, seq_len, n_features]
        
        Returns:
            Predicted class indices, shape [n_samples]
        """
        self.model.eval()
        
        X_tensor = torch.FloatTensor(X).to(self.device)
        
        with torch.no_grad():
            outputs = self.model(X_tensor)
            probabilities = F.softmax(outputs, dim=1)
            _, predicted = torch.max(outputs, 1)
        
        return predicted.cpu().numpy(), probabilities.cpu().numpy()
    
    def save(self, path: str):
        """保存模型"""
        torch.save({
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'config': self.config,
        }, path)
        logger.info(f"💾 iTransformer model saved to {path}")
    
    def load(self, path: str):
        """加载模型"""
        checkpoint = torch.load(path, map_location=self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        self.config = checkpoint.get('config', self.config)
        logger.info(f"📂 iTransformer model loaded from {path}")


if __name__ == "__main__":
    # 测试代码
    print("=" * 80)
    print("Testing iTransformer Architecture")
    print("=" * 80)
    
    # 创建随机数据
    batch_size = 32
    seq_len = 20
    n_features = 60
    n_classes = 3
    
    X = torch.randn(batch_size, seq_len, n_features)
    
    # 创建模型
    model = iTransformer(
        input_dim=n_features,
        d_model=128,
        nhead=4,
        num_layers=3,
        seq_len=seq_len,
        output_dim=n_classes
    )
    
    # 前向传播
    output = model(X)
    
    print(f"\nInput shape:  {X.shape}")
    print(f"Output shape: {output.shape}")
    print(f"Expected:     [{batch_size}, {n_classes}]")
    
    assert output.shape == (batch_size, n_classes), "Output shape mismatch!"
    
    print("\n✅ iTransformer architecture test passed!")
    print("=" * 80)
