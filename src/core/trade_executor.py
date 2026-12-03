"""
交易执行器
独立的交易执行模块，与信号生成逻辑解耦

作者：AI Trading System
创建日期：2026-07-04
"""

from datetime import datetime
from typing import Dict, Optional

try:
    from loguru import logger
except ImportError:
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class TradeExecutor:
    """
    交易执行器
    负责执行交易订单
    """
    
    def __init__(self, mt5_connector, risk_manager, signal_filter, config: Dict = None):
        """
        初始化交易执行器
        
        Args:
            mt5_connector: MT5连接器实例
            risk_manager: 风险管理器实例
            signal_filter: 信号过滤器实例
            config: 配置字典
        """
        self.mt5_connector = mt5_connector
        self.risk_manager = risk_manager
        self.signal_filter = signal_filter
        self.config = config or {}
        
        # 交易记录
        self.trade_log = []
        
        # WebSocket广播回调
        self.broadcast_callback = None
        
        logger.info("✅ TradeExecutor 初始化完成")
    
    def set_broadcast_callback(self, callback):
        """设置广播回调"""
        self.broadcast_callback = callback
    
    def execute(self, signal: Dict, market_data: Dict) -> bool:
        """
        执行交易
        
        Args:
            signal: 交易信号
            market_data: 市场数据
            
        Returns:
            bool: 是否执行成功
        """
        try:
            import MetaTrader5 as mt5
            
            symbol = self.config.get('mt5', {}).get('symbol', 'XAUUSD')
            trading_config = self.config.get('trading', {})
            strategy_params = self.config.get('self_improving_agent', {}).get('strategy_params', {})
            
            # 1. 检查信号类型
            signal_type = signal.get('type')
            if signal_type not in ['BUY', 'SELL']:
                logger.info("ℹ️ 非交易信号，跳过执行")
                return False
            
            # 2. 获取账户信息
            account_info = mt5.account_info()
            if account_info is None:
                logger.error("❌ 无法获取账户信息")
                return False
            
            # 3. 风控检查
            risk_passed, risk_reasons = self.risk_manager.check_all_conditions(
                signal=signal,
                market_data=market_data,
                account_info={
                    'balance': account_info.balance,
                    'equity': account_info.equity,
                    'margin': account_info.margin,
                    'margin_free': account_info.margin_free
                }
            )
            
            if not risk_passed:
                logger.warning(f"⚠️ 风控检查失败: {risk_reasons}")
                return False
            
            # 4. 信号过滤
            filter_result = self.signal_filter.filter(signal, market_data)
            if filter_result['result'] == 'BLOCKED':
                logger.warning(f"⚠️ 信号被过滤: {filter_result['reason']}")
                return False
            
            # 5. 计算仓位大小
            lot_size = self.risk_manager.calculate_position_size(
                account_info={
                    'balance': account_info.balance,
                    'equity': account_info.equity
                },
                signal=signal,
                market_data=market_data
            )
            
            if lot_size <= 0:
                logger.warning("⚠️ 计算的仓位大小为0或负数")
                return False
            
            # 6. 准备订单参数
            if signal_type == 'BUY':
                order_type = mt5.ORDER_TYPE_BUY
                price = market_data.get('ask', market_data.get('current_price', 0))
                if not signal.get('stop_loss'):
                    sl_price = price - strategy_params.get('stop_loss_points', 50) * 0.01
                else:
                    sl_price = signal['stop_loss']
                if not signal.get('take_profit'):
                    tp_price = price + strategy_params.get('take_profit_points', 100) * 0.01
                else:
                    tp_price = signal['take_profit']
            else:  # SELL
                order_type = mt5.ORDER_TYPE_SELL
                price = market_data.get('bid', market_data.get('current_price', 0))
                if not signal.get('stop_loss'):
                    sl_price = price + strategy_params.get('stop_loss_points', 50) * 0.01
                else:
                    sl_price = signal['stop_loss']
                if not signal.get('take_profit'):
                    tp_price = price - strategy_params.get('take_profit_points', 100) * 0.01
                else:
                    tp_price = signal['take_profit']
            
            # 7. 构建订单请求
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
                "volume": lot_size,
                "type": order_type,
                "price": price,
                "sl": sl_price,
                "tp": tp_price,
                "deviation": trading_config.get('deviation', 20),
                "magic": trading_config.get('magic', 123456),
                "comment": f"SIA-{signal_type}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # 8. 发送订单
            logger.info(f"📤 发送订单: {signal_type} {lot_size}手 @ {price:.2f}")
            logger.info(f"   止损: {sl_price:.2f}, 止盈: {tp_price:.2f}")
            
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"❌ 订单执行失败: {result.comment} (代码: {result.retcode})")
                return False
            
            logger.info(f"✅ 订单执行成功!")
            logger.info(f"   订单号: {result.order}")
            logger.info(f"   成交价: {result.price:.2f}")
            logger.info(f"   手数: {result.volume}")
            
            # 9. 记录交易
            trade_record = {
                'timestamp': datetime.now(),
                'order_id': result.order,
                'type': signal_type,
                'entry_price': result.price,
                'volume': result.volume,
                'sl': sl_price,
                'tp': tp_price,
                'signal_confidence': signal.get('confidence', 0),
                'entry_time': datetime.now()
            }
            self.trade_log.append(trade_record)
            
            # 10. 更新风控状态
            self.risk_manager.update_trade_result(is_profit=True, profit_amount=0)
            
            # 11. 广播交易更新
            if self.broadcast_callback:
                self.broadcast_callback(trade_record)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 执行交易异常: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def get_trade_log(self) -> list:
        """获取交易记录"""
        return self.trade_log
    
    def close_position(self, order_id: int = None, symbol: str = None) -> bool:
        """
        平仓
        
        Args:
            order_id: 订单ID（可选）
            symbol: 交易品种（可选）
            
        Returns:
            bool: 是否成功平仓
        """
        try:
            import MetaTrader5 as mt5
            
            positions = mt5.positions_get()
            if not positions:
                logger.warning("⚠️ 没有持仓")
                return False
            
            target_position = None
            
            # 根据订单ID查找
            if order_id:
                for pos in positions:
                    if pos.ticket == order_id:
                        target_position = pos
                        break
            # 根据品种查找
            elif symbol:
                for pos in positions:
                    if pos.symbol == symbol:
                        target_position = pos
                        break
            # 默认平第一个
            else:
                target_position = positions[0]
            
            if not target_position:
                logger.error("❌ 未找到目标持仓")
                return False
            
            # 构建平仓订单
            if target_position.type == mt5.POSITION_TYPE_BUY:
                order_type = mt5.ORDER_TYPE_SELL
                price = mt5.symbol_info_tick(target_position.symbol).bid
            else:
                order_type = mt5.ORDER_TYPE_BUY
                price = mt5.symbol_info_tick(target_position.symbol).ask
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": target_position.symbol,
                "volume": target_position.volume,
                "type": order_type,
                "position": target_position.ticket,
                "price": price,
                "deviation": 20,
                "magic": 123456,
                "comment": "SIA-Close",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"❌ 平仓失败: {result.comment} (代码: {result.retcode})")
                return False
            
            logger.info(f"✅ 平仓成功! 订单号: {result.order}, 成交价: {result.price:.2f}")
            
            # 记录平仓
            trade_record = {
                'timestamp': datetime.now(),
                'order_id': result.order,
                'type': 'CLOSE',
                'entry_price': target_position.price_open,
                'exit_price': result.price,
                'volume': result.volume,
                'profit': result.price - target_position.price_open if target_position.type == mt5.POSITION_TYPE_BUY else target_position.price_open - result.price,
                'exit_time': datetime.now()
            }
            self.trade_log.append(trade_record)
            
            # 更新风控状态
            profit_amount = trade_record['profit'] * trade_record['volume'] * 10  # 黄金每手每点$10
            self.risk_manager.update_trade_result(
                is_profit=profit_amount > 0,
                profit_amount=profit_amount
            )
            
            if self.broadcast_callback:
                self.broadcast_callback(trade_record)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 平仓异常: {e}")
            return False
