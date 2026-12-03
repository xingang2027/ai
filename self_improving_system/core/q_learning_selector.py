"""
🎮 Q-Learning Strategy Selector - Q学习策略选择器

使用强化学习Q-learning算法智能选择策略：
- 状态：市场体制（trending_up, ranging等）
- 动作：选择哪个策略
- 奖励：策略的盈亏表现
- 在线学习：实时更新Q表
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
from collections import defaultdict
from loguru import logger


class QLearningStrategySelector:
    """Q学习策略选择器"""
    
    def __init__(
        self,
        strategies: List[str],
        learning_rate: float = 0.1,
        discount_factor: float = 0.9,
        epsilon: float = 0.1
    ):
        """
        初始化Q学习选择器
        
        Args:
            strategies: 可用策略ID列表
            learning_rate: 学习率α
            discount_factor: 折扣因子γ
            epsilon: ε-greedy探索率
        """
        self.strategies = strategies
        self.learning_rate = learning_rate
        self.discount_factor = discount_factor
        self.epsilon = epsilon
        
        # Q表: Q[state][action] -> value
        self.q_table: Dict[str, Dict[str, float]] = defaultdict(
            lambda: defaultdict(float)
        )
        
        # 统计信息
        self.state_action_counts: Dict[str, Dict[str, int]] = defaultdict(
            lambda: defaultdict(int)
        )
        self.total_episodes = 0
        
        # ✅ 新增：奖励追踪
        self.rewards_history: list = []  # 所有奖励的历史记录
        self.recent_rewards: list = []   # 最近100个奖励（用于计算平均值）
        
        logger.info(
            f"✅ QLearningStrategySelector初始化完成\n"
            f"   策略数量: {len(strategies)}\n"
            f"   学习率: {learning_rate}, 折扣因子: {discount_factor}, ε: {epsilon}"
        )
    
    def select_action(self, state: str) -> str:
        """
        选择动作（策略）- ε-greedy策略
        
        Args:
            state: 当前状态（市场体制）
            
        Returns:
            选择的策略ID
        """
        # ε-greedy: 以ε概率随机探索，以(1-ε)概率利用
        if np.random.random() < self.epsilon:
            # 探索：随机选择
            action = np.random.choice(self.strategies)
            logger.debug(f"🎲 探索模式: 随机选择 {action}")
        else:
            # 利用：选择Q值最大的动作
            q_values = self.q_table[state]
            
            if not q_values:
                # 如果该状态没有Q值，随机选择
                action = np.random.choice(self.strategies)
            else:
                # 选择Q值最大的策略
                max_q = max(q_values.values())
                # 如果有多个相同最大值，随机选择一个
                best_actions = [a for a, q in q_values.items() if abs(q - max_q) < 1e-9]
                action = np.random.choice(best_actions)
                logger.debug(f"🎯 利用模式: 选择 {action} (Q={max_q:.3f})")
        
        return action
    
    def update_q_value(
        self,
        state: str,
        action: str,
        reward: float,
        next_state: str
    ):
        """
        更新Q值
        
        Q(s,a) ← Q(s,a) + α[r + γ·max_a' Q(s',a') - Q(s,a)]
        
        Args:
            state: 当前状态
            action: 采取的动作（策略ID）
            reward: 获得的奖励（盈亏）
            next_state: 下一个状态
        """
        # 当前Q值
        current_q = self.q_table[state][action]
        
        # 下一个状态的最大Q值
        if self.q_table[next_state]:
            max_next_q = max(self.q_table[next_state].values())
        else:
            max_next_q = 0.0
        
        # Q-learning更新公式
        new_q = current_q + self.learning_rate * (
            reward + self.discount_factor * max_next_q - current_q
        )
        
        self.q_table[state][action] = new_q
        self.state_action_counts[state][action] += 1
        
        # ✅ 记录奖励历史
        self.rewards_history.append(reward)
        self.recent_rewards.append(reward)
        
        # 保持recent_rewards最近100个
        if len(self.recent_rewards) > 100:
            self.recent_rewards.pop(0)
        
        logger.debug(
            f"📊 Q值更新: {state} → {action}\n"
            f"   旧Q: {current_q:.3f}, 新Q: {new_q:.3f}, 奖励: {reward:.2f}"
        )
    
    def get_best_strategy(self, state: str) -> str:
        """
        获取指定状态下的最优策略（纯利用，无探索）
        
        Args:
            state: 市场状态
            
        Returns:
            最优策略ID
        """
        q_values = self.q_table[state]
        
        if not q_values:
            # 如果没有学习数据，返回第一个策略
            return self.strategies[0] if self.strategies else None
        
        max_q = max(q_values.values())
        best_actions = [a for a, q in q_values.items() if q == max_q]
        
        return np.random.choice(best_actions)
    
    def get_q_values(self, state: str) -> Dict[str, float]:
        """
        获取指定状态下所有策略的Q值
        
        Args:
            state: 市场状态
            
        Returns:
            字典 {strategy_id: q_value}
        """
        return dict(self.q_table[state])
    
    def get_learning_stats(self) -> Dict:
        """获取学习统计信息"""
        total_updates = sum(
            sum(counts.values()) 
            for counts in self.state_action_counts.values()
        )
        
        # ✅ 计算平均奖励
        avg_reward = 0.0
        if self.recent_rewards:
            avg_reward = sum(self.recent_rewards) / len(self.recent_rewards)
        
        return {
            'total_episodes': self.total_episodes,
            'total_updates': total_updates,
            'states_explored': len(self.q_table),
            'epsilon': self.epsilon,
            'learning_rate': self.learning_rate,
            'discount_factor': self.discount_factor,
            'avg_reward': avg_reward,  # ✅ 新增
            'recent_rewards_count': len(self.recent_rewards)  # ✅ 新增
        }
    
    def decay_epsilon(self, decay_rate: float = 0.995, min_epsilon: float = 0.01):
        """
        衰减ε值（减少探索，增加利用）
        
        Args:
            decay_rate: 衰减率
            min_epsilon: 最小ε值
        """
        self.epsilon = max(min_epsilon, self.epsilon * decay_rate)
        self.total_episodes += 1
        
        logger.debug(f"📉 ε衰减: {self.epsilon:.4f} (Episode {self.total_episodes})")
    
    def save_q_table(self, filepath: str):
        """保存Q表到文件"""
        import json
        
        # 转换为可序列化的格式
        q_table_serializable = {
            state: dict(actions) 
            for state, actions in self.q_table.items()
        }
        
        data = {
            'q_table': q_table_serializable,
            'strategies': self.strategies,
            'hyperparameters': {
                'learning_rate': self.learning_rate,
                'discount_factor': self.discount_factor,
                'epsilon': self.epsilon
            },
            'stats': self.get_learning_stats()
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"💾 Q表已保存到: {filepath}")
    
    def load_q_table(self, filepath: str):
        """从文件加载Q表"""
        import json
        
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 恢复Q表
        self.q_table = defaultdict(
            lambda: defaultdict(float),
            {
                state: defaultdict(float, actions)
                for state, actions in data['q_table'].items()
            }
        )
        
        # 恢复超参数
        hyperparams = data.get('hyperparameters', {})
        self.learning_rate = hyperparams.get('learning_rate', self.learning_rate)
        self.discount_factor = hyperparams.get('discount_factor', self.discount_factor)
        self.epsilon = hyperparams.get('epsilon', self.epsilon)
        
        logger.info(f"📂 Q表已从 {filepath} 加载")
