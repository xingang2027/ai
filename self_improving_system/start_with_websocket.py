"""
🚀 Self-Improving System 完整启动脚本 - 带WebSocket支持

整合：
1. REST API服务器（端口5000）
2. WebSocket服务器（端口5001）
3. Self-Improving Strategy System
"""

import sys
import os
import threading
from loguru import logger

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from self_improving_system.core.system import SelfImprovingStrategySystem
from self_improving_system.api.rest_api import create_api_server
from self_improving_system.api.websocket_server import create_websocket_server


def main():
    """主函数"""
    
    logger.info("="*60)
    logger.info("🚀 Self-Improving System 启动中...")
    logger.info("="*60)
    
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
    logger.info("✅ Self-Improving Strategy System 初始化完成")
    
    # 创建并启动WebSocket服务器
    ws_server = create_websocket_server(system=system, host='0.0.0.0', port=5001)
    
    # 在后台线程启动WebSocket
    ws_thread = threading.Thread(target=ws_server.run, daemon=True, kwargs={'debug': False})
    ws_thread.start()
    
    logger.info("✅ WebSocket服务器已在后台启动 (端口5001)")
    
    # 将ws_server引用传递给系统组件
    system.ws_server = ws_server
    system.performance_tracker.ws_server = ws_server
    
    logger.info("✅ WebSocket已集成到系统组件")
    
    # 创建REST API服务器
    api_server = create_api_server(system=system, host='0.0.0.0', port=5000)
    
    logger.info("="*60)
    logger.info("✅ 所有服务已就绪！")
    logger.info("="*60)
    logger.info(f"📡 REST API: http://localhost:5000")
    logger.info(f"🔌 WebSocket: ws://localhost:5001")
    logger.info(f"🌐 前端页面: file:///d:/AI交易/unified_monitoring_dashboard.html")
    logger.info("="*60)
    
    # 运行REST API服务器（主线程）
    try:
        api_server.run(host='0.0.0.0', port=5000, debug=False)
    except KeyboardInterrupt:
        logger.info("\n⏹️ 用户中断，正在关闭...")
        ws_server.stop()
        logger.info("✅ 系统已安全退出")


if __name__ == '__main__':
    main()
