"""
动态ATR止损止盈回测引擎（模拟实盘逻辑）
用于验证动态风控在实盘环境中的表现
"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 🔧 关键优化：在导入agents之前，设置环境变量禁用实时数据获取
import os
os.environ['DISABLE_REALTIME_DATA'] = '1'

import pandas as pd
import numpy as np
from datetime import datetime
import json
import yaml
from loguru import logger

# 导入实盘系统的核心组件
from agents.multi_agent_system import MultiAgentSystem
from core.risk_controller import DailyRiskController

# 统一PnL计算
from core.pnl_calculator import calculate_pnl, calculate_pnl_with_costs


class DynamicATRBacktester:
    """动态ATR止损止盈回测引擎（匹配实盘逻辑）"""
    
    def __init__(self, initial_capital: float = 10000.0):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.positions = []  # 当前持仓列表
        self.trades = []  # 已完成交易历史
        self.equity_curve = []
        
        # 统计指标
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0.0
        self.total_loss = 0.0
        self.max_drawdown = 0.0
        self.peak_equity = initial_capital
        
        # 🔧 新增：风控状态
        self.max_positions = 3  # 最大同时持仓数
        self.max_drawdown_limit = 10.0  # 最大回撤限制（%）
        self.trading_stopped = False  # 是否因风控停止交易
        
        # 加载配置
        self.config = self._load_config()
        self.multi_agent_system = None
        self.risk_controller = None
        
        logger.info(f"✅ 动态ATR回测引擎初始化 - 初始资金: ${initial_capital:.2f}")
    
    def _load_config(self) -> dict:
        """加载配置文件"""
        config_dir = Path(__file__).parent.parent / 'config'
        config = {}
        
        mt5_config_path = config_dir / 'mt5_config.yaml'
        if mt5_config_path.exists():
            with open(mt5_config_path, 'r', encoding='utf-8') as f:
                mt5_data = yaml.safe_load(f)
                if mt5_data:
                    config['mt5'] = mt5_data
        
        risk_config_path = config_dir / 'risk_config.yaml'
        if risk_config_path.exists():
            with open(risk_config_path, 'r', encoding='utf-8') as f:
                risk_data = yaml.safe_load(f)
                if risk_data:
                    config['risk'] = risk_data
        
        logger.info(f"📋 配置加载完成: {list(config.keys())}")
        return config
    
    def initialize_agents(self):
        """初始化多智能体系统（禁用FundamentalAgent）"""
        try:
            logger.info("🔄 初始化多智能体系统...")
            
            full_config = {
                **self.config.get('mt5', {}),
                'risk': self.config.get('risk', {})
            }
            
            self.multi_agent_system = MultiAgentSystem(full_config)
            self.risk_controller = DailyRiskController(
                self.config.get('risk', {}),
                self.initial_capital
            )
            
            if self.multi_agent_system.initialize(self.risk_controller):
                logger.info("✅ 多智能体系统初始化成功")
                
                # 🔧 关键优化：完全禁用FundamentalAgent
                if hasattr(self.multi_agent_system, 'fundamental_agent'):
                    self.multi_agent_system.fundamental_agent = None
                    logger.info("⚡ FundamentalAgent已禁用（加速回测）")
            else:
                logger.error("❌ 多智能体系统初始化失败")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 初始化失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False
    
    def prepare_market_data(self, df, current_idx):
        """准备市场数据（匹配实盘格式）"""
        if current_idx < 100:
            return None
        
        recent_data = df.iloc[max(0, current_idx-100):current_idx+1].copy()
        recent_data = recent_data.fillna(method='ffill').fillna(method='bfill')
        
        market_data = {
            '4H': self._resample_data(recent_data, '4H'),
            '1H': self._resample_data(recent_data, '1H'),
            '5M': recent_data,
            'current_price': float(recent_data['close'].iloc[-1]),
            'account_info': {
                'balance': float(self.capital),
                'equity': float(self.capital),
                'margin': 0,
                'free_margin': float(self.capital)
            }
        }
        
        return market_data
    
    def _resample_data(self, df, timeframe):
        """将数据重采样到指定周期"""
        if df is None or len(df) == 0:
            return df
        try:
            resample_df = df.copy()
            if 'timestamp' in resample_df.columns:
                resample_df = resample_df.set_index('timestamp')
            
            resampled = resample_df.resample(timeframe).agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()
            return resampled.reset_index()
        except Exception as e:
            logger.warning(f"重采样失败 ({timeframe}): {e}")
            return df
    
    def execute_trade(self, decision, current_bar, point=0.01):
        """执行交易（模拟）- 使用动态ATR止损止盈"""
        if not decision or decision.decision.name == 'HOLD':
            return
        
        # 检查持仓数量限制
        active_positions = [p for p in self.positions if not p['closed']]
        if len(active_positions) >= self.max_positions:
            logger.debug(f"⚠️ 已达最大持仓数{self.max_positions}，跳过开仓")
            return
        
        # 检查风控熔断
        if self.trading_stopped:
            logger.warning("⚠️ 交易已因风控停止")
            return
        
        symbol = self.config.get('mt5', {}).get('symbol', 'XAUUSD')
        direction = decision.decision.name
        position_size = decision.position_size
        entry_price = current_bar['close']
        
        # 🔧 匹配实盘：使用RiskAgent计算动态止损止盈
        sl_tp_config = None
        atr_value = None
        
        # 尝试获取ATR值
        if 'atr' in current_bar and current_bar['atr'] > 0:
            atr_value = current_bar['atr']
        
        # 使用RiskAgent计算动态止损止盈
        if self.multi_agent_system and hasattr(self.multi_agent_system, 'risk_agent') and self.multi_agent_system.risk_agent:
            risk_agent = self.multi_agent_system.risk_agent
            
            # 🎯 获取连续亏损次数
            consecutive_losses = 0
            if self.risk_controller and hasattr(self.risk_controller, 'state'):
                consecutive_losses = self.risk_controller.state.get('consecutive_losses', 0)
            
            sl_tp_config = risk_agent.calculate_dynamic_stop_loss(
                current_price=entry_price,
                direction=direction,
                atr_value=atr_value,
                point=point,
                account_balance=self.capital,
                consecutive_losses=consecutive_losses
            )
            
            logger.info(f"📊 动态风控: SL={sl_tp_config['sl_points']}点, TP={sl_tp_config['tp_points']}点")
            if sl_tp_config.get('position_size'):
                logger.info(f"💰 建议仓位: {sl_tp_config['position_size']}手 (风险: ${sl_tp_config.get('risk_amount', 0):.2f})")
                # 使用RiskAgent建议的仓位（如果更小则采用）
                if sl_tp_config['position_size'] < position_size:
                    position_size = sl_tp_config['position_size']
                    logger.info(f"✅ 采用更保守的RiskAgent仓位: {position_size:.2f}手")
        
        # 计算止损止盈价格
        if sl_tp_config:
            sl_points = sl_tp_config['sl_points']
            tp_points = sl_tp_config['tp_points']
        else:
            # Fallback: 使用固定止损止盈
            sl_points = 600
            tp_points = 1200
            logger.warning("⚠️ RiskAgent未提供配置，使用默认固定止损止盈")
        
        if direction == 'BUY':
            sl_price = entry_price - sl_points * point
            tp_price = entry_price + tp_points * point
        else:
            sl_price = entry_price + sl_points * point
            tp_price = entry_price - tp_points * point
        
        position = {
            'ticket': len(self.trades) + 1,
            'symbol': symbol,
            'direction': direction,
            'volume': position_size,
            'entry_price': entry_price,
            'entry_time': current_bar['timestamp'],
            'sl': sl_price,
            'tp': tp_price,
            'sl_points': sl_points,
            'tp_points': tp_points,
            'closed': False,
            'exit_price': None,
            'exit_time': None,
            'profit': 0.0,
            'exit_reason': None
        }
        
        self.positions.append(position)
        
        logger.info(f"{'🟢' if direction == 'BUY' else '🔴'} 开仓: {direction} {position_size}手 @ {entry_price:.2f} | SL:{sl_price:.2f}({sl_points}点) TP:{tp_price:.2f}({tp_points}点)")
    
    def check_exit_conditions(self, current_bar, point=0.01):
        """检查平仓条件"""
        current_price = current_bar['close']
        
        for position in self.positions:
            if position['closed']:
                continue
            
            should_close = False
            exit_reason = None
            exit_price = current_price
            
            # 检查止损
            if position['direction'] == 'BUY':
                if current_price <= position['sl']:
                    should_close = True
                    exit_reason = 'STOP_LOSS'
                    exit_price = position['sl']
                elif current_price >= position['tp']:
                    should_close = True
                    exit_reason = 'TAKE_PROFIT'
                    exit_price = position['tp']
            else:  # SELL
                if current_price >= position['sl']:
                    should_close = True
                    exit_reason = 'STOP_LOSS'
                    exit_price = position['sl']
                elif current_price <= position['tp']:
                    should_close = True
                    exit_reason = 'TAKE_PROFIT'
                    exit_price = position['tp']
            
            if should_close:
                # 使用统一PnL计算器
                direction_lower = position['direction'].lower()
                pnl_result = calculate_pnl_with_costs(
                    entry_price=position['entry_price'],
                    exit_price=exit_price,
                    volume=position['volume'],
                    symbol=position.get('symbol', 'XAUUSD'),
                    direction=direction_lower,
                )
                profit = pnl_result['net_pnl']
                
                position['closed'] = True
                position['exit_price'] = exit_price
                position['exit_time'] = current_bar['timestamp']
                position['profit'] = profit
                position['exit_reason'] = exit_reason
                
                self.capital += profit
                self.trades.append(position.copy())
                
                # 更新统计
                self.total_trades += 1
                if profit > 0:
                    self.winning_trades += 1
                    self.total_profit += profit
                else:
                    self.losing_trades += 1
                    self.total_loss += abs(profit)
                
                # 更新风控状态
                if self.risk_controller:
                    trade_result = 'win' if profit > 0 else 'loss'
                    self.risk_controller.update_after_trade(trade_result, abs(profit))
                    
                    # 检查是否需要停止交易
                    risk_status = self.risk_controller.check_risk_status()
                    if risk_status.should_stop_trading:
                        self.trading_stopped = True
                        logger.warning(f"⚠️ 风控触发：{risk_status.message}")
                
                logger.info(f"{'✅' if profit > 0 else '❌'} 平仓: Ticket {position['ticket']} | {exit_reason} | 盈亏: ${profit:.2f} | 余额: ${self.capital:.2f}")
    
    def update_equity_curve(self, current_bar):
        """更新权益曲线"""
        total_profit = sum([p['profit'] for p in self.positions if p['closed']])
        floating_profit = 0.0
        
        for position in self.positions:
            if not position['closed']:
                current_price = current_bar['close']
                # 使用统一PnL计算器计算浮动盈亏
                direction_lower = position['direction'].lower()
                floating_result = calculate_pnl_with_costs(
                    entry_price=position['entry_price'],
                    exit_price=current_price,
                    volume=position['volume'],
                    symbol=position.get('symbol', 'XAUUSD'),
                    direction=direction_lower,
                    spread_points=0,  # 浮动盈亏不计点差
                )
                floating_profit += floating_result['net_pnl']
        
        equity = self.initial_capital + total_profit + floating_profit
        self.equity_curve.append({
            'timestamp': current_bar['timestamp'],
            'equity': equity,
            'balance': self.capital
        })
        
        # 更新峰值和回撤
        if equity > self.peak_equity:
            self.peak_equity = equity
        
        drawdown = (self.peak_equity - equity) / self.peak_equity * 100
        if drawdown > self.max_drawdown:
            self.max_drawdown = drawdown
    
    def run_backtest(self, data_file: str, start_idx: int = 10000):
        """运行回测"""
        logger.info("="*60)
        logger.info("开始动态ATR回测...")
        logger.info("="*60)
        
        # 加载数据
        df = pd.read_csv(data_file)
        logger.info(f"📊 加载数据: {len(df)} 根K线")
        
        # 初始化智能体
        if not self.initialize_agents():
            logger.error("❌ 智能体初始化失败")
            return None
        
        # 运行回测
        for i in range(start_idx, len(df)):
            current_bar = df.iloc[i]
            
            # 准备市场数据
            market_data = self.prepare_market_data(df, i)
            if market_data is None:
                continue
            
            # 检查平仓条件
            self.check_exit_conditions(current_bar)
            
            # 如果交易已停止，跳过分析
            if self.trading_stopped:
                continue
            
            # 运行多智能体分析
            decision = self.multi_agent_system.run_analysis_cycle(market_data)
            
            if decision and decision.decision.name != 'HOLD':
                logger.info(f"📊 第{i}根K线 - 决策: {decision.decision.name} (置信度: {decision.confidence:.2f})")
                self.execute_trade(decision, current_bar)
            
            # 更新权益曲线
            self.update_equity_curve(current_bar)
            
            # 进度显示
            if (i - start_idx) % 100 == 0:
                logger.info(f"⏳ 进度: {i - start_idx}/{len(df) - start_idx}")
        
        # 计算最终结果
        results = self.calculate_results()
        
        # 保存结果
        self.save_results(results)
        
        return results
    
    def calculate_results(self) -> dict:
        """计算回测结果"""
        win_rate = (self.winning_trades / self.total_trades * 100) if self.total_trades > 0 else 0
        profit_factor = (self.total_profit / self.total_loss) if self.total_loss > 0 else 0
        total_return = ((self.capital - self.initial_capital) / self.initial_capital * 100)
        
        results = {
            'initial_capital': self.initial_capital,
            'final_capital': self.capital,
            'total_return_pct': total_return,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'max_drawdown_pct': self.max_drawdown,
            'total_profit': self.total_profit,
            'total_loss': self.total_loss,
            'trading_stopped': self.trading_stopped,
            'timestamp': datetime.now().strftime('%Y%m%d_%H%M%S')
        }
        
        return results
    
    def save_results(self, results: dict):
        """保存回测结果"""
        results_dir = Path(__file__).parent / 'results'
        results_dir.mkdir(exist_ok=True)
        
        filename = f"dynamic_atr_strategy_{results['timestamp']}.json"
        filepath = results_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        logger.info(f"💾 结果已保存: {filepath}")
        
        # 打印总结
        logger.info("="*60)
        logger.info("回测总结")
        logger.info("="*60)
        logger.info(f"初始资金: ${results['initial_capital']:.2f}")
        logger.info(f"最终资金: ${results['final_capital']:.2f}")
        logger.info(f"总收益率: {results['total_return_pct']:.2f}%")
        logger.info(f"总交易数: {results['total_trades']}")
        logger.info(f"胜率: {results['win_rate']:.2f}%")
        logger.info(f"盈利因子: {results['profit_factor']:.2f}")
        logger.info(f"最大回撤: {results['max_drawdown_pct']:.2f}%")
        logger.info("="*60)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='动态ATR止损止盈回测')
    parser.add_argument('--data', type=str, default='data/XAUUSD_4H_training.csv',
                       help='数据文件路径')
    parser.add_argument('--capital', type=float, default=10000.0,
                       help='初始资金')
    parser.add_argument('--start-idx', type=int, default=10000,
                       help='起始索引')
    
    args = parser.parse_args()
    
    backtester = DynamicATRBacktester(initial_capital=args.capital)
    backtester.run_backtest(args.data, args.start_idx)


if __name__ == '__main__':
    main()
