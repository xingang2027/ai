"""
模型性能监控模块
实时监控和记录各模型的性能指标
"""

import json
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import deque

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class ModelPerformanceMonitor:
    """
    模型性能监控器
    
    功能:
    - 实时跟踪预测准确率
    - 记录模型响应时间
    - 检测性能退化
    - 生成性能报告
    """
    
    def __init__(self, save_dir: str = None, window_size: int = 100):
        self.save_dir = Path(save_dir) if save_dir else PROJECT_ROOT / "models" / "performance"
        self.save_dir.mkdir(exist_ok=True)
        
        # 滑动窗口大小
        self.window_size = window_size
        
        # 各模型的性能数据
        self.model_metrics = {
            'LSTM': {
                'predictions': deque(maxlen=window_size),
                'accuracies': deque(maxlen=window_size),
                'response_times': deque(maxlen=window_size),
                'total_predictions': 0,
                'correct_predictions': 0
            },
            'CNN': {
                'predictions': deque(maxlen=window_size),
                'accuracies': deque(maxlen=window_size),
                'response_times': deque(maxlen=window_size),
                'total_predictions': 0,
                'correct_predictions': 0
            },
            'PPO': {
                'rewards': deque(maxlen=window_size),
                'position_sizes': deque(maxlen=window_size),
                'response_times': deque(maxlen=window_size),
                'total_episodes': 0,
                'avg_reward': 0.0
            }
        }
        
        # 集成系统指标
        self.ensemble_metrics = {
            'predictions': deque(maxlen=window_size),
            'confidences': deque(maxlen=window_size),
            'actual_outcomes': deque(maxlen=window_size),
            'accuracy_history': deque(maxlen=window_size)
        }
        
        logger.info("📊 ModelPerformanceMonitor 初始化完成")
    
    def record_prediction(self, model_name: str, predicted: int, actual: int, 
                         response_time: float = None):
        """
        记录单次预测结果
        
        Args:
            model_name: 模型名称 (LSTM/CNN/PPO)
            predicted: 预测值
            actual: 实际值
            response_time: 响应时间（秒）
        """
        if model_name not in self.model_metrics:
            logger.warning(f"未知模型: {model_name}")
            return
        
        metrics = self.model_metrics[model_name]
        
        # 记录预测
        is_correct = (predicted == actual)
        metrics['predictions'].append({
            'timestamp': datetime.now().isoformat(),
            'predicted': predicted,
            'actual': actual,
            'correct': is_correct
        })
        
        # 更新统计
        metrics['total_predictions'] += 1
        if is_correct:
            metrics['correct_predictions'] += 1
        
        # 计算当前准确率
        recent_correct = sum(1 for p in metrics['predictions'] if p['correct'])
        current_accuracy = recent_correct / len(metrics['predictions']) if metrics['predictions'] else 0
        metrics['accuracies'].append(current_accuracy)
        
        # 记录响应时间
        if response_time is not None:
            metrics['response_times'].append(response_time)
        
        logger.debug(f"{model_name} 预测: {predicted}, 实际: {actual}, 正确: {is_correct}, "
                    f"准确率: {current_accuracy:.2%}")
    
    def record_ensemble_prediction(self, prediction: Dict, actual: int):
        """
        记录集成系统预测
        
        Args:
            prediction: 预测结果字典
            actual: 实际结果
        """
        self.ensemble_metrics['predictions'].append(prediction)
        self.ensemble_metrics['actual_outcomes'].append(actual)
        self.ensemble_metrics['confidences'].append(prediction.get('confidence', 0))
        
        # 计算集成准确率
        predicted_direction = prediction.get('direction', 0)
        is_correct = (
            (predicted_direction > 0 and actual > 0) or
            (predicted_direction < 0 and actual < 0) or
            (predicted_direction == 0 and abs(actual) < 0.01)
        )
        
        # 更新历史准确率
        recent_correct = 0
        for pred, act in zip(
            list(self.ensemble_metrics['predictions'])[-50:],
            list(self.ensemble_metrics['actual_outcomes'])[-50:]
        ):
            pred_dir = pred.get('direction', 0)
            if (pred_dir > 0 and act > 0) or (pred_dir < 0 and act < 0) or (pred_dir == 0 and abs(act) < 0.01):
                recent_correct += 1
        
        total = min(50, len(self.ensemble_metrics['predictions']))
        accuracy = recent_correct / total if total > 0 else 0.0
        self.ensemble_metrics['accuracy_history'].append(accuracy)
        
        logger.info(f"集成预测: direction={predicted_direction}, confidence={prediction.get('confidence', 0):.2f}, "
                   f"正确: {is_correct}, 近期准确率: {accuracy:.2%}")
    
    def record_ppo_episode(self, reward: float, position_size: float, response_time: float = None):
        """
        记录 PPO 训练集
        
        Args:
            reward: 奖励值
            position_size: 仓位大小
            response_time: 响应时间
        """
        metrics = self.model_metrics['PPO']
        metrics['rewards'].append(reward)
        metrics['position_sizes'].append(position_size)
        metrics['total_episodes'] += 1
        
        if response_time is not None:
            metrics['response_times'].append(response_time)
        
        # 更新平均奖励
        rewards_list = list(metrics['rewards'])
        metrics['avg_reward'] = float(np.mean(rewards_list[-100:])) if rewards_list else 0.0
    
    def detect_performance_degradation(self, model_name: str, threshold: float = 0.05) -> Dict:
        """
        检测性能退化
        
        Args:
            model_name: 模型名称
            threshold: 退化阈值（准确率下降幅度）
        
        Returns:
            退化检测结果
        """
        if model_name not in self.model_metrics:
            return {'degraded': False, 'reason': 'Unknown model'}
        
        metrics = self.model_metrics[model_name]
        
        if len(metrics['accuracies']) < 20:
            return {'degraded': False, 'reason': 'Insufficient data'}
        
        # 比较最近 20 次和前 20 次的平均准确率
        recent_avg = np.mean(list(metrics['accuracies'])[-20:])
        previous_avg = np.mean(list(metrics['accuracies'])[-40:-20])
        
        degradation = previous_avg - recent_avg
        
        result = {
            'degraded': degradation > threshold,
            'recent_accuracy': float(recent_avg),
            'previous_accuracy': float(previous_avg),
            'degradation_amount': float(degradation),
            'threshold': threshold,
            'recommendation': '考虑重新训练模型' if degradation > threshold else '性能正常'
        }
        
        if result['degraded']:
            logger.warning(f"⚠️  {model_name} 性能退化 detected! "
                          f"准确率从 {previous_avg:.2%} 降至 {recent_avg:.2%}")
        
        return result
    
    def get_performance_report(self) -> Dict:
        """
        生成性能报告
        
        Returns:
            完整的性能报告
        """
        report = {
            'timestamp': datetime.now().isoformat(),
            'models': {}
        }
        
        # 各模型性能
        for model_name, metrics in self.model_metrics.items():
            model_report = {
                'total_predictions': metrics.get('total_predictions', 0),
                'total_episodes': metrics.get('total_episodes', 0)
            }
            
            if 'accuracies' in metrics and metrics['accuracies']:
                model_report.update({
                    'current_accuracy': float(np.mean(list(metrics['accuracies'])[-10:])),
                    'avg_accuracy': float(np.mean(list(metrics['accuracies']))),
                    'min_accuracy': float(min(metrics['accuracies'])),
                    'max_accuracy': float(max(metrics['accuracies']))
                })
            
            if 'rewards' in metrics and metrics['rewards']:
                model_report.update({
                    'avg_reward': float(np.mean(list(metrics['rewards'])[-100:])),
                    'recent_reward': float(np.mean(list(metrics['rewards'])[-10:]))
                })
            
            if 'response_times' in metrics and metrics['response_times']:
                model_report.update({
                    'avg_response_time_ms': float(np.mean(list(metrics['response_times'])) * 1000),
                    'max_response_time_ms': float(max(metrics['response_times']) * 1000)
                })
            
            report['models'][model_name] = model_report
        
        # 集成系统性能
        if self.ensemble_metrics['accuracy_history']:
            report['ensemble'] = {
                'total_predictions': len(self.ensemble_metrics['predictions']),
                'current_accuracy': float(np.mean(list(self.ensemble_metrics['accuracy_history'])[-10:])),
                'avg_accuracy': float(np.mean(self.ensemble_metrics['accuracy_history'])),
                'avg_confidence': float(np.mean(self.ensemble_metrics['confidences']))
            }
        
        return report
    
    def save_report(self, filename: str = None):
        """保存性能报告到文件"""
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'performance_report_{timestamp}.json'
        
        report = self.get_performance_report()
        filepath = self.save_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"📊 性能报告已保存: {filepath}")
        return filepath
    
    def get_status_summary(self) -> str:
        """获取状态摘要（用于快速查看）"""
        report = self.get_performance_report()
        
        summary = "\n" + "="*60 + "\n"
        summary += "📊 模型性能监控摘要\n"
        summary += "="*60 + "\n\n"
        
        for model_name, metrics in report.get('models', {}).items():
            summary += f"{model_name}:\n"
            if 'current_accuracy' in metrics:
                summary += f"  • 当前准确率: {metrics['current_accuracy']:.1%}\n"
                summary += f"  • 平均准确率: {metrics['avg_accuracy']:.1%}\n"
            if 'avg_reward' in metrics:
                summary += f"  • 平均奖励: {metrics['avg_reward']:.4f}\n"
            if 'total_predictions' in metrics:
                summary += f"  • 总预测次数: {metrics['total_predictions']}\n"
            summary += "\n"
        
        if 'ensemble' in report:
            ens = report['ensemble']
            summary += f"集成系统:\n"
            summary += f"  • 当前准确率: {ens['current_accuracy']:.1%}\n"
            summary += f"  • 平均置信度: {ens['avg_confidence']:.1%}\n"
            summary += f"  • 总预测次数: {ens['total_predictions']}\n"
        
        summary += "="*60 + "\n"
        
        return summary


# 全局监控实例
monitor = ModelPerformanceMonitor()


def get_monitor() -> ModelPerformanceMonitor:
    """获取全局监控实例"""
    return monitor


if __name__ == "__main__":
    # 测试
    mon = ModelPerformanceMonitor()
    
    # 模拟一些预测
    for i in range(50):
        predicted = np.random.choice([-1, 0, 1])
        actual = np.random.choice([-1, 0, 1])
        mon.record_prediction('LSTM', predicted, actual, response_time=0.01)
    
    # 生成报告
    print(mon.get_status_summary())
    
    # 保存报告
    mon.save_report()
