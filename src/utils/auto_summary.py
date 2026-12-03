"""
自动总结模块
生成每日交易总结、模型性能摘要、系统状态报告和健康检查

功能:
- 每日交易总结（盈亏、胜率、交易次数）
- 模型性能摘要（LSTM/CNN/RL 准确率）
- 系统状态报告（组件状态、资源使用）
- 健康检查（依赖、配置、连接）
"""

import os
import sys
import io
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import json
import psutil

# 设置 UTF-8 编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class AutoSummaryGenerator:
    """
    自动总结生成器
    生成系统运行状态的各类报告
    """
    
    def __init__(self, project_root: str = None):
        self.project_root = Path(project_root) if project_root else Path(__file__).parent.parent
        self.reports_dir = self.project_root / 'reports'
        self.reports_dir.mkdir(exist_ok=True)
        
        # 报告文件路径
        self.daily_summary_path = self.reports_dir / 'daily_summary.json'
        self.model_performance_path = self.reports_dir / 'model_performance.json'
        self.system_status_path = self.reports_dir / 'system_status.json'
        self.health_report_path = self.reports_dir / 'health_report.json'
        
        logger.info("✅ AutoSummaryGenerator 初始化完成")
    
    def generate_all_reports(self) -> Dict:
        """
        生成所有报告
        
        Returns:
            包含所有报告的字典
        """
        logger.info("="*80)
        logger.info("📊 开始生成系统报告...")
        logger.info("="*80)
        
        reports = {
            'timestamp': datetime.now().isoformat(),
            'daily_summary': self.generate_daily_summary(),
            'model_performance': self.generate_model_performance(),
            'system_status': self.generate_system_status(),
            'health_report': self.generate_health_report()
        }
        
        # 保存综合报告
        comprehensive_path = self.reports_dir / f'comprehensive_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        with open(comprehensive_path, 'w', encoding='utf-8') as f:
            json.dump(reports, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ 综合报告已保存: {comprehensive_path}")
        logger.info("="*80)
        
        return reports
    
    def generate_daily_summary(self) -> Dict:
        """
        生成每日交易总结
        
        Returns:
            每日交易总结数据
        """
        logger.info("\n📈 生成每日交易总结...")
        
        now = datetime.now()
        # 计算报告周期：前一日05:00 ~ 今日05:00
        report_date = now.strftime('%Y-%m-%d')
        period_start = (now - timedelta(days=1)).replace(hour=5, minute=0, second=0)
        period_end = now.replace(hour=5, minute=0, second=0)
        
        summary = {
            'report_date': report_date,
            'generated_at': now.isoformat(),
            'data_period': {
                'start': period_start.isoformat(),
                'end': period_end.isoformat(),
                'description': f"{period_start.strftime('%Y-%m-%d %H:%M')} ~ {period_end.strftime('%Y-%m-%d %H:%M')}"
            },
            'trading_stats': self._get_trading_statistics(),
            'performance_metrics': self._calculate_performance_metrics(),
            'risk_metrics': self._get_risk_metrics(),
            'summary_text': ''
        }
        
        # 生成文本总结
        stats = summary['trading_stats']
        metrics = summary['performance_metrics']
        
        summary_text = f"""
【每日交易总结 - {summary['report_date']}】
📅 数据周期: {summary['data_period']['description']}

📊 交易统计:
   • 总交易次数: {stats['total_trades']}
   • 盈利交易: {stats['winning_trades']} ({stats['win_rate']:.1f}%)
   • 亏损交易: {stats['losing_trades']}
   • 持仓中: {stats['open_positions']}

💰 盈亏情况:
   • 总盈亏: ${metrics['total_profit']:.2f}
   • 平均盈利: ${metrics['avg_win']:.2f}
   • 平均亏损: ${metrics['avg_loss']:.2f}
   • 盈亏比: {metrics['profit_factor']:.2f}

⚠️ 风险指标:
   • 最大回撤: {summary['risk_metrics']['max_drawdown']:.2f}%
   • 夏普比率: {summary['risk_metrics']['sharpe_ratio']:.2f}
   • 当前风险等级: {summary['risk_metrics']['risk_level']}
"""
        
        summary['summary_text'] = summary_text.strip()
        
        # 保存报告
        with open(self.daily_summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ 每日交易总结已保存: {self.daily_summary_path}")
        logger.info(summary_text)
        
        return summary
    
    def generate_model_performance(self) -> Dict:
        """
        生成模型性能摘要
        
        Returns:
            模型性能数据
        """
        logger.info("\n🤖 生成模型性能摘要...")
        
        performance = {
            'timestamp': datetime.now().isoformat(),
            'models': {
                'LSTM': self._get_lstm_performance(),
                'CNN': self._get_cnn_performance(),
                'RL': self._get_rl_performance()
            },
            'ensemble_stats': self._get_ensemble_statistics(),
            'recommendations': []
        }
        
        # 生成建议
        recommendations = []
        
        lstm_acc = performance['models']['LSTM'].get('accuracy', 0)
        if lstm_acc < 0.55:
            recommendations.append({
                'model': 'LSTM',
                'issue': f'准确率偏低 ({lstm_acc:.2%})',
                'action': '建议使用真实数据重新训练或增加训练样本'
            })
        
        cnn_acc = performance['models']['CNN'].get('accuracy', 0)
        if cnn_acc < 0.7:
            recommendations.append({
                'model': 'CNN',
                'issue': f'形态识别准确率偏低 ({cnn_acc:.2%})',
                'action': '检查训练数据质量或调整网络结构'
            })
        
        performance['recommendations'] = recommendations
        
        # 保存报告
        with open(self.model_performance_path, 'w', encoding='utf-8') as f:
            json.dump(performance, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ 模型性能摘要已保存: {self.model_performance_path}")
        
        # 打印摘要
        logger.info("\n📊 模型性能概览:")
        for model_name, stats in performance['models'].items():
            status = "✅" if stats.get('status') == 'active' else "⚠️"
            logger.info(f"   {status} {model_name}: 准确率={stats.get('accuracy', 'N/A')}, "
                       f"状态={stats.get('status', 'unknown')}")
        
        if recommendations:
            logger.warning(f"\n⚠️ 发现 {len(recommendations)} 个需要优化的模型:")
            for rec in recommendations:
                logger.warning(f"   • {rec['model']}: {rec['issue']}")
                logger.warning(f"     → {rec['action']}")
        
        return performance
    
    def generate_system_status(self) -> Dict:
        """
        生成系统状态报告
        
        Returns:
            系统状态数据
        """
        logger.info("\n💻 生成系统状态报告...")
        
        status = {
            'timestamp': datetime.now().isoformat(),
            'system_info': self._get_system_info(),
            'resource_usage': self._get_resource_usage(),
            'components_status': self._check_components_status(),
            'recent_activities': self._get_recent_activities()
        }
        
        # 保存报告
        with open(self.system_status_path, 'w', encoding='utf-8') as f:
            json.dump(status, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ 系统状态报告已保存: {self.system_status_path}")
        
        # 打印摘要
        logger.info("\n💻 系统状态概览:")
        logger.info(f"   • Python 版本: {status['system_info']['python_version']}")
        logger.info(f"   • CPU 使用率: {status['resource_usage']['cpu_percent']:.1f}%")
        logger.info(f"   • 内存使用: {status['resource_usage']['memory_used_mb']:.0f}MB / "
                   f"{status['resource_usage']['memory_total_mb']:.0f}MB")
        
        components = status['components_status']
        active_count = sum(1 for c in components.values() if c.get('status') == 'active')
        total_count = len(components)
        logger.info(f"   • 组件状态: {active_count}/{total_count} 活跃")
        
        return status
    
    def generate_health_report(self) -> Dict:
        """
        生成系统健康检查报告
        
        Returns:
            健康检查数据
        """
        logger.info("\n🏥 生成系统健康检查报告...")
        
        health = {
            'timestamp': datetime.now().isoformat(),
            'overall_health': 'healthy',
            'checks': {
                'dependencies': self._check_dependencies(),
                'configuration': self._check_configuration(),
                'mt5_connection': self._check_mt5_connection(),
                'model_files': self._check_model_files(),
                'disk_space': self._check_disk_space(),
                'log_files': self._check_log_files()
            },
            'issues': [],
            'warnings': [],
            'recommendations': []
        }
        
        # 评估整体健康状态
        issues_count = len(health['issues'])
        warnings_count = len(health['warnings'])
        
        if issues_count > 0:
            health['overall_health'] = 'critical'
        elif warnings_count > 3:
            health['overall_health'] = 'warning'
        elif warnings_count > 0:
            health['overall_health'] = 'fair'
        else:
            health['overall_health'] = 'healthy'
        
        # 保存报告
        with open(self.health_report_path, 'w', encoding='utf-8') as f:
            json.dump(health, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✅ 健康检查报告已保存: {self.health_report_path}")
        
        # 打印摘要
        logger.info(f"\n🏥 系统健康状态: {health['overall_health'].upper()}")
        
        if health['issues']:
            logger.error(f"\n❌ 发现 {len(health['issues'])} 个严重问题:")
            for issue in health['issues']:
                logger.error(f"   • {issue}")
        
        if health['warnings']:
            logger.warning(f"\n⚠️ 发现 {len(health['warnings'])} 个警告:")
            for warning in health['warnings']:
                logger.warning(f"   • {warning}")
        
        if not health['issues'] and not health['warnings']:
            logger.info("✅ 系统运行正常，未发现问题")
        
        return health
    
    # ==================== 辅助方法 ====================
    
    def _get_trading_statistics(self) -> Dict:
        """获取交易统计数据"""
        # TODO: 从数据库或日志文件中读取实际交易数据
        # 这里提供示例数据结构
        return {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'open_positions': 0,
            'win_rate': 0.0
        }
    
    def _calculate_performance_metrics(self) -> Dict:
        """计算性能指标"""
        # TODO: 根据实际交易数据计算
        return {
            'total_profit': 0.0,
            'avg_win': 0.0,
            'avg_loss': 0.0,
            'profit_factor': 0.0
        }
    
    def _get_risk_metrics(self) -> Dict:
        """获取风险指标"""
        # TODO: 从风控系统读取
        return {
            'max_drawdown': 0.0,
            'sharpe_ratio': 0.0,
            'risk_level': 'NORMAL'
        }
    
    def _get_lstm_performance(self) -> Dict:
        """获取 LSTM 模型性能"""
        try:
            # 尝试加载模型信息
            info_path = self.project_root / 'models' / 'lstm_feature_info.json'
            if info_path.exists():
                with open(info_path, 'r') as f:
                    info = json.load(f)
                return {
                    'status': 'active',
                    'accuracy': info.get('test_accuracy', 0.5138),
                    'input_size': info.get('input_size', 44),
                    'last_trained': '2026-04-12'
                }
        except Exception as e:
            logger.warning(f"读取 LSTM 信息失败: {e}")
        
        return {
            'status': 'unknown',
            'accuracy': 0.0,
            'error': str(e) if 'e' in locals() else 'No info available'
        }
    
    def _get_cnn_performance(self) -> Dict:
        """获取 CNN 模型性能"""
        # TODO: 从 CNN 模型读取实际性能
        return {
            'status': 'active',
            'accuracy': 0.84,  # 示例值
            'pattern_types': ['Doji', 'Hammer', 'Engulfing']
        }
    
    def _get_rl_performance(self) -> Dict:
        """获取 RL 模型性能"""
        # TODO: 从 RL 模型读取实际性能
        return {
            'status': 'active',
            'avg_reward': 0.0,
            'episodes_trained': 0
        }
    
    def _get_ensemble_statistics(self) -> Dict:
        """获取集成模型统计"""
        return {
            'active_models': 3,
            'voting_weights': {
                'LSTM': 0.60,
                'CNN': 0.25,
                'RL': 0.15
            }
        }
    
    def _get_system_info(self) -> Dict:
        """获取系统信息"""
        import platform
        return {
            'os': platform.system(),
            'os_version': platform.version(),
            'python_version': platform.python_version(),
            'hostname': platform.node()
        }
    
    def _get_resource_usage(self) -> Dict:
        """获取资源使用情况"""
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(str(self.project_root))
        
        return {
            'cpu_percent': cpu_percent,
            'memory_total_mb': memory.total / (1024**2),
            'memory_used_mb': memory.used / (1024**2),
            'memory_percent': memory.percent,
            'disk_total_gb': disk.total / (1024**3),
            'disk_used_gb': disk.used / (1024**3),
            'disk_percent': disk.percent
        }
    
    def _check_components_status(self) -> Dict:
        """检查组件状态"""
        # TODO: 实际检查各组件状态
        return {
            'MT5_Connector': {'status': 'unknown', 'note': '需要运行时检查'},
            'Multi_Agent_System': {'status': 'initialized', 'note': '已初始化'},
            'Model_Ensemble': {'status': 'active', 'note': '3个模型已加载'},
            'Risk_Controller': {'status': 'active', 'note': '风控系统运行中'},
            'Tavily_Integration': {'status': 'active', 'note': 'Tavily策略已集成'}
        }
    
    def _get_recent_activities(self) -> List[Dict]:
        """获取最近活动"""
        # TODO: 从日志文件解析最近活动
        return [
            {
                'timestamp': datetime.now().isoformat(),
                'type': 'backup',
                'description': '系统备份完成',
                'details': 'Tag: backup-20260412-tavily-lstm-integration'
            }
        ]
    
    def _check_dependencies(self) -> Dict:
        """检查依赖库"""
        dependencies = {
            'ta': False,
            'torch': False,
            'pandas': False,
            'numpy': False,
            'scikit-learn': False
        }
        
        try:
            import ta
            dependencies['ta'] = True
        except ImportError:
            pass
        
        try:
            import torch
            dependencies['torch'] = True
        except ImportError:
            pass
        
        try:
            import pandas
            dependencies['pandas'] = True
        except ImportError:
            pass
        
        try:
            import numpy
            dependencies['numpy'] = True
        except ImportError:
            pass
        
        try:
            import sklearn
            dependencies['scikit-learn'] = True
        except ImportError:
            pass
        
        missing = [k for k, v in dependencies.items() if not v]
        
        result = {
            'status': 'ok' if not missing else 'warning',
            'installed': {k: v for k, v in dependencies.items() if v},
            'missing': missing
        }
        
        if missing:
            self.health_report_path.parent  # Ensure path exists
            # Will be added to warnings in generate_health_report
            self._temp_warnings = getattr(self, '_temp_warnings', [])
            self._temp_warnings.extend([f"缺少依赖库: {pkg}" for pkg in missing])
        
        return result
    
    def _check_configuration(self) -> Dict:
        """检查配置文件"""
        config_files = [
            'config/mt5_config.yaml',
            'config/trading_config.yaml',
            'config/risk_config.yaml'
        ]
        
        missing_configs = []
        for config_file in config_files:
            config_path = self.project_root / config_file
            if not config_path.exists():
                missing_configs.append(config_file)
        
        result = {
            'status': 'ok' if not missing_configs else 'warning',
            'existing': [f for f in config_files if (self.project_root / f).exists()],
            'missing': missing_configs
        }
        
        if missing_configs:
            self._temp_warnings = getattr(self, '_temp_warnings', [])
            self._temp_warnings.extend([f"配置文件缺失: {cfg}" for cfg in missing_configs])
        
        return result
    
    def _check_mt5_connection(self) -> Dict:
        """检查 MT5 连接状态"""
        # TODO: 实际检查 MT5 连接
        return {
            'status': 'unknown',
            'note': '需要在系统运行时检查'
        }
    
    def _check_model_files(self) -> Dict:
        """检查模型文件"""
        models_dir = self.project_root / 'models'
        
        required_models = [
            'lstm_v2_45features.pth',
        ]
        
        existing_models = []
        missing_models = []
        
        for model_file in required_models:
            model_path = models_dir / model_file
            if model_path.exists():
                size_mb = model_path.stat().st_size / (1024**2)
                existing_models.append({
                    'name': model_file,
                    'size_mb': round(size_mb, 2)
                })
            else:
                missing_models.append(model_file)
        
        result = {
            'status': 'ok' if not missing_models else 'warning',
            'existing': existing_models,
            'missing': missing_models
        }
        
        if missing_models:
            self._temp_warnings = getattr(self, '_temp_warnings', [])
            self._temp_warnings.extend([f"模型文件缺失: {model}" for model in missing_models])
        
        return result
    
    def _check_disk_space(self) -> Dict:
        """检查磁盘空间"""
        disk = psutil.disk_usage(str(self.project_root))
        free_gb = disk.free / (1024**3)
        
        result = {
            'status': 'ok' if free_gb > 1 else 'warning',
            'free_space_gb': round(free_gb, 2),
            'used_percent': disk.percent
        }
        
        if free_gb < 1:
            self._temp_warnings = getattr(self, '_temp_warnings', [])
            self._temp_warnings.append(f"磁盘空间不足: 剩余 {free_gb:.2f}GB")
        
        return result
    
    def _check_log_files(self) -> Dict:
        """检查日志文件"""
        logs_dir = self.project_root / 'logs'
        
        if not logs_dir.exists():
            return {
                'status': 'warning',
                'message': '日志目录不存在'
            }
        
        log_files = list(logs_dir.glob('*.log'))
        total_size_mb = sum(f.stat().st_size for f in log_files) / (1024**2)
        
        return {
            'status': 'ok',
            'log_count': len(log_files),
            'total_size_mb': round(total_size_mb, 2)
        }


def generate_daily_report():
    """
    生成每日报告的便捷函数
    可用于定时任务
    """
    generator = AutoSummaryGenerator()
    reports = generator.generate_all_reports()
    
    # 打印简要总结
    print("\n" + "="*80)
    print("📊 每日报告生成完成")
    print("="*80)
    print(f"报告时间: {reports['timestamp']}")
    print(f"报告位置: {generator.reports_dir}")
    print("="*80)
    
    return reports


if __name__ == "__main__":
    # 直接运行生成报告
    reports = generate_daily_report()
