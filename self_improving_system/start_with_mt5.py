"""
🔌 Self-Improving WebSocket启动器 - 集成MT5真实数据源

功能：
1. 连接MT5获取实时K线数据
2. 每30秒运行一次分析周期
3. 推送真实的市场状态和策略信号到前端
"""

import sys
import os
import threading
import time
from loguru import logger
from datetime import datetime, timezone, timedelta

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


def fetch_mt5_data(connector, symbol='XAUUSD.s', timeframe='H1', bars=100):
    """
    从 MT5获取实时K线数据
    
    Args:
        connector: MT5连接器实例（仅用于检查连接状态）
        symbol: 交易品种
        timeframe: 时间框架 (M1, M5, M15, M30, H1, H4, D1)
        bars: K线数量
        
    Returns:
        dict: 市场数据字典，包含ohlcv等信息
    """
    try:
        # ✅ 修复：完全重置MT5，确保干净的会话
        logger.info("🔄 完全重置MT5...")
        
        # 先断开所有连接
        if connector and hasattr(connector, 'connected') and connector.connected:
            logger.info("⚠️ 断开MT5Connector连接...")
            # MT5Connector没有disconnect方法，直接shutdown
        
        mt5.shutdown()
        time.sleep(0.5)  # ✅ 修复：等待0.5秒（根据之前的修复经验）
        
        # 重新初始化MT5
        if not mt5.initialize():
            logger.error("❌ MT5初始化失败")
            return None
        
        # ✅ 关键修复：重新登录账户（使用connector保存的账户信息）
        account_info = connector.current_account if connector else None
        if account_info:
            login = account_info.get('login')
            password = account_info.get('password')
            server = account_info.get('server')
            
            if login and server:
                logger.info(f"🔐 重新登录: {login}@{server}")
                authorized = mt5.login(int(login), password, server)
                if not authorized:
                    logger.warning(f"⚠️ 登录失败: {mt5.last_error()}")
                    logger.warning("⚠️ 继续使用当前会话")
                else:
                    logger.info("✅ 重新登录成功")
        else:
            logger.warning("⚠️ 无账户信息，使用未登录状态")
        
        logger.info("✅ MT5重置完成")
        
        # ✅ 新增：自动检测正确的品种名称
        actual_symbol = symbol
        
        # 首先尝试直接使用传入的品种名称
        logger.info(f"🔍 尝试品种: {actual_symbol}")
        
        # 如果品种不存在，尝试自动检测后缀
        symbol_info = mt5.symbol_info(actual_symbol)
        if symbol_info is None:
            logger.warning(f"⚠️ 品种{actual_symbol}不存在，尝试自动检测...")
            
            # 获取所有可用品种
            all_symbols = mt5.symbols_get()
            if all_symbols:
                symbol_names = [s.name for s in all_symbols]
                
                # 查找包含XAU或GOLD的品种
                base_name = symbol.replace('.s', '').replace('.', '')
                matching_symbols = [s for s in symbol_names if base_name.upper() in s.upper()]
                
                if matching_symbols:
                    actual_symbol = matching_symbols[0]
                    logger.info(f"✅ 找到匹配品种: {actual_symbol}")
                else:
                    logger.error(f"❌ 未找到匹配的品种，可用品种示例: {symbol_names[:20]}")
                    return None
            else:
                logger.error("❌ 无法获取品种列表")
                return None
        
        logger.info(f"🔍 最终使用品种: {actual_symbol}")
        
        # ✅ 确保品种已选择并可见
        if not mt5.symbol_select(actual_symbol, True):
            logger.error(f"❌ 无法选择品种{actual_symbol}: {mt5.last_error()}")
            return None
        
        # 验证品种信息
        symbol_info = mt5.symbol_info(actual_symbol)
        if symbol_info is None:
            logger.error(f"❌ 品种{actual_symbol}不存在")
            return None
        
        logger.info(f"✅ 品种信息: {symbol_info.name}, 点值: {symbol_info.point}, 可见: {symbol_info.visible}")
        
        # ✅ 检查当前账户信息
        account_info = mt5.account_info()
        if account_info:
            logger.info(f"🔍 当前账户: {account_info.login}@{account_info.server}")
        else:
            logger.warning("⚠️ 无法获取账户信息")
        
        # ✅ 关键修复：检查品种是否在Market Watch中
        symbols = mt5.symbols_get()
        if symbols:
            symbol_names = [s.name for s in symbols]
            if actual_symbol not in symbol_names:
                logger.error(f"❌ 品种{actual_symbol}不在可用品种列表中")
                logger.info(f"📋 可用品种示例: {symbol_names[:10]}")
                return None
            logger.info(f"✅ 品种{actual_symbol}在Market Watch中")
        
        # 映射时间框架
        tf_map = {
            'M1': mt5.TIMEFRAME_M1,
            'M5': mt5.TIMEFRAME_M5,
            'M15': mt5.TIMEFRAME_M15,
            'M30': mt5.TIMEFRAME_M30,
            'H1': mt5.TIMEFRAME_H1,
            'H4': mt5.TIMEFRAME_H4,
            'D1': mt5.TIMEFRAME_D1
        }
        
        tf = tf_map.get(timeframe, mt5.TIMEFRAME_H1)
        
        # ✅ 关键修复：打印详细的调试信息
        logger.info(f"🔍 准备获取K线数据: {actual_symbol} {timeframe} {bars}根")
        logger.info(f"🔍 MT5终端状态: connected={mt5.terminal_info().connected if mt5.terminal_info() else 'N/A'}")
        
        # ✅ 修复：先检查品种是否存在
        symbol_info = mt5.symbol_info(actual_symbol)
        if symbol_info is None:
            logger.error(f"❌ 品种{actual_symbol}不存在，请检查品种名称")
            return None
        
        # ✅ 确保品种可见
        if not symbol_info.visible:
            logger.info(f"⚠️ {actual_symbol}不可见，尝试启用...")
            if not mt5.symbol_select(actual_symbol, True):
                logger.error(f"❌ 无法启用{actual_symbol}")
                return None
        
        # ✅ 尝试多种方法获取K线数据
        rates = None
        
        # ✅ 先测试：尝试获取1根K线，检查返回的数据类型
        logger.info("🔍 测试获取1根K线...")
        test_rates = mt5.copy_rates_from_pos(actual_symbol, tf, 0, 1)
        if test_rates is not None and len(test_rates) > 0:
            logger.info(f"🔍 测试数据字段: {test_rates.dtype.names}")
            if 'open' in test_rates.dtype.names:
                logger.info("✅ 测试成功：返回的是K线数据")
            else:
                logger.warning("⚠️ 测试失败：返回的是tick数据而非K线数据")
                logger.warning("⚠️ 这可能是MT5Connector连接导致的副作用")
        
        # 方法1: copy_rates_from_pos
        try:
            rates = mt5.copy_rates_from_pos(actual_symbol, tf, 0, bars)
            if rates is not None and len(rates) > 0 and 'open' in rates.dtype.names:
                logger.info(f"✅ 使用copy_rates_from_pos成功获取K线数据")
            else:
                rates = None
        except Exception as e:
            logger.warning(f"⚠️ copy_rates_from_pos失败: {e}")
            rates = None
        
        # 方法2: copy_rates_range (如果方法1失败)
        if rates is None or len(rates) == 0 or 'open' not in rates.dtype.names:
            logger.info("⚠️ copy_rates_from_pos返回tick数据，尝试copy_rates_range...")
            date_to = datetime.now()
            date_from = date_to - timedelta(hours=bars)  # 根据bars数量计算时间范围
            
            try:
                rates = mt5.copy_rates_range(actual_symbol, tf, date_from, date_to)
                if rates is not None and len(rates) > 0:
                    logger.info(f"✅ 使用copy_rates_range成功获取{len(rates)}根K线")
                else:
                    rates = None
            except Exception as e:
                logger.warning(f"⚠️ copy_rates_range失败: {e}")
                rates = None
        
        if rates is None or len(rates) == 0:
            logger.error(f"❌ 无法获取{symbol}的{timeframe}数据")
            return None
        
        # ✅ 调试：打印返回的数据结构
        logger.info(f"🔍 MT5返回数据类型: {type(rates)}, 长度: {len(rates)}")
        if len(rates) > 0:
            logger.info(f"🔍 第一条数据字段: {rates.dtype.names}")
            logger.info(f"🔍 第一条数据示例: {rates[0]}")
        
        # 转换为DataFrame
        import pandas as pd
        df = pd.DataFrame(rates)
        
        # ✅ 修复：MT5返回的是'tick_volume'，需要重命名为'volume'
        if 'tick_volume' in df.columns and 'volume' not in df.columns:
            df.rename(columns={'tick_volume': 'volume'}, inplace=True)
        
        # 检查是否有必要的列
        required_cols = ['time', 'open', 'high', 'low', 'close', 'volume']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            logger.error(f"❌ MT5返回的数据缺少必要列: {missing_cols}，可用列: {df.columns.tolist()}")
            return None
        
        df['time'] = pd.to_datetime(df['time'], unit='s')
        
        # 构建市场数据字典
        market_data = {
            'symbol': symbol,
            'timeframe': timeframe,
            'data': df,
            'latest_price': df['close'].iloc[-1],
            'timestamp': datetime.now().isoformat(),
            'bars_count': len(df)
        }
        
        logger.info(f"✅ 获取到{len(df)}根{symbol} {timeframe}K线 | 最新价格: {df['close'].iloc[-1]:.2f}")
        
        return market_data
        
    except Exception as e:
        logger.error(f"❌ 获取MT5数据失败: {e}", exc_info=True)
        return None


def main():
    """主函数"""
    
    logger.info("="*60)
    logger.info("🚀 Self-Improving System WebSocket 启动中...")
    logger.info("✅ 已集成MT5真实数据源")
    logger.info("="*60)
    
    try:
        # ✅ 初始化MT5连接器
        mt5_connector = None
        if MT5_AVAILABLE:
            try:
                logger.info("正在连接MT5...")
                config = {
                    'auto_login': {
                        'enabled': True,
                        'login': 89010170,  # 请修改为您的MT5账号
                        'password': '',      # 请修改为您的MT5密码
                        'server': 'DooTechnology-Live'  # 请修改为您的服务器
                    },
                    'symbol': 'XAUUSD.s'  # ✅ 修复：使用正确的品种名称
                }
                
                mt5_connector = MT5Connector(config)
                success = mt5_connector.connect()
                
                if success:
                    logger.info("✅ MT5连接成功")
                else:
                    logger.warning("⚠️ MT5连接失败，将使用模拟数据")
                    mt5_connector = None
            except Exception as e:
                logger.error(f"❌ MT5初始化失败: {e}")
                mt5_connector = None
        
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
        system = SelfImprovingStrategySystem(symbol='XAUUSD.s', config=config)  # ✅ 修复：使用带后缀的品种名称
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
                    
                    # ✅ 从MT5获取真实市场数据
                    market_data = None
                    if mt5_connector and mt5_connector.connected:
                        raw_data = fetch_mt5_data(
                            mt5_connector, 
                            symbol='XAUUSD.s',  # ✅ 使用正确的品种名称
                            timeframe='H1',
                            bars=100
                        )
                        
                        # ✅ 转换为策略期望的格式: {'5M': DataFrame}
                        if raw_data and 'data' in raw_data:
                            market_data = {
                                '5M': raw_data['data'],  # 策略需要'M5'键
                                'H1': raw_data['data'],  # 也提供H1数据
                                'latest_price': raw_data['latest_price'],
                                'symbol': raw_data['symbol']
                            }
                            logger.info(f"✅ 市场数据已转换 | 最新价格: ${raw_data['latest_price']:.2f}")
                    
                    # 运行分析周期（会触发市场状态和策略切换推送）
                    result = system.run_analysis_cycle(market_data=market_data)
                    
                    if result['success']:
                        logger.info(f"✅ 分析完成 | 策略: {result.get('strategy_id')} | 状态: {result.get('market_regime')}")
                        
                        # ✅ 推送策略切换事件
                        if ws_server and result.get('strategy_id'):
                            try:
                                ws_server.emit_strategy_switch(
                                    strategy_id=result['strategy_id'],
                                    market_regime=result.get('market_regime', 'unknown')
                                )
                                logger.info(f"📡 已推送策略切换: {result['strategy_id']}")
                            except Exception as e:
                                logger.warning(f"⚠️ 策略切换推送失败: {e}")
                        
                        # ✅ 推送真实的市场状态
                        if ws_server and result.get('market_regime'):
                            try:
                                ws_server.emit_market_state_update(
                                    regime=result['market_regime'],
                                    confidence=result.get('regime_confidence', 0.5),
                                    features={}
                                )
                                logger.info(f"📡 已推送市场状态: {result['market_regime']}")
                            except Exception as e:
                                logger.warning(f"⚠️ 市场状态推送失败: {e}")
                        
                        # ✅ 推送真实的策略信号
                        if ws_server and result.get('signal'):
                            try:
                                signal = result['signal']
                                # ✅ 提取信号类型（字符串）
                                signal_type = signal.get('signal_type', 'HOLD') if isinstance(signal, dict) else str(signal)
                                
                                signal_data = {
                                    'type': 'signal_update',
                                    'signal': signal_type,  # ✅ 使用字符串而非对象
                                    'confidence': signal.get('confidence', 0.5) if isinstance(signal, dict) else 0.5,
                                    'strategy_id': result.get('strategy_id'),
                                    'price': market_data['latest_price'] if market_data else 0,
                                    'timestamp': datetime.now().isoformat()
                                }
                                ws_server.socketio.emit('signal_update', signal_data)
                                logger.info(f"📡 已推送策略信号: {signal_type} (置信度: {signal_data['confidence']:.2f})")
                            except Exception as e:
                                logger.warning(f"⚠️ 策略信号推送失败: {e}")
                    else:
                        logger.warning(f"⚠️ 分析失败: {result.get('reason')}")
                    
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
        logger.info(f"🌐 前端页面: http://localhost:8080/unified_monitoring_dashboard.html")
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
