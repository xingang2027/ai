"""
🔌 简化版Self-Improving WebSocket启动器 - 仅WebSocket（无REST API）

用于快速测试WebSocket推送功能
✅ 已集成MT5真实数据源
"""

import sys
import os
import threading
import time
from loguru import logger

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from self_improving_system.core.system import SelfImprovingStrategySystem
from self_improving_system.api.websocket_server import create_websocket_server

# ✅ 导入MT5连接器
try:
    from core.mt5_connector import MT5Connector
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
    logger.info("✅ MT5模块可用")
except ImportError as e:
    MT5_AVAILABLE = False
    logger.warning(f"⚠️ MT5模块不可用: {e}")


def main():
    """主函数"""
    
    logger.info("="*60)
    logger.info("🚀 Self-Improving System WebSocket 启动中...")
    logger.info("="*60)
    
    try:
        # 创建系统实例
        config = {
            'account': {'initial_capital': 10000.0},
            'risk': {
                'partial_take_profit': {'enabled': True, 'check_interval': 10, 'levels': []},
                'trailing_stop': {'enabled': True, 'trailing_distance_points': 250, 'step_size_points': 50, 'activation_points': 1000},
                'daily': {'profit_target': 2.5, 'max_loss': 2.5, 'forced_liquidation_threshold': 2.5, 'warning_drawdown': 1.5}
            }
        }
        
        logger.info("正在创建系统实例...")
        system = SelfImprovingStrategySystem(symbol='XAUUSD', config=config)
        logger.info("✅ 系统实例创建成功")
        
        # 创建并启动WebSocket服务器
        logger.info("正在创建WebSocket服务器...")
        ws_server = create_websocket_server(system=system, host='0.0.0.0', port=5001)
        logger.info("✅ WebSocket服务器创建成功")
        
        # 将ws_server引用传递给系统组件
        system.ws_server = ws_server
        if hasattr(system, 'performance_tracker'):
            system.performance_tracker.ws_server = ws_server
        
        logger.info("✅ WebSocket已集成到系统组件")
        
        # ✅ 启动后台分析循环（定期运行分析周期以触发推送）
        def analysis_loop():
            """后台分析循环 - 每30秒运行一次分析"""
            import time
            cycle_count = 0
            
            while True:
                try:
                    cycle_count += 1
                    logger.info(f"\n🔄 运行第 {cycle_count} 次分析周期...")
                    
                    # 运行分析周期（会触发市场状态和策略切换推送）
                    result = system.run_analysis_cycle(market_data=None)
                    
                    if result['success']:
                        logger.info(f"✅ 分析完成 | 策略: {result.get('strategy_id')} | 状态: {result.get('market_regime')}")
                    else:
                        logger.warning(f"⚠️ 分析失败: {result.get('reason')}")
                    
                    # ✅ 手动推送测试数据（确保前端能看到）
                    if ws_server:
                        try:
                            logger.info(f"📡 准备推送Q值测试数据 (cycle={cycle_count})...")
                            
                            # 每轮都推送Q值更新（用于测试）
                            ws_server.emit_q_value_update(
                                state=f'test_state_{cycle_count}',
                                q_values={'buy': 0.7, 'sell': 0.2, 'hold': 0.5}
                            )
                            
                            logger.info(f"✅ Q值推送成功 (cycle={cycle_count})")
                        except Exception as e:
                            logger.error(f"❌ Q值推送失败: {e}", exc_info=True)
                    
                    # 等待30秒
                    time.sleep(30)
                    
                except Exception as e:
                    logger.error(f"❌ 分析周期错误: {e}")
                    import traceback
                    traceback.print_exc()
                    time.sleep(30)
        
        # 在后台线程启动分析循环
        analysis_thread = threading.Thread(target=analysis_loop, daemon=True)
        analysis_thread.start()
        logger.info("✅ 后台分析循环已启动（每30秒运行一次）")
        
        logger.info("="*60)
        logger.info("✅ WebSocket服务器就绪！")
        logger.info("="*60)
        logger.info(f"🔌 WebSocket地址: ws://localhost:5001")
        logger.info(f"🌐 前端页面: file:///d:/AI交易/unified_monitoring_dashboard.html")
        logger.info("="*60)
        logger.info("\n💡 提示:")
        logger.info("   - 打开前端页面查看实时数据")
        logger.info("   - 按 Ctrl+C 停止服务器")
        logger.info("="*60)
        
        # 启动WebSocket服务器（主线程）
        ws_server.run(debug=False)
        
    except Exception as e:
        logger.error(f"❌ 启动失败: {e}")
        logger.exception(e)
        import traceback
        traceback.print_exc()
        input("\n按Enter键退出...")


if __name__ == '__main__':
    main()
