"""
Multi-Scale CNN with Attention Fusion

核心思想:
1. 使用不同 kernel_size 的卷积核捕捉短期/中期/长期模式
2. 注意力机制自动加权融合三个尺度的特征
3. 无需额外数据，在现有 H1 数据上实现多尺度感知

优势:
- 实现简单（~150行代码）
- 无需额外数据源
- 计算高效（并行卷积）
- 可解释性强（可视化注意力权重）
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MultiScaleCNN(nn.Module):
    """
    多尺度CNN特征提取器
    
    架构:
    - Short-term: kernel_size=3 (看最近3根K线)
    - Mid-term:   kernel_size=7 (看最近7根K线)
    - Long-term:  kernel_size=15 (看最近15根K线)
    - Attention:  自动学习三个尺度的权重
    """
    
    def __init__(self, input_dim: int = 60, hidden_dim: int = 64, dropout: float = 0.1):
        super().__init__()
        
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        
        # 三个不同视野的卷积核
        self.conv_short = nn.Conv1d(input_dim, hidden_dim, kernel_size=3, padding=1)
        self.conv_mid   = nn.Conv1d(input_dim, hidden_dim, kernel_size=7, padding=3)
        self.conv_long  = nn.Conv1d(input_dim, hidden_dim, kernel_size=15, padding=7)
        
        # Batch Normalization
        self.bn_short = nn.BatchNorm1d(hidden_dim)
        self.bn_mid   = nn.BatchNorm1d(hidden_dim)
        self.bn_long  = nn.BatchNorm1d(hidden_dim)
        
        # Dropout
        self.dropout = nn.Dropout(dropout)
        
        # 注意力融合层：计算每个尺度的权重
        self.attn_fc = nn.Sequential(
            nn.Linear(hidden_dim * 3, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 3)
        )
        
        logger.info(f"✅ MultiScaleCNN initialized: input_dim={input_dim}, hidden_dim={hidden_dim}")
    
    def forward(self, x: torch.Tensor):
        """
        Args:
            x: Input tensor, shape [batch_size, seq_len, input_dim]
               例如: [32, 20, 60]
        
        Returns:
            fused_features: [batch_size, seq_len, hidden_dim]
            attention_weights: [batch_size, 3] - short/mid/long 权重
        """
        # 转置: [B, Time, Features] -> [B, Features, Time]
        x = x.permute(0, 2, 1)
        
        # 多尺度卷积分支
        f_short = self.dropout(F.relu(self.bn_short(self.conv_short(x))))  # [B, hidden_dim, Time]
        f_mid   = self.dropout(F.relu(self.bn_mid(self.conv_mid(x))))
        f_long  = self.dropout(F.relu(self.bn_long(self.conv_long(x))))
        
        # 全局平均池化获取尺度全局特征
        pool_short = torch.mean(f_short, dim=2)  # [B, hidden_dim]
        pool_mid   = torch.mean(f_mid, dim=2)
        pool_long  = torch.mean(f_long, dim=2)
        
        # 拼接并计算注意力权重
        combined = torch.cat([pool_short, pool_mid, pool_long], dim=1)  # [B, hidden_dim*3]
        attn_logits = self.attn_fc(combined)  # [B, 3]
        attn_weights = torch.softmax(attn_logits, dim=1)  # [B, 3]
        
        # 加权融合三个尺度的特征图
        # 扩展维度以进行广播乘法
        w_short = attn_weights[:, 0].unsqueeze(1).unsqueeze(2)  # [B, 1, 1]
        w_mid   = attn_weights[:, 1].unsqueeze(1).unsqueeze(2)
        w_long  = attn_weights[:, 2].unsqueeze(1).unsqueeze(2)
        
        fused = w_short * f_short + w_mid * f_mid + w_long * f_long  # [B, hidden_dim, Time]
        
        # 转回: [B, Time, hidden_dim]
        fused = fused.permute(0, 2, 1)
        
        return fused, attn_weights


class iTransformerWithMultiScale(nn.Module):
    """
    iTransformer + 多尺度CNN融合
    
    架构流程:
    1. MultiScaleCNN: 提取多尺度特征 → [B, Time, hidden_dim]
    2. iTransformer: 变量级自注意力 → [B, output_dim]
    
    优势:
    - CNN 捕捉局部时间模式
    - iTransformer 捕捉全局特征关联
    - 两者互补，提升表达能力
    """
    
    def __init__(self, 
                 input_dim: int = 60,
                 cnn_hidden_dim: int = 64,
                 d_model: int = 256,
                 nhead: int = 8,
                 num_layers: int = 4,
                 dim_feedforward: int = 512,
                 dropout: float = 0.15,
                 seq_len: int = 50,
                 output_dim: int = 3):
        super().__init__()
        
        # Step 1: 多尺度CNN特征提取
        self.multiscale_cnn = MultiScaleCNN(
            input_dim=input_dim,
            hidden_dim=cnn_hidden_dim,
            dropout=dropout
        )
        
        # Step 2: iTransformer (接收CNN输出)
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from ai_models.itransformer import iTransformer
        self.itransformer = iTransformer(
            input_dim=cnn_hidden_dim,  # CNN输出维度
            d_model=d_model,
            nhead=nhead,
            num_layers=num_layers,
            dim_feedforward=dim_feedforward,
            dropout=dropout,
            seq_len=seq_len,
            output_dim=output_dim
        )
        
        logger.info(f"✅ iTransformerWithMultiScale initialized: "
                   f"input_dim={input_dim}, cnn_hidden={cnn_hidden_dim}, "
                   f"d_model={d_model}, seq_len={seq_len}")
    
    def forward(self, x: torch.Tensor):
        """
        Args:
            x: Input tensor, shape [batch_size, seq_len, input_dim]
        
        Returns:
            output: [batch_size, output_dim]
            attention_weights: [batch_size, 3] - CNN多尺度权重
        """
        # Step 1: 多尺度特征融合
        cnn_features, attn_weights = self.multiscale_cnn(x)
        
        # Step 2: iTransformer 处理
        output = self.itransformer(cnn_features)
        
        return output, attn_weights


class MultiScaleWrapper:
    """
    多尺度模型包装器 - 提供与现有系统兼容的接口
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 初始化模型
        self.model = iTransformerWithMultiScale(
            input_dim=self.config.get('input_dim', 60),
            cnn_hidden_dim=self.config.get('cnn_hidden_dim', 64),
            d_model=self.config.get('d_model', 256),
            nhead=self.config.get('nhead', 8),
            num_layers=self.config.get('num_layers', 4),
            dim_feedforward=self.config.get('dim_feedforward', 512),
            dropout=self.config.get('dropout', 0.15),
            seq_len=self.config.get('seq_length', 50),
            output_dim=self.config.get('output_dim', 3)
        ).to(self.device)
        
        # 优化器
        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.config.get('learning_rate', 0.0005),
            weight_decay=1e-5
        )
        
        # 学习率调度器
        self.scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            self.optimizer,
            mode='min',
            factor=0.5,
            patience=5
        )
        
        # 损失函数
        self.criterion = nn.CrossEntropyLoss()
        
        logger.info(f"✅ MultiScaleWrapper initialized on {self.device}")
    
    def _validate_input_dim(self, actual_n_features: int):
        """验证输入特征维度与配置一致"""
        if actual_n_features != self.config.get('input_dim', 60):
            logger.warning(
                f"⚠️ MultiScaleCNN 特征维度不匹配！"
                f"实际输入={actual_n_features}, 配置={self.config.get('input_dim', 60)}"
            )
    
    def train(self, X_train, y_train, X_val=None, y_val=None, epochs=100):
        """训练模型"""
        # 验证特征维度
        self._validate_input_dim(X_train.shape[2])
        
        # 转换为Tensor
        X_train_tensor = torch.FloatTensor(X_train).to(self.device)
        y_train_tensor = torch.LongTensor(y_train).to(self.device)
        
        if X_val is not None and y_val is not None:
            X_val_tensor = torch.FloatTensor(X_val).to(self.device)
            y_val_tensor = torch.LongTensor(y_val).to(self.device)
        
        # DataLoader
        train_dataset = torch.utils.data.TensorDataset(X_train_tensor, y_train_tensor)
        train_loader = torch.utils.data.DataLoader(
            train_dataset,
            batch_size=self.config.get('batch_size', 16),
            shuffle=True
        )
        
        history = {'train_loss': [], 'train_acc': [], 'val_loss': [], 'val_acc': []}
        
        logger.info(f"🚀 Starting MultiScale training for {epochs} epochs...")
        
        for epoch in range(epochs):
            self.model.train()
            train_loss = 0.0
            train_correct = 0
            train_total = 0
            
            for batch_X, batch_y in train_loader:
                outputs, _ = self.model(batch_X)
                loss = self.criterion(outputs, batch_y)
                
                self.optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                self.optimizer.step()
                
                train_loss += loss.item() * batch_X.size(0)
                _, predicted = torch.max(outputs, 1)
                train_total += batch_y.size(0)
                train_correct += (predicted == batch_y).sum().item()
            
            avg_train_loss = train_loss / train_total
            train_acc = train_correct / train_total
            history['train_loss'].append(avg_train_loss)
            history['train_acc'].append(train_acc)
            
            # 验证
            val_loss = 0.0
            val_acc = 0.0
            if X_val is not None and y_val is not None:
                self.model.eval()
                with torch.no_grad():
                    val_outputs, _ = self.model(X_val_tensor)
                    val_loss = self.criterion(val_outputs, y_val_tensor).item()
                    _, val_predicted = torch.max(val_outputs, 1)
                    val_acc = (val_predicted == y_val_tensor).float().mean().item()
                
                history['val_loss'].append(val_loss)
                history['val_acc'].append(val_acc)
                self.scheduler.step(val_loss)
            
            if (epoch + 1) % 10 == 0 or epoch == 0:
                log_msg = f"Epoch [{epoch+1}/{epochs}] "
                log_msg += f"Train Loss: {avg_train_loss:.4f}, Train Acc: {train_acc:.4f}"
                if X_val is not None:
                    log_msg += f", Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.4f}"
                logger.info(log_msg)
        
        logger.info("✅ MultiScale training completed!")
        return history
    
    def evaluate(self, X_test, y_test):
        """评估模型"""
        self.model.eval()
        X_test_tensor = torch.FloatTensor(X_test).to(self.device)
        y_test_tensor = torch.LongTensor(y_test).to(self.device)
        
        with torch.no_grad():
            outputs, attn_weights = self.model(X_test_tensor)
            _, predicted = torch.max(outputs, 1)
            accuracy = (predicted == y_test_tensor).float().mean().item()
        
        logger.info(f"📊 Test Accuracy: {accuracy*100:.2f}%")
        
        # 打印平均注意力权重
        avg_attn = attn_weights.mean(dim=0).cpu().numpy()
        logger.info(f"🔍 Average Attention Weights: Short={avg_attn[0]:.3f}, "
                   f"Mid={avg_attn[1]:.3f}, Long={avg_attn[2]:.3f}")
        
        return accuracy
    
    def predict(self, X):
        """预测"""
        self.model.eval()
        X_tensor = torch.FloatTensor(X).to(self.device)
        
        with torch.no_grad():
            outputs, attn_weights = self.model(X_tensor)
            probabilities = F.softmax(outputs, dim=1)
            _, predicted = torch.max(outputs, 1)
        
        return predicted.cpu().numpy(), probabilities.cpu().numpy(), attn_weights.cpu().numpy()
    
    def save(self, path):
        """保存模型"""
        torch.save({
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'config': self.config,
        }, path)
        logger.info(f"💾 MultiScale model saved to {path}")
    
    def load(self, path):
        """加载模型"""
        checkpoint = torch.load(path, map_location=self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        self.config = checkpoint.get('config', self.config)
        logger.info(f"📂 MultiScale model loaded from {path}")


if __name__ == "__main__":
    # 测试代码
    print("=" * 80)
    print("Testing MultiScale CNN Architecture")
    print("=" * 80)
    
    # 创建随机数据
    batch_size = 32
    seq_len = 50
    input_dim = 60
    
    X = torch.randn(batch_size, seq_len, input_dim)
    
    # 测试 MultiScaleCNN
    print("\n--- Testing MultiScaleCNN ---")
    cnn = MultiScaleCNN(input_dim=input_dim, hidden_dim=64)
    fused, attn = cnn(X)
    
    print(f"Input shape:         {X.shape}")
    print(f"Fused features:      {fused.shape}")
    print(f"Attention weights:   {attn.shape}")
    print(f"Expected fused:      [{batch_size}, {seq_len}, 64]")
    print(f"Expected attn:       [{batch_size}, 3]")
    
    assert fused.shape == (batch_size, seq_len, 64), "Fused shape mismatch!"
    assert attn.shape == (batch_size, 3), "Attention shape mismatch!"
    
    # 测试完整模型
    print("\n--- Testing iTransformerWithMultiScale ---")
    model = iTransformerWithMultiScale(
        input_dim=input_dim,
        cnn_hidden_dim=64,
        d_model=256,
        nhead=8,
        num_layers=4,
        seq_len=seq_len,
        output_dim=3
    )
    
    output, attn = model(X)
    
    print(f"Input shape:         {X.shape}")
    print(f"Output shape:        {output.shape}")
    print(f"Attention weights:   {attn.shape}")
    print(f"Expected output:     [{batch_size}, 3]")
    
    assert output.shape == (batch_size, 3), "Output shape mismatch!"
    
    print("\n✅ MultiScale architecture test passed!")
    print("=" * 80)
