"""
🌐 REST API Server - Self-Improving Strategy System API

提供HTTP接口访问自我改进策略系统：
- GET /api/strategies - 获取策略列表
- GET /api/status - 获取系统状态
- POST /api/optimize - 触发参数优化
- GET /api/performance - 获取性能数据
- WebSocket实时推送（待实现）
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from loguru import logger
from typing import Dict, Optional

# 配置日志
logger.remove()
logger.add(sys.stderr, level="INFO")


class APIServer:
    """API服务器"""
    
    def __init__(self, system=None, host='0.0.0.0', port=5000):
        """
        初始化API服务器
        
        Args:
            system: SelfImprovingStrategySystem实例
            host: 监听地址
            port: 监听端口
        """
        self.system = system
        self.host = host
        self.port = port
        
        # 创建Flask应用
        self.app = Flask(__name__)
        CORS(self.app)  # 允许跨域请求
        
        # 注册路由
        self._register_routes()
        
        logger.info(f"✅ APIServer初始化完成 - Host: {host}, Port: {port}")
    
    def _register_routes(self):
        """注册API路由"""
        
        @self.app.route('/api/health', methods=['GET'])
        def health_check():
            """健康检查"""
            return jsonify({
                'status': 'healthy',
                'service': 'Self-Improving Strategy System API',
                'version': '1.0.0'
            })
        
        @self.app.route('/api/strategies', methods=['GET'])
        def get_strategies():
            """获取所有策略列表"""
            if not self.system:
                return jsonify({'error': 'System not initialized'}), 500
            
            strategies = []
            for strategy_id, strategy in self.system.strategy_library.strategies.items():
                metadata = strategy.get_metadata()
                strategies.append({
                    'id': strategy_id,
                    'name': metadata.get('name', strategy_id),
                    'description': metadata.get('description', ''),
                    'best_market_state': metadata.get('best_market_state', []),
                    'is_active': strategy.is_active
                })
            
            return jsonify({
                'total': len(strategies),
                'strategies': strategies
            })
        
        @self.app.route('/api/status', methods=['GET'])
        def get_system_status():
            """获取系统状态"""
            if not self.system:
                return jsonify({'error': 'System not initialized'}), 500
            
            status = self.system.get_system_status()
            return jsonify(status)
        
        @self.app.route('/api/market-state', methods=['GET'])
        def get_market_state():
            """获取当前市场状态"""
            if not self.system:
                return jsonify({'error': 'System not initialized'}), 500
            
            return jsonify({
                'current_regime': self.system.current_regime,
                'confidence': self.system.market_detector.last_confidence if hasattr(self.system.market_detector, 'last_confidence') else None
            })
        
        @self.app.route('/api/performance', methods=['GET'])
        def get_performance():
            """获取性能数据"""
            if not self.system:
                return jsonify({'error': 'System not initialized'}), 500
            
            strategy_id = request.args.get('strategy_id')
            
            if strategy_id:
                # 获取指定策略的性能
                summary = self.system.performance_tracker.get_strategy_summary(strategy_id)
                return jsonify(summary)
            else:
                # 获取所有策略的性能
                summaries = self.system.performance_tracker.get_all_summaries()
                return jsonify(summaries)
        
        @self.app.route('/api/optimize', methods=['POST'])
        def trigger_optimization():
            """触发参数优化"""
            if not self.system:
                return jsonify({'error': 'System not initialized'}), 500
            
            data = request.get_json()
            strategy_id = data.get('strategy_id')
            param_space = data.get('param_space')
            method = data.get('method', 'bayesian')  # 'bayesian' or 'grid'
            
            if not strategy_id or not param_space:
                return jsonify({'error': 'Missing strategy_id or param_space'}), 400
            
            # TODO: 实现实际的优化逻辑
            # 这里只是示例，实际需要定义目标函数
            
            return jsonify({
                'status': 'optimization_started',
                'strategy_id': strategy_id,
                'method': method,
                'message': 'Optimization task queued (not implemented yet)'
            })
        
        @self.app.route('/api/q-learning/stats', methods=['GET'])
        def get_q_learning_stats():
            """获取Q学习统计"""
            if not self.system or not hasattr(self.system, 'q_selector'):
                return jsonify({'error': 'Q-learning selector not available'}), 500
            
            stats = self.system.q_selector.get_learning_stats()
            return jsonify(stats)
        
        @self.app.route('/api/q-learning/q-values/<state>', methods=['GET'])
        def get_q_values(state: str):
            """获取指定状态的Q值"""
            if not self.system or not hasattr(self.system, 'q_selector'):
                return jsonify({'error': 'Q-learning selector not available'}), 500
            
            q_values = self.system.q_selector.get_q_values(state)
            return jsonify({
                'state': state,
                'q_values': q_values
            })
    
    def run(self, debug=False):
        """启动API服务器"""
        logger.info(f"🚀 启动API服务器 - http://{self.host}:{self.port}")
        self.app.run(host=self.host, port=self.port, debug=debug)


def create_api_server(system=None, host='0.0.0.0', port=5000):
    """
    创建API服务器实例
    
    Args:
        system: SelfImprovingStrategySystem实例
        host: 监听地址
        port: 监听端口
        
    Returns:
        APIServer实例
    """
    return APIServer(system=system, host=host, port=port)


if __name__ == '__main__':
    #  standalone mode for testing
    from self_improving_system.core.system import SelfImprovingStrategySystem
    
    # 创建系统实例
    config = {
        'account': {'initial_capital': 10000.0},
        'risk': {
            'partial_take_profit': {'enabled': True, 'check_interval': 10, 'levels': []},
            'trailing_stop': {'enabled': True, 'trailing_distance_points': 250, 'step_size_points': 50, 'activation_points': 1000},
            'daily': {'profit_target': 2.5, 'max_loss': 2.5, 'forced_liquidation_threshold': 2.5, 'warning_drawdown': 1.5}
        }
    }
    
    system = SelfImprovingStrategySystem(symbol='XAUUSD', config=config)
    
    # 创建并启动API服务器
    api_server = create_api_server(system=system, host='0.0.0.0', port=5000)
    api_server.run(debug=True)
