"""
强化学习仓位优化模块
使用 PPO (Proximal Policy Optimization) 算法进行动态仓位管理

功能:
- 状态空间设计
- 动作空间（连续仓位）
- 奖励函数设计
- PPO 训练和推理
"""

import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
from typing import Dict, List, Optional, Tuple
from collections import deque
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class ActorCritic(nn.Module):
    """Actor-Critic 网络"""
    
    def __init__(self, state_dim: int, action_dim: int = 1, hidden_dim: int = 64):
        super(ActorCritic, self).__init__()
        
        # Actor 网络（策略）
        self.actor = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, action_dim),
            nn.Tanh()  # 输出范围 [-1, 1]
        )
        
        # Critic 网络（价值）
        self.critic = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1)
        )
        
        # 动作对数标准差（用于探索）
        self.log_std = nn.Parameter(torch.zeros(action_dim))
    
    def forward(self, state: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        action_mean = self.actor(state)
        value = self.critic(state)
        return action_mean, value
    
    def get_action(self, state: torch.Tensor, deterministic: bool = False) -> Tuple[float, float]:
        """
        选择动作
        
        Args:
            state: 状态向量
            deterministic: 是否确定性选择
        
        Returns:
            (action_scalar, log_prob)
        """
        action_mean, _ = self.forward(state)
        
        if deterministic:
            # ✅ 确保返回标量
            action_value = float(action_mean.detach().cpu().numpy().item())
            return action_value, 0.0
        
        # 添加随机性
        std = torch.exp(self.log_std)
        dist = torch.distributions.Normal(action_mean, std)
        action = dist.sample()
        log_prob = float(dist.log_prob(action).sum().item())  # 转换为 Python float
        
        # ✅ 确保 action 是标量
        action_value = float(action.detach().cpu().numpy().item())
        
        return action_value, log_prob


class TradingEnv:
    """
    交易环境模拟器
    用于强化学习训练
    """
    
    def __init__(self, initial_balance: float = 10000.0, max_position: float = 0.5):
        self.initial_balance = initial_balance
        self.max_position = max_position
        
        self.reset()
    
    def reset(self) -> np.ndarray:
        """重置环境"""
        self.balance = self.initial_balance
        self.position = 0.0
        self.equity = self.initial_balance
        self.daily_pnl = 0.0
        self.drawdown = 0.0
        self.win_rate = 0.5
        self.avg_profit_ratio = 1.5
        self.market_volatility = 0.01
        
        return self._get_state()
    
    def _get_state(self) -> np.ndarray:
        """获取当前状态"""
        # 确保所有值都是标量
        state = [
            float(self.balance / self.initial_balance),  # 归一化余额
            float(self.equity / self.initial_balance),   # 归一化净值
            float(self.daily_pnl / self.initial_balance),  # 归一化日盈亏
            float(self.drawdown),                         # 回撤
            float(self.market_volatility),                # 波动率
            float(self.win_rate),                         # 胜率
            float(self.avg_profit_ratio)                  # 盈亏比
        ]
        return np.array(state, dtype=np.float32)
    
    def step(self, action: float, price_change: float) -> Tuple[np.ndarray, float, bool]:
        """
        执行一步
        
        Args:
            action: 仓位大小 [-1, 1]，映射到 [0, max_position]
            price_change: 价格变化百分比
        
        Returns:
            (next_state, reward, done)
        """
        # 将动作映射到实际仓位 [0, max_position]
        position_size = (action + 1) / 2 * self.max_position  # [0, max_position]
        
        # 计算盈亏
        pnl = position_size * price_change * 100  # 简化计算
        self.daily_pnl += pnl
        self.equity += pnl
        
        # 更新回撤
        peak = max(self.initial_balance, self.equity)
        self.drawdown = (peak - self.equity) / peak
        
        # 更新统计
        if abs(pnl) > 0.01:  # 有显著盈亏
            if pnl > 0:
                self.win_rate = 0.9 * self.win_rate + 0.1 * 1.0
                self.avg_profit_ratio = 0.9 * self.avg_profit_ratio + 0.1 * (abs(pnl) / 0.01)
            else:
                self.win_rate = 0.9 * self.win_rate + 0.1 * 0.0
                self.avg_profit_ratio = 0.9 * self.avg_profit_ratio + 0.1 * (0.01 / abs(pnl))
        
        # 模拟市场波动率变化
        self.market_volatility = min(0.1, max(0.001, self.market_volatility + np.random.randn() * 0.001))
        
        # 计算奖励
        reward = self._calculate_reward(pnl, position_size)
        
        # 终止条件
        done = self.drawdown > 0.2 or self.equity < self.initial_balance * 0.8
        
        next_state = self._get_state()
        
        return next_state, reward, done
    
    def _calculate_reward(self, pnl: float, position_size: float) -> float:
        """
        计算奖励（优化版）
        
        奖励 = 0.4*夏普比率 + 0.3*盈利因子 + 0.2*胜率 - 0.1*最大回撤
        """
        # 1. 基础盈亏归一化
        base_return = pnl / self.initial_balance
        
        # 2. 风险调整收益（夏普比率风格）
        sharpe_component = base_return / (self.market_volatility + 1e-8)
        
        # 3. 盈利因子组件（盈利/亏损比）
        if pnl > 0:
            profit_factor_component = abs(pnl) / (abs(pnl) + 1e-8)  # 盈利时接近 1
        else:
            profit_factor_component = -abs(pnl) / (abs(pnl) + 1e-8)  # 亏损时接近 -1
        
        # 4. 胜率组件（基于历史胜率）
        win_rate_component = (self.win_rate - 0.5) * 2.0  # 范围 [-1, 1]
        
        # 5. 回撤惩罚
        drawdown_penalty = self.drawdown * 1.5  # 降低权重
        
        # 6. 仓位合理性奖励（鼓励适中仓位）
        position_bonus = -abs(position_size - 0.02) * 0.3  # 目标仓位 0.02
        
        # 7. 综合奖励（加权求和）
        reward = (
            0.4 * sharpe_component +
            0.3 * profit_factor_component +
            0.2 * win_rate_component -
            0.1 * drawdown_penalty +
            0.1 * position_bonus
        )
        
        # 确保返回标量
        if isinstance(reward, np.ndarray):
            reward = float(reward.item()) if reward.size == 1 else float(np.mean(reward))
        
        return float(reward)


class PPOAgent:
    """
    PPO 强化学习 Agent
    """
    
    def __init__(self, state_dim: int = 7, action_dim: int = 1, config: Dict = None):
        self.config = config or {}
        
        # 超参数
        self.gamma = self.config.get('gamma', 0.99)  # 折扣因子
        self.epsilon = self.config.get('epsilon', 0.2)  # PPO clip 参数
        self.lr = self.config.get('lr', 3e-4)  # 学习率
        self.epochs = self.config.get('epochs', 10)  # PPO 更新轮数
        
        # 设备
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # Actor-Critic 网络
        self.policy = ActorCritic(state_dim, action_dim).to(self.device)
        self.old_policy = ActorCritic(state_dim, action_dim).to(self.device)
        
        # 优化器
        self.optimizer = optim.Adam(self.policy.parameters(), lr=self.lr)
        
        # 经验回放池
        self.memory = deque(maxlen=10000)
        
        logger.info(f"🧠 PPOAgent 初始化完成 (device={self.device})")
    
    def select_action(self, state: np.ndarray, deterministic: bool = False) -> Tuple[float, Dict]:
        """
        选择动作
        
        Args:
            state: 状态向量
            deterministic: 是否确定性选择
        
        Returns:
            (action_scalar, info)
        """
        with torch.no_grad():
            state_tensor = torch.FloatTensor(state).unsqueeze(0).to(self.device)
            action_value, log_prob_value = self.old_policy.get_action(state_tensor, deterministic)
        
        # ✅ get_action 已经返回标量，直接使用
        return float(action_value), {'log_prob': float(log_prob_value)}
    
    def store_transition(self, state: np.ndarray, action: float, reward: float, 
                        next_state: np.ndarray, done: bool, info: Dict):
        """存储转移"""
        # 确保所有数据都是标量或一维数组
        log_prob_value = info.get('log_prob', 0.0)
        if hasattr(log_prob_value, 'item'):
            log_prob_value = log_prob_value.item()  # Tensor -> Python scalar
        
        self.memory.append({
            'state': np.asarray(state).flatten(),
            'action': float(action) if not isinstance(action, (int, float)) else action,
            'reward': float(reward) if not isinstance(reward, (int, float)) else reward,
            'next_state': np.asarray(next_state).flatten(),
            'done': bool(done),
            'log_prob': float(log_prob_value)
        })
    
    def update(self, batch_size: int = 64) -> Dict:
        """
        更新策略
        
        Returns:
            训练统计信息
        """
        if len(self.memory) < batch_size:
            return {}
        
        # 采样 batch
        indices = np.random.choice(len(self.memory), batch_size, replace=False)
        batch = [self.memory[i] for i in indices]
        
        # 转换为 tensor
        states = torch.FloatTensor(np.array([t['state'] for t in batch])).to(self.device)
        actions = torch.FloatTensor(np.array([t['action'] for t in batch])).unsqueeze(1).to(self.device)
        rewards = torch.FloatTensor(np.array([t['reward'] for t in batch])).unsqueeze(1).to(self.device)
        next_states = torch.FloatTensor(np.array([t['next_state'] for t in batch])).to(self.device)
        dones = torch.FloatTensor(np.array([t['done'] for t in batch])).unsqueeze(1).to(self.device)
        old_log_probs = torch.FloatTensor(np.array([t['log_prob'] for t in batch])).unsqueeze(1).to(self.device)
        
        # 同步旧策略
        self.old_policy.load_state_dict(self.policy.state_dict())
        
        # 计算优势函数 (GAE) — 修正版
        with torch.no_grad():
            _, next_values_old = self.old_policy(next_states)
            _, values_old = self.old_policy(states)
            # 修复：使用 forward() 获取 value，而非 self.old_policy.critic(states)[1]（错误索引）
            td_target = rewards + self.gamma * next_values_old * (1 - dones)
            advantages = td_target - values_old
            advantages = advantages.detach()
        
        # 标准化优势（PPO 标准实践）
        advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)
        
        # PPO 更新
        total_loss = 0
        policy_loss_total = 0.0
        value_loss_total = 0.0
        for _ in range(self.epochs):
            # 计算新策略的动作概率
            action_means, values = self.policy(states)
            std = torch.exp(self.policy.log_std)
            dist = torch.distributions.Normal(action_means, std)
            new_log_probs = dist.log_prob(actions).sum(dim=1, keepdim=True)
            
            # 计算比率 r_t
            ratio = torch.exp(new_log_probs - old_log_probs)
            
            # PPO 损失
            surr1 = ratio * advantages
            surr2 = torch.clamp(ratio, 1 - self.epsilon, 1 + self.epsilon) * advantages
            policy_loss = -torch.min(surr1, surr2).mean()
            
            # 熵奖励（促进探索）
            entropy = dist.entropy().mean()
            entropy_bonus = 0.01 * entropy
            
            # 价值损失 — 使用一致的 TD target
            value_loss = 0.5 * nn.MSELoss()(values, td_target)
            
            # 总损失
            loss = policy_loss + value_loss - entropy_bonus
            
            # NaN 检测
            if torch.isnan(loss):
                logger.warning("⚠️ PPO loss is NaN! Skipping update.")
                continue
            
            # 反向传播
            self.optimizer.zero_grad()
            loss.backward()
            # 梯度裁剪
            torch.nn.utils.clip_grad_norm_(self.policy.actor.parameters(), max_norm=0.5)
            torch.nn.utils.clip_grad_norm_(self.policy.critic.parameters(), max_norm=0.5)
            self.optimizer.step()
            
            total_loss += loss.item()
            
            # 保存各组件损失用于统计
            cur_policy_loss = policy_loss.item()
            cur_value_loss = value_loss.item()
            if not (np.isnan(cur_policy_loss) or np.isnan(cur_value_loss)):
                policy_loss_total += cur_policy_loss
                value_loss_total += cur_value_loss
        
        # 清理旧记忆
        for idx in sorted(indices, reverse=True):
            del self.memory[idx]
        
        epoch_count = self.epochs
        
        return {
            'policy_loss': policy_loss_total / max(epoch_count, 1),
            'value_loss': value_loss_total / max(epoch_count, 1),
            'total_loss': total_loss / max(epoch_count, 1),
            'entropy_bonus': float(entropy_bonus.item()) if not isinstance(entropy_bonus, float) else entropy_bonus
        }
    
    def save(self, path: str):
        """保存模型"""
        torch.save({
            'policy_state_dict': self.policy.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'config': self.config
        }, path)
        logger.info(f"✅ PPO 模型已保存到 {path}")
    
    @classmethod
    def load(cls, path: str, device: str = 'auto') -> 'PPOAgent':
        """加载模型"""
        checkpoint = torch.load(path, map_location=device if device != 'auto' else None)
        
        agent = cls(config=checkpoint['config'])
        agent.policy.load_state_dict(checkpoint['policy_state_dict'])
        agent.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        agent.old_policy.load_state_dict(checkpoint['policy_state_dict'])
        
        logger.info(f"✅ PPO 模型已从 {path} 加载")
        return agent


class PositionOptimizer:
    """
    仓位优化器封装
    提供完整的训练和推理接口
    """
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        
        # 环境
        self.env = TradingEnv(
            initial_balance=self.config.get('initial_balance', 10000.0),
            max_position=self.config.get('max_position', 0.5)
        )
        
        # PPO Agent
        self.agent = PPOAgent(state_dim=7, config=self.config)
        
        logger.info("💼 PositionOptimizer 初始化完成")
    
    def train(self, num_episodes: int = 1000, steps_per_episode: int = 100) -> Dict:
        """
        训练强化学习模型
        
        Returns:
            训练统计
        """
        episode_rewards = []
        
        logger.info(f"开始训练 PPO，共 {num_episodes} 集...")
        
        for episode in range(num_episodes):
            state = self.env.reset()
            episode_reward = 0
            
            for step in range(steps_per_episode):
                # 选择动作
                action, info = self.agent.select_action(state)
                
                # 执行动作（模拟随机价格变化）
                price_change = np.random.randn() * self.env.market_volatility
                next_state, reward, done = self.env.step(action, price_change)
                
                # 存储转移
                self.agent.store_transition(state, action, float(reward), next_state, done, info)
                
                state = next_state
                episode_reward += float(reward)
                
                if done:
                    break
            
            # 定期更新
            if len(self.agent.memory) >= 64:
                stats = self.agent.update(batch_size=64)
            
            episode_rewards.append(episode_reward)
            
            if (episode + 1) % 100 == 0:
                avg_reward = np.mean(episode_rewards[-100:])
                logger.info(f"Episode [{episode+1}/{num_episodes}] Avg Reward: {avg_reward:.4f}")
        
        logger.info("✅ PPO 训练完成!")
        
        return {
            'total_episodes': num_episodes,
            'avg_reward': np.mean(episode_rewards),
            'final_100_avg': np.mean(episode_rewards[-100:])
        }
    
    def optimize_position(self, account_info: Dict, market_info: Dict) -> Dict:
        """
        优化仓位
        
        Args:
            account_info: 账户信息
            market_info: 市场信息
        
        Returns:
            {
                'position_size': float,
                'confidence': float,
                'reasoning': str
            }
        """
        # 构建状态向量
        state = np.array([
            account_info.get('balance', 10000) / 10000,
            account_info.get('equity', 10000) / 10000,
            account_info.get('daily_pnl', 0) / 10000,
            account_info.get('drawdown', 0),
            market_info.get('volatility', 0.01),
            account_info.get('win_rate', 0.5),
            account_info.get('profit_ratio', 1.5)
        ], dtype=np.float32)
        
        # 选择动作
        action, _ = self.agent.select_action(state, deterministic=True)
        
        # 映射到实际仓位
        position_size = (action + 1) / 2 * self.env.max_position
        
        # 置信度（基于历史表现）
        confidence = min(1.0, max(0.0, 0.5 + action * 0.3))
        
        result = {
            'position_size': round(position_size, 2),
            'confidence': round(confidence, 2),
            'reasoning': f"PPO 优化建议仓位：{position_size:.2f}手 (action={action:.3f})"
        }
        
        return result


# 使用示例
if __name__ == "__main__":
    print("强化学习仓位优化模块")
    print("请参考文档进行使用")
