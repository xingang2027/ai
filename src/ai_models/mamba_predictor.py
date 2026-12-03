"""
轻量级状态空间模型 (SSM) 原型

基于 Mamba 的核心思想，但使用纯 PyTorch 实现
避免 CUDA 扩展编译问题

特性:
- 线性复杂度 O(n)
- 长序列处理能力
- 选择性状态更新
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import math


class SelectiveSSM(nn.Module):
    """
    选择性状态空间模型块
    
    核心思想:
    h_t = A * h_{t-1} + B * x_t
    y_t = C * h_t
    
    其中 A, B, C 是输入依赖的（选择性）
    """
    
    def __init__(self, d_model, d_state=16, expand=2):
        super().__init__()
        
        self.d_model = d_model
        self.d_state = d_state
        self.d_inner = int(expand * d_model)
        
        # 投影层
        self.in_proj = nn.Linear(d_model, self.d_inner * 2, bias=False)
        
        # 状态空间参数
        self.A_log = nn.Parameter(torch.randn(self.d_inner, d_state))
        self.D = nn.Parameter(torch.ones(self.d_inner))
        
        # 输出投影
        self.out_proj = nn.Linear(self.d_inner, d_model, bias=False)
        
        # 归一化
        self.norm = nn.LayerNorm(d_model)
        
        self._initialize_weights()
    
    def _initialize_weights(self):
        """初始化权重"""
        nn.init.xavier_uniform_(self.in_proj.weight)
        nn.init.xavier_uniform_(self.out_proj.weight)
    
    def forward(self, x):
        """
        Args:
            x: [batch, seq_len, d_model]
        
        Returns:
            output: [batch, seq_len, d_model]
        """
        batch, seq_len, d_model = x.shape
        
        # 残差连接
        residual = x
        x = self.norm(x)
        
        # 输入投影并分割
        x_proj = self.in_proj(x)  # [batch, seq_len, d_inner*2]
        x, gate = x_proj.chunk(2, dim=-1)  # 各 [batch, seq_len, d_inner]
        
        # SSM 核心计算
        ssm_output = self.ssm_step(x)  # [batch, seq_len, d_inner]
        
        # 门控机制
        gate = F.sigmoid(gate)
        output = gate * ssm_output
        
        # 输出投影 + 残差
        output = self.out_proj(output)
        output = output + residual
        
        return output
    
    def ssm_step(self, x):
        """
        状态空间模型步进
        
        简化版：使用矩阵乘法模拟递归
        """
        batch, seq_len, d_inner = x.shape
        
        # 计算 A 矩阵（从对数空间转换）
        A = -torch.exp(self.A_log)  # [d_inner, d_state]
        
        # 初始化隐藏状态
        h = torch.zeros(batch, d_inner, self.d_state, device=x.device)
        
        outputs = []
        
        for t in range(seq_len):
            x_t = x[:, t, :]  # [batch, d_inner]
            
            # 选择性 B 和 C（简化：使用线性投影）
            B_t = x_t.unsqueeze(-1).expand(-1, -1, self.d_state)  # [batch, d_inner, d_state]
            C_t = x_t.unsqueeze(-1).expand(-1, -1, self.d_state)
            
            # 状态更新: h_t = A * h_{t-1} + B * x_t
            h = A.unsqueeze(0) * h + B_t * x_t.unsqueeze(-1)
            
            # 输出: y_t = C * h_t
            y_t = (C_t * h).sum(dim=-1)  # [batch, d_inner]
            
            outputs.append(y_t)
        
        # 堆叠所有时间步
        output = torch.stack(outputs, dim=1)  # [batch, seq_len, d_inner]
        
        # Skip connection with D
        output = output + x * self.D.unsqueeze(0).unsqueeze(0)
        
        return output


class MambaBlock(nn.Module):
    """
    Mamba 块（多层 SSM）
    """
    
    def __init__(self, d_model, n_layer=4, d_state=16, expand=2, dropout=0.1):
        super().__init__()
        
        self.layers = nn.ModuleList([
            SelectiveSSM(d_model, d_state, expand)
            for _ in range(n_layer)
        ])
        
        self.dropout = nn.Dropout(dropout)
        self.final_norm = nn.LayerNorm(d_model)
    
    def forward(self, x):
        """
        Args:
            x: [batch, seq_len, d_model]
        
        Returns:
            output: [batch, seq_len, d_model]
        """
        for layer in self.layers:
            x = layer(x)
            x = self.dropout(x)
        
        x = self.final_norm(x)
        return x


class MambaPredictor(nn.Module):
    """
    Mamba 预测器（用于金融时序分类）
    
    架构:
    Input -> Embedding -> Mamba Blocks -> Pooling -> Classifier
    """
    
    def __init__(self, input_dim=72, d_model=256, n_layer=4, d_state=16, 
                 expand=2, dropout=0.2, seq_len=100, output_dim=2):
        super().__init__()
        
        self.input_dim = input_dim
        self.d_model = d_model
        self.seq_len = seq_len
        
        # 输入嵌入
        self.embedding = nn.Linear(input_dim, d_model)
        
        # Mamba 主干网络
        self.mamba = MambaBlock(
            d_model=d_model,
            n_layer=n_layer,
            d_state=d_state,
            expand=expand,
            dropout=dropout
        )
        
        # 池化层（取最后一步的输出）
        # 也可以使用注意力池化
        self.pooling = nn.AdaptiveAvgPool1d(1)
        
        # 分类头
        self.classifier = nn.Sequential(
            nn.Linear(d_model, d_model // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(d_model // 2, output_dim),
        )
        
        self._init_weights()
    
    def _init_weights(self):
        """初始化权重"""
        for module in self.modules():
            if isinstance(module, nn.Linear):
                nn.init.xavier_uniform_(module.weight)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
    
    def forward(self, x):
        """
        Args:
            x: [batch, seq_len, input_dim]
        
        Returns:
            logits: [batch, output_dim]
            hidden_states: [batch, seq_len, d_model] (for attention analysis)
        """
        # 嵌入
        x = self.embedding(x)  # [batch, seq_len, d_model]
        
        # Mamba 处理
        hidden_states = self.mamba(x)  # [batch, seq_len, d_model]
        
        # 池化（取平均）
        pooled = self.pooling(hidden_states.transpose(1, 2)).squeeze(-1)  
        # [batch, d_model]
        
        # 分类
        logits = self.classifier(pooled)  # [batch, output_dim]
        
        return logits, hidden_states


# ==================== 包装器（兼容现有接口）====================

class MambaWrapper:
    """
    Mamba 模型包装器，兼容现有预测器接口
    """
    
    def __init__(self, config=None):
        self.config = config or {
            'input_dim': 72,
            'd_model': 256,
            'n_layer': 4,
            'd_state': 16,
            'expand': 2,
            'dropout': 0.2,
            'seq_len': 100,
            'output_dim': 2,
            'learning_rate': 0.0003,
            'batch_size': 16,
        }
        
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = self._create_model()
        self.optimizer = None
        self.scheduler = None
    
    def _create_model(self):
        """创建模型"""
        model = MambaPredictor(
            input_dim=self.config['input_dim'],
            d_model=self.config['d_model'],
            n_layer=self.config['n_layer'],
            d_state=self.config['d_state'],
            expand=self.config['expand'],
            dropout=self.config['dropout'],
            seq_len=self.config['seq_len'],
            output_dim=self.config['output_dim'],
        )
        model.to(self.device)
        return model
    
    def train(self, X_train, y_train, X_val=None, y_val=None, epochs=50, patience=10):
        """
        训练模型
        
        Args:
            X_train: [n_samples, seq_len, input_dim]
            y_train: [n_samples]
            epochs: 训练轮数
            patience: 早停耐心值
        """
        # 验证特征维度
        actual_input_dim = X_train.shape[2]
        configured_input_dim = self.config.get('input_dim', 72)
        if actual_input_dim != configured_input_dim:
            logger.warning(
                f"⚠️ Mamba 特征维度不匹配！"
                f"实际输入={actual_input_dim}, 配置={configured_input_dim}"
            )
        
        # DataLoader
        train_dataset = torch.utils.data.TensorDataset(
            torch.FloatTensor(X_train),
            torch.LongTensor(y_train)
        )
        train_loader = torch.utils.data.DataLoader(
            train_dataset,
            batch_size=self.config['batch_size'],
            shuffle=True
        )
        
        # 优化器
        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.config['learning_rate'],
            weight_decay=1e-4
        )
        
        # 学习率调度器
        self.scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            self.optimizer,
            mode='max',
            factor=0.5,
            patience=5
        )
        
        # 损失函数
        criterion = nn.CrossEntropyLoss()
        
        best_val_acc = 0.0
        patience_counter = 0
        
        print(f"Training Mamba model for {epochs} epochs...")
        
        for epoch in range(epochs):
            self.model.train()
            train_loss = 0.0
            train_correct = 0
            train_total = 0
            
            for batch_X, batch_y in train_loader:
                batch_X = batch_X.to(self.device)
                batch_y = batch_y.to(self.device)
                
                logits, _ = self.model(batch_X)
                loss = criterion(logits, batch_y)
                
                self.optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                self.optimizer.step()
                
                train_loss += loss.item() * batch_X.size(0)
                _, predicted = torch.max(logits, 1)
                train_total += batch_y.size(0)
                train_correct += (predicted == batch_y).sum().item()
            
            avg_train_loss = train_loss / train_total
            train_acc = train_correct / train_total
            
            # 验证
            if X_val is not None and y_val is not None:
                val_acc = self.evaluate(X_val, y_val)
                self.scheduler.step(val_acc)
                
                if val_acc > best_val_acc:
                    best_val_acc = val_acc
                    patience_counter = 0
                    # 保存最佳模型
                    torch.save({
                        'model_state_dict': self.model.state_dict(),
                        'config': self.config,
                    }, 'models/mamba_prototype_best.pth')
                else:
                    patience_counter += 1
                
                if (epoch + 1) % 5 == 0:
                    print(f"  Epoch [{epoch+1}/{epochs}] "
                          f"Train Acc: {train_acc:.4f}, Val Acc: {val_acc:.4f}")
                
                # 早停
                if patience_counter >= patience:
                    print(f"  Early stopping at epoch {epoch+1}")
                    break
            else:
                if (epoch + 1) % 5 == 0:
                    print(f"  Epoch [{epoch+1}/{epochs}] Train Acc: {train_acc:.4f}")
        
        print(f"Training completed. Best Val Acc: {best_val_acc:.4f}")
    
    def evaluate(self, X, y):
        """评估模型"""
        self.model.eval()
        with torch.no_grad():
            X_tensor = torch.FloatTensor(X).to(self.device)
            logits, _ = self.model(X_tensor)
            _, predicted = torch.max(logits, 1)
            accuracy = (predicted.cpu() == y).float().mean().item()
        return accuracy
    
    def predict(self, X):
        """
        预测
        
        Returns:
            predictions: [n_samples]
            probabilities: [n_samples, output_dim]
        """
        self.model.eval()
        with torch.no_grad():
            X_tensor = torch.FloatTensor(X).to(self.device)
            logits, hidden_states = self.model(X_tensor)
            probabilities = torch.softmax(logits, dim=1)
            _, predictions = torch.max(logits, 1)
        
        return predictions.cpu().numpy(), probabilities.cpu().numpy()
    
    def load(self, model_path='models/mamba_prototype_best.pth'):
        """加载模型"""
        checkpoint = torch.load(model_path, map_location=self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.config = checkpoint.get('config', self.config)
        print(f"Mamba model loaded from {model_path}")


# ==================== 测试代码 ====================

if __name__ == "__main__":
    print("=" * 80)
    print("🧪 Testing Mamba Prototype")
    print("=" * 80)
    
    # 创建随机测试数据
    batch_size = 4
    seq_len = 100
    input_dim = 72
    
    X_test = torch.randn(batch_size, seq_len, input_dim)
    
    # 测试前向传播
    model = MambaPredictor(
        input_dim=input_dim,
        d_model=256,
        n_layer=4,
        d_state=16,
        seq_len=seq_len,
        output_dim=2,
    )
    
    print(f"\nModel Architecture:")
    print(f"  Input:  {X_test.shape}")
    
    logits, hidden = model(X_test)
    print(f"  Logits: {logits.shape}")
    print(f"  Hidden: {hidden.shape}")
    
    # 测试包装器
    print(f"\nTesting MambaWrapper...")
    wrapper = MambaWrapper(config={
        'input_dim': 72,
        'd_model': 128,  # 小模型用于快速测试
        'n_layer': 2,
        'd_state': 8,
        'expand': 2,
        'dropout': 0.2,
        'seq_len': 50,
        'output_dim': 2,
        'learning_rate': 0.0003,
        'batch_size': 8,
    })
    
    # 生成训练数据
    n_samples = 100
    X_train = np.random.randn(n_samples, 50, 72).astype(np.float32)
    y_train = np.random.randint(0, 2, n_samples)
    
    X_val = np.random.randn(20, 50, 72).astype(np.float32)
    y_val = np.random.randint(0, 2, 20)
    
    # 快速训练测试
    wrapper.train(X_train, y_train, X_val, y_val, epochs=10, patience=5)
    
    # 预测
    predictions, probabilities = wrapper.predict(X_val)
    print(f"\nPredictions: {predictions}")
    print(f"Probabilities shape: {probabilities.shape}")
    
    print("\n✅ Mamba prototype test completed!")
    print("=" * 80)
