"""
交易记录工具 - 自动记录每笔交易的完整数据

使用方法：
1. 在订单执行成功后调用 record_trade_execution()
2. 在订单平仓后调用 record_trade_closure()
"""

import json
import os
import logging
import portalocker
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

# 项目根目录: utils -> src -> project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

logger = logging.getLogger(__name__)


def record_trade_execution(order_data: Dict):
    """
    记录订单执行（入场）
    
    Args:
        order_data: {
            'ticket': 订单号,
            'symbol': 品种,
            'direction': 'BUY' or 'SELL',
            'entry_price': 入场价格,
            'volume': 手数,
            'sl': 止损价格,
            'tp': 止盈价格,
            'sl_points': 止损点数,
            'tp_points': 止盈点数,
            'entry_time': 入场时间,
            'entry_type': 入场类型,
            'confidence': 置信度,
            'atr_value': ATR值,
            'volatility_state': 波动率状态,
            'parameters_snapshot': 参数快照
        }
    """
    try:
        # 存储到临时文件，等待平仓时补充完整信息
        pending_file = PROJECT_ROOT / "data" / "performance" / "pending_trades.json"
        pending_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 加载待平仓交易
        pending_trades = {}
        if pending_file.exists():
            try:
                with open(pending_file, 'r', encoding='utf-8') as f:
                    portalocker.lock(f, portalocker.LOCK_SH)
                    pending_trades = json.load(f)
            except (json.JSONDecodeError, IOError, OSError):
                pending_trades = {}
        
        # 添加入场记录
        ticket = str(order_data.get('ticket'))
        pending_trades[ticket] = {
            **order_data,
            'entry_recorded_at': datetime.now().isoformat(),
            'status': 'OPEN'
        }
        
        # 保存
        with open(pending_file, 'w', encoding='utf-8') as f:
            portalocker.lock(f, portalocker.LOCK_EX)
            json.dump(pending_trades, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        
        logger.info(f"📝 记录订单执行: Ticket #{ticket} {order_data['direction']} @ {order_data['entry_price']}")
        
    except Exception as e:
        logger.error(f"❌ 记录订单执行失败: {e}")


def record_trade_closure(ticket: int, exit_data: Dict):
    """
    记录订单平仓（出场）
    
    Args:
        ticket: 订单号
        exit_data: {
            'exit_price': 出场价格,
            'profit': 盈亏金额,
            'profit_points': 盈亏点数,
            'exit_time': 出场时间,
            'commission': 佣金,
            'swap': 隔夜利息
        }
    """
    try:
        from src.utils.performance_monitor import PerformanceMonitor
        
        pending_file = PROJECT_ROOT / "data" / "performance" / "pending_trades.json"
        
        # 加载待平仓交易
        if not pending_file.exists():
            logger.warning(f"⚠️ 找不到待平仓交易记录: Ticket #{ticket}")
            return
        
        pending_trades = {}
        with open(pending_file, 'r', encoding='utf-8') as f:
            portalocker.lock(f, portalocker.LOCK_SH)
            pending_trades = json.load(f)
        
        ticket_str = str(ticket)
        if ticket_str not in pending_trades:
            logger.warning(f"⚠️ 未找到订单入场记录: Ticket #{ticket}")
            return
        
        # 获取入场数据
        entry_data = pending_trades[ticket_str]
        
        # 计算持仓时长
        entry_time = datetime.fromisoformat(entry_data['entry_time'])
        exit_time = datetime.fromisoformat(exit_data['exit_time'])
        holding_time = (exit_time - entry_time).total_seconds() / 60  # 分钟
        
        # 构建完整交易记录
        trade_record = {
            'ticket': ticket,
            'symbol': entry_data.get('symbol', 'XAUUSD'),
            'direction': entry_data.get('direction', 'UNKNOWN'),
            'entry_price': entry_data.get('entry_price', 0),
            'exit_price': exit_data.get('exit_price', 0),
            'volume': entry_data.get('volume', 0),
            'sl_points': entry_data.get('sl_points', 0),
            'tp_points': entry_data.get('tp_points', 0),
            'profit': exit_data.get('profit', 0),
            'profit_points': exit_data.get('profit_points', 0),
            'entry_time': entry_data.get('entry_time'),
            'exit_time': exit_data.get('exit_time'),
            'holding_time': round(holding_time, 1),
            'entry_type': entry_data.get('entry_type', 'unknown'),
            'confidence': entry_data.get('confidence', 0),
            'atr_value': entry_data.get('atr_value', 0),
            'volatility_state': entry_data.get('volatility_state', 'UNKNOWN'),
            'parameters': entry_data.get('parameters_snapshot', {})
        }
        
        # 记录到性能监测器
        monitor = PerformanceMonitor()
        monitor.record_trade(trade_record)
        
        # 从待平仓列表中移除
        del pending_trades[ticket_str]
        with open(pending_file, 'w', encoding='utf-8') as f:
            portalocker.lock(f, portalocker.LOCK_EX)
            json.dump(pending_trades, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        
        logger.info(f"✅ 记录交易完成: Ticket #{ticket} "
                   f"盈亏: ${exit_data.get('profit', 0):.2f} "
                   f"({exit_data.get('profit_points', 0)}点, "
                   f"持仓 {holding_time:.1f}分钟)")
        
    except Exception as e:
        logger.error(f"❌ 记录交易平仓失败: {e}", exc_info=True)


def get_pending_trades_count() -> int:
    """获取待平仓交易数量"""
    try:
        pending_file = PROJECT_ROOT / "data" / "performance" / "pending_trades.json"
        if not pending_file.exists():
            return 0
        
        with open(pending_file, 'r', encoding='utf-8') as f:
            portalocker.lock(f, portalocker.LOCK_SH)
            pending_trades = json.load(f)
        
        return len(pending_trades)
    except (json.JSONDecodeError, IOError, OSError):
        return 0
