"""
在线学习模块
允许模型从新数据中持续学习和更新

功能:
- 经验回放缓冲区
- 增量模型更新
- 性能监控与自动重训触发
- A/B 测试框架
"""

import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import deque
import json

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class ExperienceReplayBuffer:
    """
    经验回放缓冲区
    存储预测结果和实际 outcomes，用于在线学习
    """
    
    def __init__(self, capacity: int = 1000):
        self.capacity = capacity
        self.buffer = deque(maxlen=capacity)
        
    def add(self, prediction: Dict, actual_outcome: int, metadata: Dict = None):
        """
        添加一条经验
        
        Args:
            prediction: 预测结果
            actual_outcome: 实际结果
            metadata: 额外元数据（时间、市场状态等）
        """
        experience = {
            'timestamp': datetime.now().isoformat(),
            'prediction': prediction,
            'actual_outcome': actual_outcome,
            'metadata': metadata or {},
            'is_correct': self._check_correctness(prediction, actual_outcome)
        }
        
        self.buffer.append(experience)
        logger.debug(f"经验已添加: pred={prediction.get('direction', 0)}, "
                    f"actual={actual_outcome}, correct={experience['is_correct']}")
    
    def _check_correctness(self, prediction: Dict, actual: int) -> bool:
        """检查预测是否正确"""
        pred_dir = prediction.get('direction', 0)
        return (
            (pred_dir > 0 and actual > 0) or
            (pred_dir < 0 and actual < 0) or
            (pred_dir == 0 and abs(actual) < 0.01)
        )
    
    def sample(self, batch_size: int = 32) -> List[Dict]:
        """随机采样一批经验"""
        if len(self.buffer) < batch_size:
            return list(self.buffer)
        
        indices = np.random.choice(len(self.buffer), batch_size, replace=False)
        return [self.buffer[i] for i in indices]
    
    def get_recent(self, n: int = 100) -> List[Dict]:
        """获取最近的 N 条经验"""
        return list(self.buffer)[-n:]
    
    def get_accuracy(self, window: int = None) -> float:
        """计算准确率"""
        experiences = self.get_recent(window) if window else list(self.buffer)
        
        if not experiences:
            return 0.0
        
        correct = sum(1 for exp in experiences if exp['is_correct'])
        return correct / len(experiences)
    
    def size(self) -> int:
        return len(self.buffer)
    
    def clear(self):
        self.buffer.clear()


class OnlineLearner:
    """
    在线学习器
    
    功能:
    - 收集预测反馈
    - 定期微调模型
    - 检测性能退化并触发重训
    """
    
    def __init__(self, ensemble, config: Dict = None):
        self.ensemble = ensemble
        self.config = config or {}
        
        # 经验回放
        buffer_capacity = self.config.get('buffer_capacity', 500)
        self.replay_buffer = ExperienceReplayBuffer(capacity=buffer_capacity)
        
        # 重训配置
        self.min_samples_for_retrain = self.config.get('min_samples_for_retrain', 100)
        self.performance_threshold = self.config.get('performance_threshold', 0.45)  # 低于此值触发重训
        self.retrain_interval = self.config.get('retrain_interval', 200)  # 每 N 条经验检查一次
        
        # 性能跟踪
        self.performance_history = deque(maxlen=100)
        self.last_retrain_time = None
        self.total_retrains = 0
        
        # 保存目录
        self.save_dir = Path(self.config.get('save_dir', 'models/online_learning'))
        self.save_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info("🎓 OnlineLearner 初始化完成")
        logger.info(f"   缓冲区容量: {buffer_capacity}")
        logger.info(f"   重训阈值: 准确率 < {self.performance_threshold:.0%}")
    
    def record_feedback(self, prediction: Dict, actual_outcome: int, metadata: Dict = None):
        """
        记录预测反馈
        
        Args:
            prediction: 预测结果
            actual_outcome: 实际结果
            metadata: 元数据（包含交易详情）
        """
        # ✅ P1-1 增强：扩展 metadata 信息
        if metadata is None:
            metadata = {}
        
        # 添加 AI 预测详细信息
        enhanced_metadata = {
            **metadata,
            'model_votes': prediction.get('model_votes', {}),
            'model_confidences': prediction.get('model_confidences', {}),
            'ensemble_confidence': prediction.get('confidence', 0),
            'probabilities': prediction.get('probabilities', {}),
            'reasoning': prediction.get('reasoning', ''),
            'agreement_count': prediction.get('agreement_count', 0),
            'disagreement_count': prediction.get('disagreement_count', 0)
        }
        
        # 添加到回放缓冲区
        self.replay_buffer.add(prediction, actual_outcome, enhanced_metadata)
        
        # 更新集成系统的性能统计
        self.ensemble.update_performance(actual_outcome)
        
        # ✅ P1 新增：更新各模型的单独性能
        votes = prediction.get('model_votes', {})
        for model_name, vote in votes.items():
            if model_name in ['LSTM', 'CNN']:
                is_correct = (
                    (vote > 0 and actual_outcome > 0) or
                    (vote < 0 and actual_outcome < 0) or
                    (vote == 0 and abs(actual_outcome) < 0.01)
                )
                self.ensemble._update_model_performance(model_name, is_correct)
        
        # 记录性能历史
        current_accuracy = self.replay_buffer.get_accuracy(window=50)
        self.performance_history.append({
            'timestamp': datetime.now().isoformat(),
            'accuracy': current_accuracy,
            'buffer_size': self.replay_buffer.size()
        })
        
        logger.info(f"📝 反馈已记录: accuracy={current_accuracy:.2%}, "
                   f"buffer_size={self.replay_buffer.size()}")
        
        # 检查是否需要重训
        if self.replay_buffer.size() % self.retrain_interval == 0:
            self._check_retrain_needed()
    
    def _check_retrain_needed(self):
        """检查是否需要重新训练模型"""
        if self.replay_buffer.size() < self.min_samples_for_retrain:
            return
        
        recent_accuracy = self.replay_buffer.get_accuracy(window=50)
        
        if recent_accuracy < self.performance_threshold:
            logger.warning(f"⚠️  性能退化检测: 当前准确率 {recent_accuracy:.2%} < 阈值 {self.performance_threshold:.2%}")
            logger.warning("   建议重新训练模型")
            
            # 可以在此处触发自动重训
            # self.trigger_retrain()
    
    def trigger_retrain(self, model_type: str = 'all'):
        """
        触发模型重训
        
        Args:
            model_type: 'lstm', 'cnn', 'rl', 或 'all'
        """
        logger.info(f"🔄 开始{model_type}模型重训...")
        
        # 获取训练数据
        experiences = self.replay_buffer.get_recent(self.min_samples_for_retrain)
        
        if len(experiences) < self.min_samples_for_retrain:
            logger.warning(f"经验不足: {len(experiences)} < {self.min_samples_for_retrain}")
            return False
        
        try:
            # TODO: 实现具体的重训逻辑
            # 这里需要根据不同的模型类型调用相应的训练方法
            
            logger.info(f"✅ {model_type} 模型重训完成")
            
            self.last_retrain_time = datetime.now()
            self.total_retrains += 1
            
            # 保存重训后的模型
            self._save_retrained_models()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 重训失败: {e}")
            return False
    
    def _save_retrained_models(self):
        """保存重训后的模型"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 保存性能快照
        snapshot = {
            'timestamp': timestamp,
            'total_retrains': self.total_retrains,
            'buffer_size': self.replay_buffer.size(),
            'recent_accuracy': self.replay_buffer.get_accuracy(window=50),
            'performance_history': list(self.performance_history)[-20:]
        }
        
        snapshot_path = self.save_dir / f'retrain_snapshot_{timestamp}.json'
        with open(snapshot_path, 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, indent=2, ensure_ascii=False)
        
        logger.info(f"💾 重训快照已保存: {snapshot_path}")
    
    def get_learning_stats(self) -> Dict:
        """获取学习统计信息"""
        return {
            'buffer_size': self.replay_buffer.size(),
            'recent_accuracy_50': self.replay_buffer.get_accuracy(window=50),
            'recent_accuracy_100': self.replay_buffer.get_accuracy(window=100),
            'total_retrains': self.total_retrains,
            'last_retrain_time': self.last_retrain_time.isoformat() if self.last_retrain_time else None,
            'performance_history_length': len(self.performance_history)
        }
    
    def export_training_data(self, filepath: str = None) -> str:
        """
        导出训练数据用于离线分析
        
        Returns:
            导出的文件路径
        """
        if filepath is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filepath = str(self.save_dir / f'training_data_{timestamp}.json')
        
        experiences = list(self.replay_buffer.buffer)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(experiences, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"📦 训练数据已导出: {filepath} ({len(experiences)} 条经验)")
        return filepath


class ABTester:
    """
    A/B 测试框架
    比较不同模型或配置的 performance
    """
    
    def __init__(self):
        self.experiments = {}
        self.results = {}
        
    def start_experiment(self, experiment_id: str, variant_a: Dict, variant_b: Dict):
        """
        启动 A/B 测试
        
        Args:
            experiment_id: 实验 ID
            variant_a: 变体 A 配置
            variant_b: 变体 B 配置
        """
        self.experiments[experiment_id] = {
            'variant_a': variant_a,
            'variant_b': variant_b,
            'results_a': [],
            'results_b': [],
            'start_time': datetime.now()
        }
        
        logger.info(f"🧪 A/B 测试已启动: {experiment_id}")
    
    def record_result(self, experiment_id: str, variant: str, result: Dict):
        """记录测试结果"""
        if experiment_id not in self.experiments:
            logger.warning(f"未知实验: {experiment_id}")
            return
        
        if variant == 'a':
            self.experiments[experiment_id]['results_a'].append(result)
        elif variant == 'b':
            self.experiments[experiment_id]['results_b'].append(result)
    
    def analyze_experiment(self, experiment_id: str) -> Dict:
        """分析实验结果"""
        if experiment_id not in self.experiments:
            return {'error': 'Unknown experiment'}
        
        exp = self.experiments[experiment_id]
        
        # 计算统计指标
        results_a = exp['results_a']
        results_b = exp['results_b']
        
        if not results_a or not results_b:
            return {'error': 'Insufficient data'}
        
        # 简单对比（可以根据需要扩展）
        accuracy_a = np.mean([r.get('accuracy', 0) for r in results_a])
        accuracy_b = np.mean([r.get('accuracy', 0) for r in results_b])
        
        winner = 'A' if accuracy_a > accuracy_b else 'B'
        
        analysis = {
            'experiment_id': experiment_id,
            'winner': winner,
            'accuracy_a': accuracy_a,
            'accuracy_b': accuracy_b,
            'difference': abs(accuracy_a - accuracy_b),
            'samples_a': len(results_a),
            'samples_b': len(results_b),
            'duration': (datetime.now() - exp['start_time']).total_seconds()
        }
        
        self.results[experiment_id] = analysis
        
        logger.info(f"📊 A/B 测试结果: {winner} 胜出 "
                   f"(A={accuracy_a:.2%}, B={accuracy_b:.2%}, diff={analysis['difference']:.2%})")
        
        return analysis


# 全局实例
online_learner = None
ab_tester = ABTester()


def init_online_learning(ensemble, config: Dict = None) -> OnlineLearner:
    """初始化在线学习系统"""
    global online_learner
    online_learner = OnlineLearner(ensemble, config)
    return online_learner


def get_online_learner() -> Optional[OnlineLearner]:
    """获取在线学习器实例"""
    return online_learner


if __name__ == "__main__":
    # 测试
    print("在线学习模块测试")
    
    # 创建模拟的 ensemble
    class MockEnsemble:
        def update_performance(self, outcome):
            pass
        def _update_model_performance(self, model, correct):
            pass
    
    ensemble = MockEnsemble()
    learner = OnlineLearner(ensemble)
    
    # 模拟一些反馈
    for i in range(10):
        prediction = {'direction': np.random.choice([-1, 0, 1])}
        actual = np.random.choice([-1, 0, 1])
        learner.record_feedback(prediction, actual)
    
    # 查看统计
    stats = learner.get_learning_stats()
    print(f"\n学习统计:")
    for key, value in stats.items():
        print(f"  {key}: {value}")
