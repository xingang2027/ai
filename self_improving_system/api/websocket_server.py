"""
🔌 WebSocket Server - 实时推送服务

使用Flask-SocketIO实现WebSocket实时推送：
- 策略切换事件
- 性能更新推送
- Q值变化通知
- 市场状态更新
"""

from flask import Flask, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import sys
import os
import json
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from loguru import logger

# 配置日志
logger.remove()
logger.add(sys.stderr, level="INFO")


class WebSocketServer:
    """WebSocket服务器"""
    
    def __init__(self, system=None, host='0.0.0.0', port=5001):
        """
        初始化WebSocket服务器
        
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
        CORS(self.app)
        
        # 创建SocketIO实例
        self.socketio = SocketIO(
            self.app,
            cors_allowed_origins="*",
            async_mode='threading'
        )
        
        # 注册事件处理器
        self._register_event_handlers()
        
        logger.info(f"✅ WebSocketServer初始化完成 - Host: {host}, Port: {port}")
    
    def _register_event_handlers(self):
        """注册WebSocket事件处理器"""
        
        @self.socketio.on('connect')
        def handle_connect(auth):
            """客户端连接"""
            sid = request.sid
            logger.info(f"🔗 客户端连接: {sid}")
            emit('connection_status', {
                'status': 'connected',
                'message': '成功连接到WebSocket服务器',
                'timestamp': datetime.now().isoformat()
            })
            
            # 发送当前系统状态
            if self.system:
                self._emit_system_status()
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            """客户端断开"""
            sid = request.sid
            logger.info(f"🔌 客户端断开: {sid}")
        
        @self.socketio.on('subscribe_strategy_updates')
        def handle_subscribe_strategy_updates():
            """订阅策略更新"""
            sid = request.sid
            logger.info(f"📡 客户端订阅策略更新: {sid}")
            emit('subscription_confirmed', {
                'type': 'strategy_updates',
                'message': '已订阅策略更新'
            })
        
        @self.socketio.on('subscribe_performance_updates')
        def handle_subscribe_performance_updates():
            """订阅性能更新"""
            sid = request.sid
            logger.info(f"📊 客户端订阅性能更新: {sid}")
            emit('subscription_confirmed', {
                'type': 'performance_updates',
                'message': '已订阅性能更新'
            })
        
        @self.socketio.on('subscribe_q_learning_updates')
        def handle_subscribe_q_learning_updates():
            """订阅Q-learning更新"""
            sid = request.sid
            logger.info(f"🎮 客户端订阅Q-learning更新: {sid}")
            emit('subscription_confirmed', {
                'type': 'q_learning_updates',
                'message': '已订阅Q-learning更新'
            })
    
    def _emit_system_status(self):
        """发送系统状态"""
        if not self.system:
            return
        
        try:
            status = self.system.get_system_status()
            self.socketio.emit('system_status', {
                'type': 'system_status',
                'data': status,
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"❌ 发送系统状态失败: {e}")
    
    def emit_strategy_switch(self, strategy_id: str, market_regime: str):
        """
        推送策略切换事件
        
        Args:
            strategy_id: 新策略ID
            market_regime: 当前市场状态
        """
        data = {
            'type': 'strategy_switch',
            'strategy_id': strategy_id,
            'market_regime': market_regime,
            'timestamp': datetime.now().isoformat()
        }
        
        self.socketio.emit('strategy_update', data)
        logger.info(f"📡 推送策略切换: {strategy_id} (regime: {market_regime})")
    
    def emit_performance_update(self, strategy_id: str, metrics: dict):
        """
        推送性能更新
        
        Args:
            strategy_id: 策略ID
            metrics: 性能指标
        """
        data = {
            'type': 'performance_update',
            'strategy_id': strategy_id,
            'metrics': metrics,
            'timestamp': datetime.now().isoformat()
        }
        
        self.socketio.emit('performance_update', data)
        logger.debug(f"📊 推送性能更新: {strategy_id}")
    
    def emit_q_value_update(self, state: str, q_values: dict, learning_rate: float = 0.1, episodes: int = 0, avg_reward: float = 0.0):
        """
        推送Q值更新
        
        Args:
            state: 市场状态
            q_values: Q值字典
            learning_rate: 学习率
            episodes: 训练轮次
            avg_reward: 平均奖励
        """
        data = {
            'type': 'q_value_update',
            'state': state,
            'q_values': q_values,
            'learning_rate': learning_rate,
            'episodes': episodes,       # ✅ 新增
            'avg_reward': avg_reward,   # ✅ 新增
            'timestamp': datetime.now().isoformat()
        }
        
        self.socketio.emit('q_learning_update', data)
        logger.debug(f"🎮 推送Q值更新: {state} | 学习率: {learning_rate} | 轮次: {episodes}")
    
    def emit_market_state_update(self, regime: str, confidence: float, features: dict):
        """
        推送市场状态更新
        
        Args:
            regime: 市场体制
            confidence: 置信度
            features: 特征数据
        """
        data = {
            'type': 'market_state_update',
            'regime': regime,
            'confidence': confidence,
            'features': features,
            'timestamp': datetime.now().isoformat()
        }
        
        self.socketio.emit('market_state_update', data)
        logger.debug(f"📈 推送市场状态: {regime} (confidence: {confidence:.2f})")
    
    def run(self, debug=False):
        """启动WebSocket服务器"""
        logger.info(f"🚀 启动WebSocket服务器 - ws://{self.host}:{self.port}")
        self.socketio.run(self.app, host=self.host, port=self.port, debug=debug)


def create_websocket_server(system=None, host='0.0.0.0', port=5001):
    """
    创建WebSocket服务器实例
    
    Args:
        system: SelfImprovingStrategySystem实例
        host: 监听地址
        port: 监听端口
        
    Returns:
        WebSocketServer实例
    """
    return WebSocketServer(system=system, host=host, port=port)


if __name__ == '__main__':
    # Standalone mode for testing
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
    
    # 创建并启动WebSocket服务器
    ws_server = create_websocket_server(system=system, host='0.0.0.0', port=5001)
    ws_server.run(debug=True)
