"""
Multi-Scale Mamba Encoder (MSME)

融合策略:
1. Multi-Scale Feature Extractor: 使用并行卷积核 (3, 7, 15) 捕捉短中长期局部模式
2. Mamba Block: 处理多尺度特征拼接后的长序列依赖
3. 宏观因子注入: 在融合层将宏观语义/数值特征与微观时序特征结合
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
from src.ai_models.mamba_predictor import SelectiveSSM


class MultiScaleFeatureExtractor(nn.Module):
    """
    多尺度特征提取器
    通过不同尺寸的卷积核同时捕捉短期波动和长期趋势
    """
    def __init__(self, input_dim, hidden_dim, kernel_sizes=[3, 7, 15]):
        super().__init__()
        self.convs = nn.ModuleList([
            nn.Sequential(
                nn.Conv1d(input_dim, hidden_dim, kernel_size=k, padding=k//2),
                nn.BatchNorm1d(hidden_dim),
                nn.GELU()
            ) for k in kernel_sizes
        ])
        # 投影层，确保拼接后的维度一致
        self.proj = nn.Linear(len(kernel_sizes) * hidden_dim, hidden_dim)
        
    def forward(self, x):
        # x: [batch, seq_len, input_dim] -> [batch, input_dim, seq_len] for Conv1d
        x_t = x.transpose(1, 2)
        
        # 并行多尺度卷积
        features = [conv(x_t).transpose(1, 2) for conv in self.convs]
        
        # 拼接多尺度特征: [batch, seq_len, hidden_dim * num_scales]
        multi_scale_feat = torch.cat(features, dim=-1)
        
        # 降维/融合
        output = self.proj(multi_scale_feat)
        return output


class MultiScaleMambaEncoder(nn.Module):
    """
    升级版微观股票编码器
    架构: Input -> Multi-Scale Extractor -> Mamba Blocks -> Output
    """
    def __init__(self, input_dim, d_model, n_layer=4, d_state=16, expand=2, dropout=0.1):
        super().__init__()
        
        # 1. 多尺度特征提取 (注意：这里 input_dim 应该是技术指标的维度，如 60)
        self.ms_extractor = MultiScaleFeatureExtractor(input_dim, d_model)
        
        # 2. Mamba 主干网络
        self.mamba_layers = nn.ModuleList([
            SelectiveSSM(d_model, d_state, expand)
            for _ in range(n_layer)
        ])
        
        self.dropout = nn.Dropout(dropout)
        self.norm = nn.LayerNorm(d_model)
        
    def forward(self, x):
        # x: [batch, seq_len, input_dim]
        
        # Step 1: 多尺度特征提取
        x = self.ms_extractor(x)
        
        # Step 2: Mamba 深度时序建模
        for layer in self.mamba_layers:
            x = layer(x)
            x = self.dropout(x)
            
        x = self.norm(x)
        return x


class MacroIndexAnalyzer(nn.Module):
    """
    宏观指数分析器
    处理 12 个宏观因子，将其转化为高维语义表征
    """
    def __init__(self, macro_dim=12, d_model=256):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(macro_dim, 64),
            nn.GELU(),
            nn.Linear(64, 128),
            nn.GELU(),
            nn.Linear(128, d_model)
        )
        
    def forward(self, macro_x):
        # macro_x: [batch, macro_dim]
        return self.net(macro_x)


class MambaMacroFusionModel(nn.Module):
    """
    MambaLLM + Multi-Scale Macro 融合模型
    
    最终预测输出
    """
    def __init__(self, tech_input_dim=72, macro_dim=12, d_model=256, n_layer=4, output_dim=2):
        super().__init__()
        
        # 微观编码器 (MSME)
        self.micro_encoder = MultiScaleMambaEncoder(
            input_dim=tech_input_dim, 
            d_model=d_model, 
            n_layer=n_layer
        )
        
        # 宏观分析器
        self.macro_analyzer = MacroIndexAnalyzer(macro_dim, d_model)
        
        # 融合层
        self.fusion_mlp = nn.Sequential(
            nn.Linear(d_model * 2, d_model),
            nn.GELU(),
            nn.Dropout(0.2),
            nn.Linear(d_model, output_dim)
        )
        
    def forward(self, tech_x, macro_x):
        """
        Args:
            tech_x: [batch, seq_len, tech_input_dim] - 技术指标序列
            macro_x: [batch, macro_dim] - 宏观因子
        
        Returns:
            logits: [batch, output_dim]
        """
        # 1. 微观时序表征
        micro_repr = self.micro_encoder(tech_x)  # [batch, seq_len, d_model]
        # 取最后一步作为当前时刻的微观状态
        micro_repr = micro_repr[:, -1, :]        # [batch, d_model]
        
        # 2. 宏观语义表征
        macro_repr = self.macro_analyzer(macro_x) # [batch, d_model]
        
        # 3. 融合与预测
        combined = torch.cat([micro_repr, macro_repr], dim=-1)
        logits = self.fusion_mlp(combined)
        
        return logits


# ==================== 包装器（兼容现有接口）====================

class MambaMacroWrapper:
    """
    融合模型包装器，用于训练和实盘调用
    """
    def __init__(self, config=None):
        self.config = config or {
            'tech_input_dim': 72,
            'macro_dim': 12,
            'd_model': 256,
            'n_layer': 4,
            'output_dim': 2,
            'learning_rate': 0.0003,
            'batch_size': 16,
        }
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = self._create_model()
    
    def _create_model(self):
        model = MambaMacroFusionModel(
            tech_input_dim=self.config['tech_input_dim'],
            macro_dim=self.config['macro_dim'],
            d_model=self.config['d_model'],
            n_layer=self.config['n_layer'],
            output_dim=self.config['output_dim']
        )
        model.to(self.device)
        return model
    
    def train(self, X_tech_train, X_macro_train, y_train, epochs=50):
        """
        训练融合模型
        X_tech: [n, seq_len, 72]
        X_macro: [n, 12]
        """
        print(f"Starting training for {epochs} epochs...")
        self.model.train()
        optimizer = torch.optim.AdamW(self.model.parameters(), lr=self.config['learning_rate'])
        criterion = nn.CrossEntropyLoss()
        
        # 简化训练循环示例
        train_dataset = torch.utils.data.TensorDataset(
            torch.FloatTensor(X_tech_train),
            torch.FloatTensor(X_macro_train),
            torch.LongTensor(y_train)
        )
        loader = torch.utils.data.DataLoader(train_dataset, batch_size=self.config['batch_size'], shuffle=True)
        
        for epoch in range(epochs):
            total_loss = 0
            correct = 0
            total = 0
            for batch_tech, batch_macro, batch_y in loader:
                batch_tech = batch_tech.to(self.device)
                batch_macro = batch_macro.to(self.device)
                batch_y = batch_y.to(self.device)
                
                logits = self.model(batch_tech, batch_macro)
                loss = criterion(logits, batch_y)
                
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
                
                _, predicted = torch.max(logits, 1)
                total += batch_y.size(0)
                correct += (predicted == batch_y).sum().item()
            
            acc = correct / total
            if (epoch + 1) % 5 == 0:
                print(f"  Epoch [{epoch+1}/{epochs}] Loss: {total_loss/len(loader):.4f}, Acc: {acc:.4f}")

    def predict(self, X_tech, X_macro):
        self.model.eval()
        with torch.no_grad():
            t_tech = torch.FloatTensor(X_tech).to(self.device)
            t_macro = torch.FloatTensor(X_macro).to(self.device)
            logits = self.model(t_tech, t_macro)
            probs = torch.softmax(logits, dim=1)
            preds = torch.argmax(logits, dim=1)
        return preds.cpu().numpy(), probs.cpu().numpy()
