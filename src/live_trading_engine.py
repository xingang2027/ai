"""
Self-Improving Agent 高级功能版 - MT5实盘模拟交易系统

功能：
1. 连接MT5模拟账户
2. 实时获取市场数据
3. Self-Improving Agent高级功能决策
4. 自动执行交易
5. 风险监控与管理
6. 实时监控与报告

作者：AI Trading System
创建日期：2026-04-30
"""

import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import time
import yaml
import numpy as np
import pandas as pd
from loguru import logger
import asyncio
import websockets
import json

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.mt5_connector import MT5Connector
from src.agents.self_improving_agent import SelfImprovingAgent
from src.agents.advanced_self_improving_features import AdvancedSelfImprovingFeatures
from src.core.risk_controller import DailyRiskController
from src.utils.logger import setup_logger


class LiveTradingEngine:
    """实盘交易引擎"""
    
    def __init__(self, config_file='config/mt5_demo_config.yaml'):
        """
        初始化交易引擎
        
        Args:
            config_file: 配置文件路径
        """
        print("\n" + "="*80)
        print("Self-Improving Agent 高级功能版 - MT5实盘模拟交易系统")
        print("="*80)
        
        # 加载配置
        self.config = self._load_config(config_file)
        
        # 初始化日志
        self._setup_logging()
        
        # 初始化组件
        self.mt5_connector = None
        self.agent = None
        self.advanced_features = None
        self.risk_controller = None
        
        # 交易状态
        self.is_running = False
        self.trade_count = 0
        self.daily_pnl = 0.0
        self.weekly_pnl = 0.0
        self.total_pnl = 0.0
        self.consecutive_losses = 0
        self.daily_high_watermark = 0.0
        self.weekly_high_watermark = 0.0
        
        # 性能追踪
        self.trades_log = []
        self.equity_curve = []
        self.performance_stats = {}
        
        # 自我改进系统状态
        self.sia_state = {
            'market_regime': 'unknown',
            'current_strategy': '未初始化',
            'strategy_score': 0.0,
            'learning_cycles': 0
        }
        
        # WebSocket监控
        self.ws_clients = set()
        self.ws_loop = None  # WebSocket事件循环引用
        
        print("\n[OK] 交易引擎初始化完成")
    
    def _load_config(self, config_file):
        """加载配置文件"""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            print(f"[OK] 配置文件加载成功: {config_file}")
            return config
        except Exception as e:
            logger.error(f"❌ 配置文件加载失败: {e}")
            raise
    
    def _setup_logging(self):
        """配置日志系统"""
        log_config = self.config.get('logging', {})
        log_level = log_config.get('level', 'INFO')
        log_file = log_config.get('log_file', 'logs/live_trading_{time}.log')
        
        # 清除默认处理器
        logger.remove()
        
        # 控制台输出
        logger.add(
            sys.stderr,
            level=log_level,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
        )
        
        # 文件输出
        logger.add(
            log_file,
            rotation=log_config.get('rotation', '1 day'),
            retention=log_config.get('retention', '30 days'),
            level=log_level,
            encoding='utf-8'
        )
        
        logger.info("✅ 日志系统配置完成")
    
    def initialize_components(self):
        """初始化所有组件"""
        print("\n[步骤1] 初始化MT5连接器...")
        mt5_config = self.config.get('mt5', {})
        self.mt5_connector = MT5Connector(mt5_config)
        
        # 连接MT5
        if not self._connect_mt5():
            raise Exception("MT5连接失败")
        
        print("\n[步骤2] 初始化Self-Improving Agent...")
        self.agent = SelfImprovingAgent()
        logger.info("✅ Self-Improving Agent 初始化完成")
        
        print("\n[步骤3] 初始化高级功能模块...")
        self.advanced_features = AdvancedSelfImprovingFeatures()
        logger.info("✅ 高级功能模块初始化完成")
        
        print("\n[步骤4] 初始化风险控制器...")
        risk_config = self.config.get('risk_management', {})
        # DailyRiskController需要initial_capital参数
        initial_capital = 10000.0  # 默认初始资金
        self.risk_controller = DailyRiskController({'daily': risk_config}, initial_capital=initial_capital)
        logger.info("✅ 风险控制器初始化完成")
        
        print("\n[OK] 所有组件初始化完成")
    
    def _connect_mt5(self):
        """连接MT5终端"""
        try:
            import MetaTrader5 as mt5
            
            # 检查MT5是否已安装
            if not hasattr(mt5, 'initialize'):
                logger.error("❌ MetaTrader5库未正确安装")
                return False
            
            # 尝试连接
            if not mt5.initialize():
                error_code = mt5.last_error()
                logger.error(f"❌ MT5初始化失败: {error_code}")
                return False
            
            # 检查账户信息
            account_info = mt5.account_info()
            if account_info is None:
                logger.error("❌ 无法获取账户信息")
                return False
            
            logger.info(f"✅ MT5连接成功")
            logger.info(f"   账户: {account_info.login}")
            logger.info(f"   服务器: {account_info.server}")
            logger.info(f"   余额: ${account_info.balance:.2f}")
            logger.info(f"   净值: ${account_info.equity:.2f}")
            logger.info(f"   杠杆: 1:{account_info.leverage}")
            
            # 保存初始高水位
            self.daily_high_watermark = account_info.balance
            self.weekly_high_watermark = account_info.balance
            
            return True
            
        except Exception as e:
            logger.error(f"❌ MT5连接异常: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def check_risk_limits(self, account_info):
        """
        检查风险限制
        
        Returns:
            bool: 是否可以继续交易
        """
        risk_config = self.config.get('risk_management', {})
        
        balance = account_info.balance
        equity = account_info.equity
        
        # 检查每日亏损限制
        daily_loss_limit_pct = risk_config.get('daily_loss_limit_pct', 5.0)
        daily_loss = (equity - self.daily_high_watermark) / self.daily_high_watermark * 100
        
        if daily_loss < -daily_loss_limit_pct:
            logger.warning(f"⚠️ 触及每日亏损限制: {daily_loss:.2f}% < -{daily_loss_limit_pct}%")
            return False
        
        # 检查每周亏损限制
        weekly_loss_limit_pct = risk_config.get('weekly_loss_limit_pct', 10.0)
        weekly_loss = (equity - self.weekly_high_watermark) / self.weekly_high_watermark * 100
        
        if weekly_loss < -weekly_loss_limit_pct:
            logger.warning(f"⚠️ 触及每周亏损限制: {weekly_loss:.2f}% < -{weekly_loss_limit_pct}%")
            return False
        
        # 检查最大回撤限制
        max_drawdown_limit_pct = risk_config.get('max_drawdown_limit_pct', 15.0)
        current_drawdown = (self.daily_high_watermark - equity) / self.daily_high_watermark * 100
        
        if current_drawdown > max_drawdown_limit_pct:
            logger.warning(f"⚠️ 触及最大回撤限制: {current_drawdown:.2f}% > {max_drawdown_limit_pct}%")
            return False
        
        # 检查连续亏损
        consecutive_losses_stop = risk_config.get('consecutive_losses_stop', 5)
        if self.consecutive_losses >= consecutive_losses_stop:
            logger.warning(f"⚠️ 连续亏损次数达到限制: {self.consecutive_losses} >= {consecutive_losses_stop}")
            return False
        
        # 检查最低余额
        min_balance = risk_config.get('min_account_balance', 1000.0)
        if balance < min_balance:
            logger.warning(f"⚠️ 账户余额低于最低要求: ${balance:.2f} < ${min_balance:.2f}")
            return False
        
        return True
    
    def get_market_data(self):
        """获取实时市场数据"""
        try:
            import MetaTrader5 as mt5
            
            symbol = self.config['mt5']['symbol']
            
            # 获取最新K线数据（H1周期，最近100根）
            rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, 100)
            
            if rates is None or len(rates) == 0:
                logger.warning(f"⚠️ 无法获取 {symbol} 的K线数据")
                return None
            
            # 转换为DataFrame
            df = pd.DataFrame(rates)
            
            # 调试：输出实际列名
            logger.debug(f"📊 MT5返回的原始列名: {df.columns.tolist()}")
            
            # DooTechnology服务器返回的是 bid/ask 数据，需要转换为 OHLC
            actual_cols = df.columns.tolist()
            
            if 'close' not in actual_cols and 'bid' in actual_cols:
                logger.info("🔄 检测到 bid/ask 数据格式，转换为标准 OHLC...")
                
                # 使用 (bid + ask) / 2 作为中间价
                mid_price = (df['bid'] + df['ask']) / 2
                
                # 创建标准 OHLC DataFrame
                df_standard = pd.DataFrame()
                df_standard['time'] = df['time']
                df_standard['open'] = mid_price  # 简化：用中间价作为开盘价
                df_standard['high'] = df[['bid', 'ask']].max(axis=1)  # 最高价取bid和ask的最大值
                df_standard['low'] = df[['bid', 'ask']].min(axis=1)   # 最低价取bid和ask的最小值
                df_standard['close'] = mid_price  # 收盘价用中间价
                df_standard['tick_volume'] = df['volume'] if 'volume' in df.columns else 0
                df_standard['spread'] = df['ask'] - df['bid']  # 点差
                df_standard['real_volume'] = df.get('volume_real', 0).values if 'volume_real' in df.columns else 0
                
                df = df_standard
                logger.info("✅ 数据转换完成")
            
            # 转换时间戳
            if 'time' in df.columns:
                df['time'] = pd.to_datetime(df['time'], unit='s')
            
            # 验证最终列名
            required_cols = ['time', 'open', 'high', 'low', 'close', 'tick_volume']
            missing = [col for col in required_cols if col not in df.columns]
            if missing:
                logger.error(f"❌ 仍然缺少必需的列: {missing}")
                logger.error(f"   当前列名: {df.columns.tolist()}")
                return None
            
            # 获取当前价格
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                logger.warning(f"⚠️ 无法获取 {symbol} 的实时报价")
                return None
            
            market_data = {
                'candles': df,
                'current_price': tick.bid,
                'bid': tick.bid,
                'ask': tick.ask,
                'spread': tick.ask - tick.bid,
                'timestamp': datetime.now()
            }
            
            return market_data
            
        except Exception as e:
            logger.error(f"❌ 获取市场数据失败: {e}")
            return None
    
    def generate_trading_signal(self, market_data):
        """
        生成交易信号（使用Self-Improving Agent高级功能）
        
        Args:
            market_data: 市场数据
        
        Returns:
            dict: 交易信号
        """
        try:
            # 步骤1: Self-Improving Agent分析
            agent_result = self.agent.analyze(market_data=market_data)
            
            # 保存自我改进系统状态
            self.sia_state = {
                'market_regime': agent_result.get('market_regime', 'unknown'),
                'current_strategy': agent_result.get('strategy_name', '未初始化'),
                'strategy_score': agent_result.get('selected_strategy_score', 0.0),
                'learning_cycles': len(getattr(self.agent, 'evolution_log', []))
            }
            
            # 步骤2: 如果有基础信号，使用高级功能优化入场点
            signal_type = agent_result.get('signal_type', 'HOLD')
            
            if signal_type in ['BUY', 'SELL']:
                # 调用入场点优化
                entry_optimization = self.advanced_features.optimize_entry_point(
                    market_data=market_data,
                    signal_type=signal_type
                )
                
                # 检查置信度
                confidence_threshold = self.config['self_improving_agent']['entry_optimization']['confidence_threshold']
                
                if entry_optimization['confidence'] >= confidence_threshold:
                    # 信号有效，返回优化后的结果
                    signal = {
                        'type': signal_type,
                        'confidence': entry_optimization['confidence'],
                        'entry_price': entry_optimization.get('optimal_entry_price', market_data['current_price']),
                        'stop_loss': entry_optimization.get('suggested_stop_loss'),
                        'take_profit': entry_optimization.get('suggested_take_profit'),
                        'reasoning': entry_optimization.get('reasoning', ''),
                        'optimization_details': entry_optimization
                    }
                    
                    logger.info(f"📊 交易信号生成: {signal_type} (置信度: {entry_optimization['confidence']:.2%})")
                    return signal
                else:
                    logger.info(f"⚠️ 信号置信度不足: {entry_optimization['confidence']:.2%} < {confidence_threshold:.2%}")
                    return {'type': 'HOLD', 'reason': '低置信度'}
            else:
                return {'type': 'HOLD', 'reason': agent_result.get('reasoning', '')}
                
        except Exception as e:
            logger.error(f"❌ 生成交易信号失败: {e}")
            import traceback
            traceback.print_exc()
            return {'type': 'HOLD', 'reason': f'错误: {str(e)}'}
    
    def execute_trade(self, signal, market_data):
        """
        执行交易
        
        Args:
            signal: 交易信号
            market_data: 市场数据
        
        Returns:
            bool: 交易是否成功
        """
        try:
            import MetaTrader5 as mt5
            
            symbol = self.config['mt5']['symbol']
            trading_config = self.config.get('trading', {})
            strategy_params = self.config['self_improving_agent']['strategy_params']
            
            # 检查是否允许交易
            if not self._is_trading_allowed():
                logger.warning("⚠️ 当前不允许交易")
                return False
            
            # 计算仓位大小
            lot_size = self._calculate_position_size(signal, market_data)
            
            if lot_size <= 0:
                logger.warning("⚠️ 计算的仓位大小为0或负数")
                return False
            
            # 准备订单参数
            if signal['type'] == 'BUY':
                order_type = mt5.ORDER_TYPE_BUY
                price = market_data['ask']
                sl_price = price - strategy_params['stop_loss_points'] * 0.01
                tp_price = price + strategy_params['take_profit_points'] * 0.01
            else:  # SELL
                order_type = mt5.ORDER_TYPE_SELL
                price = market_data['bid']
                sl_price = price + strategy_params['stop_loss_points'] * 0.01
                tp_price = price - strategy_params['take_profit_points'] * 0.01
            
            # 构建订单请求
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": lot_size,
                "type": order_type,
                "price": price,
                "sl": sl_price,
                "tp": tp_price,
                "deviation": 20,
                "magic": 123456,
                "comment": f"SIA-{signal['type']}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # 发送订单
            logger.info(f"📤 发送订单: {signal['type']} {lot_size}手 @ {price:.2f}")
            logger.info(f"   止损: {sl_price:.2f}, 止盈: {tp_price:.2f}")
            
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"❌ 订单执行失败: {result.comment} (代码: {result.retcode})")
                return False
            
            logger.info(f"✅ 订单执行成功!")
            logger.info(f"   订单号: {result.order}")
            logger.info(f"   成交价: {result.price:.2f}")
            logger.info(f"   手数: {result.volume}")
            
            # 记录交易
            self.trade_count += 1
            trade_record = {
                'timestamp': datetime.now(),
                'order_id': result.order,
                'type': signal['type'],
                'entry_price': result.price,
                'volume': result.volume,
                'sl': sl_price,
                'tp': tp_price,
                'signal_confidence': signal['confidence']
            }
            self.trades_log.append(trade_record)
            
            # 广播WebSocket消息
            self._broadcast_trade_update(trade_record)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 执行交易异常: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _is_trading_allowed(self):
        """检查是否允许交易"""
        import MetaTrader5 as mt5
        
        # 检查交易时间
        trading_hours = self.config['trading'].get('trading_hours', {})
        if trading_hours:
            current_hour = datetime.now().hour
            start_hour = int(trading_hours['start'].split(':')[0])
            end_hour = int(trading_hours['end'].split(':')[0])
            
            if not (start_hour <= current_hour < end_hour):
                return False
        
        # 检查持仓数量
        positions = mt5.positions_get()
        if positions:
            max_positions = self.config['trading'].get('max_open_positions', 3)
            if len(positions) >= max_positions:
                logger.warning(f"⚠️ 持仓数已达上限: {len(positions)} >= {max_positions}")
                return False
        
        return True
    
    def _calculate_position_size(self, signal, market_data):
        """计算仓位大小"""
        try:
            import MetaTrader5 as mt5
            
            account_info = mt5.account_info()
            if account_info is None:
                return 0.0
            
            balance = account_info.balance
            risk_pct = self.config['trading'].get('risk_per_trade_pct', 2.0)
            strategy_params = self.config['self_improving_agent']['strategy_params']
            
            # 基于风险的仓位计算
            risk_amount = balance * (risk_pct / 100.0)
            stop_loss_points = strategy_params['stop_loss_points']
            
            # 黄金每点价值约$1（0.01手）
            point_value = 1.0
            stop_loss_distance = stop_loss_points * point_value
            
            # 计算手数
            lot_size = risk_amount / stop_loss_distance
            
            # 应用策略参数中的仓位调整
            base_lot = strategy_params.get('position_size', 0.07)
            lot_size = lot_size * (base_lot / 0.07)  # 归一化调整
            
            # 限制在最小和最大范围内
            min_lot = self.config['trading'].get('initial_lot_size', 0.01)
            max_lot = self.config['trading'].get('max_lot_size', 0.10)
            
            lot_size = max(min_lot, min(max_lot, lot_size))
            
            # 四舍五入到2位小数
            lot_size = round(lot_size, 2)
            
            return lot_size
            
        except Exception as e:
            logger.error(f"❌ 计算仓位失败: {e}")
            return 0.01  # 默认最小仓位
    
    def update_performance_stats(self):
        """更新性能统计"""
        try:
            import MetaTrader5 as mt5
            
            account_info = mt5.account_info()
            if account_info is None:
                return
            
            current_equity = account_info.equity
            current_balance = account_info.balance
            
            # 更新高水位
            if current_balance > self.daily_high_watermark:
                self.daily_high_watermark = current_balance
            if current_balance > self.weekly_high_watermark:
                self.weekly_high_watermark = current_balance
            
            # 计算盈亏
            self.total_pnl = current_balance - 10000.0  # 假设初始资金$10,000
            
            # 记录权益曲线
            self.equity_curve.append({
                'timestamp': datetime.now(),
                'balance': current_balance,
                'equity': current_equity,
                'total_pnl': self.total_pnl
            })
            
            # 更新性能统计
            self.performance_stats = {
                'trade_count': self.trade_count,
                'total_pnl': self.total_pnl,
                'current_balance': current_balance,
                'current_equity': current_equity,
                'daily_high_watermark': self.daily_high_watermark,
                'weekly_high_watermark': self.weekly_high_watermark,
                'consecutive_losses': self.consecutive_losses,
                'timestamp': datetime.now().isoformat(),
                # 自我改进系统状态
                'sia_state': self.sia_state
            }
            
            # 广播WebSocket消息
            self._broadcast_performance_update(self.performance_stats)
            
        except Exception as e:
            logger.error(f"❌ 更新性能统计失败: {e}")
    
    async def _websocket_handler(self, websocket):
        """WebSocket处理器（websockets >= 14.0 新API）"""
        self.ws_clients.add(websocket)
        logger.info(f"🔌 WebSocket客户端连接: {websocket.remote_address}")
        
        try:
            # 发送初始连接确认
            init_message = json.dumps({
                'type': 'connection_established',
                'data': {
                    'message': '成功连接到Self-Improving Agent实盘监控系统',
                    'timestamp': datetime.now().isoformat()
                }
            })
            await websocket.send(init_message)
            logger.info("✅ 已发送初始连接消息")
            
            # 发送当前性能统计
            if self.performance_stats:
                perf_message = json.dumps({
                    'type': 'performance_update',
                    'data': self.performance_stats
                }, default=str)
                await websocket.send(perf_message)
                logger.info("✅ 已发送初始性能数据")
            
            # 保持连接活跃
            while True:
                try:
                    # 等待客户端消息或超时
                    message = await asyncio.wait_for(websocket.recv(), timeout=30)
                    # 处理客户端消息（如果需要）
                except asyncio.TimeoutError:
                    # 发送心跳
                    heartbeat = json.dumps({
                        'type': 'heartbeat',
                        'data': {'timestamp': datetime.now().isoformat()}
                    })
                    await websocket.send(heartbeat)
        except websockets.exceptions.ConnectionClosed:
            logger.info("🔌 WebSocket连接正常关闭")
        except Exception as e:
            logger.error(f"❌ WebSocket异常: {e}")
        finally:
            self.ws_clients.discard(websocket)
            logger.info(f"🔌 WebSocket客户端断开: {websocket.remote_address}")
    
    def _broadcast_trade_update(self, trade_record):
        """广播交易更新"""
        if not self.ws_clients:
            return
        
        message = json.dumps({
            'type': 'trade_update',
            'data': {
                'timestamp': trade_record['timestamp'].isoformat(),
                'order_id': trade_record['order_id'],
                'type': trade_record['type'],
                'entry_price': trade_record['entry_price'],
                'volume': trade_record['volume']
            }
        }, default=str)
        
        asyncio.create_task(self._send_to_clients(message))
    
    def _broadcast_performance_update(self, stats):
        """广播性能更新（线程安全版本）"""
        if not self.ws_clients:
            return
        
        message = json.dumps({
            'type': 'performance_update',
            'data': stats
        }, default=str)
        
        # 在WebSocket服务器的事件循环中执行异步任务
        if hasattr(self, 'ws_loop') and self.ws_loop:
            try:
                asyncio.run_coroutine_threadsafe(
                    self._send_to_clients(message),
                    self.ws_loop
                )
            except Exception as e:
                logger.debug(f"WebSocket广播失败: {e}")
        else:
            logger.debug("⚠️ WebSocket事件循环未就绪，跳过广播")
    
    async def _send_to_clients(self, message):
        """发送消息给所有客户端"""
        if self.ws_clients:
            # 创建副本以避免在迭代过程中集合被修改
            clients = self.ws_clients.copy()
            for client in clients:
                try:
                    await client.send(message)
                except Exception as e:
                    logger.debug(f"发送消息到客户端失败: {e}")
                    # 移除失败的客户端
                    self.ws_clients.discard(client)
    
    async def start_websocket_server(self):
        """启动WebSocket服务器"""
        monitoring_config = self.config.get('monitoring', {})
        if not monitoring_config.get('enable_websocket', False):
            return
        
        port = monitoring_config.get('websocket_port', 8765)
        
        logger.info(f"🌐 启动WebSocket服务器 (端口: {port})")
        
        async with websockets.serve(self._websocket_handler, "localhost", port):
            await asyncio.Future()  # 永久运行
    
    def run_periodic_tasks(self):
        """执行周期性任务"""
        now = datetime.now()
        
        # 贝叶斯优化（每24小时）
        optimization_interval = self.config['self_improving_agent']['bayesian_optimization']['optimization_interval_hours']
        if now.hour == 0 and now.minute < 5:  # 每天午夜执行
            logger.info("🔄 执行贝叶斯超参数优化...")
            # TODO: 实现定期优化逻辑
        
        # 深度评估（每12小时）
        evaluation_interval = self.config['self_improving_agent']['deep_evaluation']['evaluation_interval_hours']
        if now.hour in [0, 12] and now.minute < 5:  # 每天0点和12点执行
            logger.info("📊 执行深度策略评估...")
            # TODO: 实现定期评估逻辑
        
        # 性能报告（每24小时）
        report_interval = self.config['monitoring']['performance_report']['report_interval_hours']
        if now.hour == 23 and now.minute == 59:  # 每天23:59生成报告
            logger.info("📈 生成每日性能报告...")
            self._generate_daily_report()
    
    def _generate_daily_report(self):
        """生成每日性能报告"""
        try:
            report = {
                'date': datetime.now().strftime('%Y-%m-%d'),
                'trade_count': self.trade_count,
                'total_pnl': self.total_pnl,
                'performance_stats': self.performance_stats,
                'trades_today': [t for t in self.trades_log if t['timestamp'].date() == datetime.now().date()]
            }
            
            # 保存到文件
            output_dir = self.config['monitoring']['performance_report']['output_dir']
            os.makedirs(output_dir, exist_ok=True)
            
            report_file = f"{output_dir}/daily_report_{datetime.now().strftime('%Y%m%d')}.json"
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False, default=str)
            
            logger.info(f"✅ 每日报告已保存: {report_file}")
            
        except Exception as e:
            logger.error(f"❌ 生成每日报告失败: {e}")
    
    def start(self):
        """启动实盘交易系统"""
        print("\n" + "="*80)
        print("🚀 启动Self-Improving Agent 实盘模拟交易系统")
        print("="*80)
        
        try:
            # 初始化组件
            self.initialize_components()
            
            # 启动WebSocket服务器（后台线程）
            monitoring_config = self.config.get('monitoring', {})
            if monitoring_config.get('enable_websocket', False):
                import threading
                
                def run_ws_server():
                    """在独立线程中运行WebSocket服务器"""
                    try:
                        # 创建新的事件循环并保存引用
                        loop = asyncio.new_event_loop()
                        self.ws_loop = loop  # 保存事件循环引用供广播使用
                        asyncio.set_event_loop(loop)
                        loop.run_until_complete(self.start_websocket_server())
                    except Exception as e:
                        logger.error(f"WebSocket服务器异常: {e}")
                
                ws_thread = threading.Thread(target=run_ws_server, daemon=True)
                ws_thread.start()
                
                # 等待WebSocket服务器启动
                import time
                time.sleep(2)
                
                logger.info("✅ WebSocket监控服务器已启动")
            
            self.is_running = True
            logger.info("✅ 实盘交易系统启动成功！")
            logger.info("📊 开始实时监控市场...")
            
            # 主循环
            check_interval = 60  # 每分钟检查一次
            
            while self.is_running:
                try:
                    # 获取账户信息
                    import MetaTrader5 as mt5
                    account_info = mt5.account_info()
                    
                    if account_info is None:
                        logger.warning("⚠️ 无法获取账户信息，等待重试...")
                        time.sleep(check_interval)
                        continue
                    
                    # 检查风险限制
                    if not self.check_risk_limits(account_info):
                        logger.warning("⚠️ 触及风险限制，暂停交易")
                        time.sleep(check_interval * 10)  # 暂停10分钟
                        continue
                    
                    # 获取市场数据
                    market_data = self.get_market_data()
                    
                    if market_data is None:
                        logger.warning("⚠️ 无法获取市场数据，等待重试...")
                        time.sleep(check_interval)
                        continue
                    
                    # 生成交易信号
                    signal = self.generate_trading_signal(market_data)
                    
                    # 执行交易（如果有信号）
                    if signal['type'] in ['BUY', 'SELL']:
                        success = self.execute_trade(signal, market_data)
                        
                        if success:
                            if signal['type'] == 'BUY':
                                self.consecutive_losses = 0  # 重置连续亏损计数
                            # 注意：实际应该等待平仓结果再更新连续亏损
                    else:
                        logger.info(f"💤 无交易信号: {signal.get('reason', '')}")
                    
                    # 更新性能统计
                    self.update_performance_stats()
                    
                    # 执行周期性任务
                    self.run_periodic_tasks()
                    
                    # 显示状态
                    self._display_status(account_info)
                    
                    # 等待下一次检查
                    time.sleep(check_interval)
                    
                except KeyboardInterrupt:
                    logger.info("\n🛑 用户中断，正在停止系统...")
                    break
                except Exception as e:
                    logger.error(f"❌ 主循环异常: {e}")
                    import traceback
                    traceback.print_exc()
                    time.sleep(check_interval * 2)  # 出错后等待更长时间
            
        except Exception as e:
            logger.error(f"❌ 系统启动失败: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.shutdown()
    
    def _display_status(self, account_info):
        """显示当前状态"""
        print("\n" + "-"*80)
        print(f"📊 系统状态 [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]")
        print("-"*80)
        print(f"  账户余额:     ${account_info.balance:.2f}")
        print(f"  账户净值:     ${account_info.equity:.2f}")
        print(f"  总盈亏:       ${self.total_pnl:.2f}")
        print(f"  交易次数:     {self.trade_count}")
        print(f"  连续亏损:     {self.consecutive_losses}")
        print(f"  当前价格:     ${account_info.bid:.2f}" if hasattr(account_info, 'bid') else "")
        print("-"*80)
    
    def shutdown(self):
        """关闭系统"""
        logger.info("\n🛑 正在关闭系统...")
        
        self.is_running = False
        
        # 保存最终性能数据
        try:
            final_stats = {
                'shutdown_time': datetime.now().isoformat(),
                'total_trades': self.trade_count,
                'total_pnl': self.total_pnl,
                'final_performance': self.performance_stats,
                'all_trades': self.trades_log,
                'equity_curve': self.equity_curve
            }
            
            output_file = f"data/performance/final_stats_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            os.makedirs('data/performance', exist_ok=True)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(final_stats, f, indent=2, ensure_ascii=False, default=str)
            
            logger.info(f"✅ 最终统计数据已保存: {output_file}")
            
        except Exception as e:
            logger.error(f"❌ 保存最终数据失败: {e}")
        
        # 断开MT5连接
        try:
            import MetaTrader5 as mt5
            mt5.shutdown()
            logger.info("✅ MT5连接已断开")
        except:
            pass
        
        logger.info("✅ 系统已安全关闭")


def main():
    """主函数"""
    # 创建交易引擎
    engine = LiveTradingEngine(config_file='config/mt5_demo_config.yaml')
    
    # 启动系统
    engine.start()


if __name__ == '__main__':
    main()
if __name__ == '__main__':
    main()
