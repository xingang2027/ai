"""
实盘策略历史数据回测
使用与实盘完全相同的多智能体系统进行回测

功能：
1. 加载真实历史K线数据
2. 使用MultiAgentSystem生成信号（与实盘一致）
3. 模拟订单执行（市价单/限价单）
4. 计算完整绩效指标
5. 生成详细报告

作者：AI Trading System
日期：2026-04-09
"""

import sys
from pathlib import Path
# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import yaml
from loguru import logger

# 导入实盘系统的核心组件
from agents.multi_agent_system import MultiAgentSystem
from core.risk_controller import DailyRiskController
from core.position_manager import initialize_partial_tp_manager, get_partial_tp_manager

# 统一PnL计算
from core.pnl_calculator import calculate_pnl, calculate_pnl_with_costs


class LiveStrategyBacktester:
    """
    实盘策略回测引擎
    
    使用与api_real_mt5.py完全相同的多智能体系统
    """
    
    def __init__(self, initial_capital: float = 10000.0):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        
        # 持仓和交易记录
        self.positions = []  # 当前持仓列表
        self.trades = []  # 已完成交易列表
        self.equity_curve = []  # 权益曲线
        
        # 统计指标
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0.0
        self.total_loss = 0.0
        self.max_drawdown = 0.0
        self.peak_equity = initial_capital
        
        # 加载配置
        self.config = self._load_config()
        
        # 初始化多智能体系统
        self.multi_agent_system = None
        self.risk_controller = None
        self.partial_tp_manager = None
        
        logger.info(f"✅ 实盘策略回测引擎初始化 - 初始资金: ${initial_capital:.2f}")
    
    def _load_config(self) -> dict:
        """加载配置文件"""
        config_dir = Path(__file__).parent / 'config'
        
        config = {}
        
        # 加载MT5配置
        mt5_config_path = config_dir / 'mt5_config.yaml'
        if mt5_config_path.exists():
            with open(mt5_config_path, 'r', encoding='utf-8') as f:
                config['mt5'] = yaml.safe_load(f)
        
        # 加载风控配置
        risk_config_path = config_dir / 'risk_config.yaml'
        if risk_config_path.exists():
            with open(risk_config_path, 'r', encoding='utf-8') as f:
                config['risk'] = yaml.safe_load(f)
        
        # 加载交易配置
        trading_config_path = config_dir / 'trading_config.yaml'
        if trading_config_path.exists():
            with open(trading_config_path, 'r', encoding='utf-8') as f:
                config['strategy'] = yaml.safe_load(f)
        
        logger.info(f"📋 配置加载完成: {list(config.keys())}")
        return config
    
    def initialize_agents(self):
        """初始化多智能体系统"""
        try:
            logger.info("🔄 初始化多智能体系统...")
            
            # 合并配置
            full_config = {
                **self.config.get('mt5', {}),
                'risk': self.config.get('risk', {})
            }
            
            # 创建多智能体系统
            self.multi_agent_system = MultiAgentSystem(full_config)
            
            # 初始化风控控制器
            self.risk_controller = DailyRiskController(
                self.config.get('risk', {}),
                self.initial_capital
            )
            
            # 初始化多智能体系统
            if self.multi_agent_system.initialize(self.risk_controller):
                logger.info("✅ 多智能体系统初始化成功")
            else:
                logger.error("❌ 多智能体系统初始化失败")
                return False
            
            # 初始化分批止盈管理器
            try:
                self.partial_tp_manager = initialize_partial_tp_manager(
                    self.config,
                    None,  # mt5_connector (回测中不需要)
                    None   # adaptive_tp_manager
                )
                if self.partial_tp_manager:
                    logger.info("✅ 分批止盈管理器初始化成功")
            except Exception as e:
                logger.warning(f"⚠️ 分批止盈管理器初始化失败: {e}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 智能体系统初始化失败: {e}", exc_info=True)
            return False
    
    def load_historical_data(self, data_path: str) -> pd.DataFrame:
        """
        加载历史K线数据
        
        Args:
            data_path: CSV文件路径
            
        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """
        logger.info(f"📂 加载历史数据: {data_path}")
        
        df = pd.read_csv(data_path)
        
        # 确保有时间列
        if 'timestamp' not in df.columns and 'time' in df.columns:
            df.rename(columns={'time': 'timestamp'}, inplace=True)
        
        # 转换时间格式
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.sort_values('timestamp').reset_index(drop=True)
        
        logger.info(f"✅ 数据加载完成: {len(df)} 根K线")
        logger.info(f"   时间范围: {df['timestamp'].iloc[0]} ~ {df['timestamp'].iloc[-1]}")
        
        return df
    
    def prepare_market_data(self, df: pd.DataFrame, current_idx: int) -> dict:
        """
        准备市场数据（供多智能体系统使用）
        
        Args:
            df: 完整K线数据
            current_idx: 当前K线索引
            
        Returns:
            market_data字典
        """
        # 获取不同周期的数据
        # 假设是4H数据，我们需要模拟1H和5M数据
        # 这里简化处理，使用4H数据作为主要数据源
        
        current_bar = df.iloc[current_idx]
        
        # 获取最近100根K线用于技术分析
        lookback = min(100, current_idx + 1)
        recent_data = df.iloc[max(0, current_idx - lookback + 1):current_idx + 1].copy()
        
        market_data = {
            '4H': self._resample_data(recent_data, '4H'),
            '1H': self._resample_data(recent_data, '1H'),
            '5M': recent_data,  # 5M as base（简化：使用相同数据）
            'current_price': {
                'bid': current_bar['close'],
                'ask': current_bar['close'],
                'last': current_bar['close']
            },
            'account_info': {
                'balance': self.capital,
                'equity': self.capital,
                'margin': 0,
                'free_margin': self.capital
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
        """
        执行交易（模拟）
        
        Args:
            decision: MultiAgentDecision对象
            current_bar: 当前K线数据
            point: 点值（XAUUSD通常为0.01）
        """
        if not decision or decision.decision.name == 'HOLD':
            return
        
        symbol = self.config.get('mt5', {}).get('symbol', 'XAUUSD')
        direction = decision.decision.name  # 'BUY' or 'SELL'
        position_size = decision.position_size
        
        # 获取当前价格
        entry_price = current_bar['close']
        
        # 使用RiskAgent计算动态止损止盈
        sl_price = None
        tp_price = None
        
        if self.multi_agent_system and hasattr(self.multi_agent_system, 'risk_agent'):
            risk_agent = self.multi_agent_system.risk_agent
            
            # 计算ATR（基于完整K线数据）
            atr_value = self._calculate_atr_from_df()
            
            sl_tp_config = risk_agent.calculate_dynamic_stop_loss(
                current_price=entry_price,
                direction=direction,
                atr_value=atr_value,
                point=point,
                account_balance=self.capital,
                consecutive_losses=self.risk_controller.state.get('consecutive_losses', 0) if self.risk_controller else 0
            )
            
            if sl_tp_config:
                if direction == 'BUY':
                    sl_price = entry_price - sl_tp_config['sl_points'] * point
                    tp_price = entry_price + sl_tp_config['tp_points'] * point
                else:
                    sl_price = entry_price + sl_tp_config['sl_points'] * point
                    tp_price = entry_price - sl_tp_config['tp_points'] * point
                
                logger.debug(f"📊 动态风控: SL={sl_tp_config['sl_points']}点, TP={sl_tp_config['tp_points']}点")
        
        # 如果没有动态风控，使用默认值
        if sl_price is None:
            default_sl_points = 600
            default_tp_points = 1200
            if direction == 'BUY':
                sl_price = entry_price - default_sl_points * point
                tp_price = entry_price + default_tp_points * point
            else:
                sl_price = entry_price + default_sl_points * point
                tp_price = entry_price - default_tp_points * point
        
        # 创建持仓记录
        position = {
            'ticket': len(self.trades) + 1,
            'symbol': symbol,
            'direction': direction,
            'volume': position_size,
            'entry_price': entry_price,
            'entry_time': current_bar['timestamp'],
            'sl': sl_price,
            'tp': tp_price,
            'closed': False,
            'exit_price': None,
            'exit_time': None,
            'profit': 0.0,
            'exit_reason': None
        }
        
        self.positions.append(position)
        
        logger.info(f"{'🟢' if direction == 'BUY' else '🔴'} 开仓: {direction} {position_size}手 @ {entry_price:.2f}")
        logger.info(f"   止损: {sl_price:.2f} | 止盈: {tp_price:.2f}")
    
    def check_exit_conditions(self, current_bar, point=0.01):
        """
        检查平仓条件
        
        Args:
            current_bar: 当前K线
            point: 点值
        """
        current_price = current_bar['close']
        current_time = current_bar['timestamp']
        
        for pos in self.positions:
            if pos['closed']:
                continue
            
            direction = pos['direction']
            sl = pos['sl']
            tp = pos['tp']
            
            # 检查止损
            if direction == 'BUY' and current_price <= sl:
                self._close_position(pos, current_price, current_time, 'STOP_LOSS')
            elif direction == 'SELL' and current_price >= sl:
                self._close_position(pos, current_price, current_time, 'STOP_LOSS')
            
            # 检查止盈
            elif direction == 'BUY' and current_price >= tp:
                self._close_position(pos, current_price, current_time, 'TAKE_PROFIT')
            elif direction == 'SELL' and current_price <= tp:
                self._close_position(pos, current_price, current_time, 'TAKE_PROFIT')
    
    def _close_position(self, position, exit_price, exit_time, reason):
        """平仓"""
        position['closed'] = True
        position['exit_price'] = exit_price
        position['exit_time'] = exit_time
        position['exit_reason'] = reason
        
        # 使用统一PnL计算器
        symbol = position.get('symbol', 'XAUUSD')
        direction_lower = position['direction'].lower()
        pnl_result = calculate_pnl_with_costs(
            entry_price=position['entry_price'],
            exit_price=exit_price,
            volume=position['volume'],
            symbol=symbol,
            direction=direction_lower,
        )
        profit = pnl_result['net_pnl']
        
        position['profit'] = profit
        
        # 更新资金
        self.capital += profit
        
        # 更新统计
        self.total_trades += 1
        if profit > 0:
            self.winning_trades += 1
            self.total_profit += profit
        else:
            self.losing_trades += 1
            self.total_loss += abs(profit)
        
        # 更新峰值和回撤
        if self.capital > self.peak_equity:
            self.peak_equity = self.capital
        
        drawdown = (self.peak_equity - self.capital) / self.peak_equity * 100
        if drawdown > self.max_drawdown:
            self.max_drawdown = drawdown
        
        # 记录交易
        self.trades.append(position)
        
        # 更新风控状态
        if self.risk_controller:
            self.risk_controller.update_equity(self.capital)
            if profit < 0:
                # 记录亏损
                pass  # RiskController会自动跟踪
        
        logger.info(f"{'📉' if profit < 0 else '📈'} 平仓: {position['direction']} | "
                   f"盈亏: ${profit:.2f} | 原因: {reason}")
    
    def _calculate_atr_from_df(self, period=14):
        """从DataFrame计算ATR（真实计算）"""
        if not hasattr(self, 'current_df') or self.current_df is None or len(self.current_df) < period + 1:
            return 20.0  # fallback
        try:
            df = self.current_df
            high = df['high'].values
            low = df['low'].values
            close = df['close'].values
            
            tr = np.maximum(
                high[1:] - low[1:],
                np.maximum(
                    abs(high[1:] - close[:-1]),
                    abs(low[1:] - close[:-1])
                )
            )
            atr = np.mean(tr[-period:])
            return float(atr) if not np.isnan(atr) else 20.0
        except Exception as e:
            logger.warning(f"ATR计算失败: {e}")
            return 20.0
    
    def run_backtest(self, data_path: str, start_idx: int = 100):
        """
        运行回测
        
        Args:
            data_path: 历史数据文件路径
            start_idx: 开始回测的索引（需要足够的数据计算指标）
        """
        logger.info("="*70)
        logger.info("🚀 开始实盘策略回测")
        logger.info("="*70)
        
        # 1. 初始化智能体系统
        if not self.initialize_agents():
            logger.error("❌ 智能体系统初始化失败，回测终止")
            return
        
        # 2. 加载历史数据
        df = self.load_historical_data(data_path)
        self.current_df = df  # 保存df引用供ATR计算使用
        
        if len(df) <= start_idx:
            logger.error(f"❌ 数据量不足: {len(df)} <= {start_idx}")
            return
        
        logger.info(f"\n📊 回测参数:")
        logger.info(f"   数据量: {len(df)} 根K线")
        logger.info(f"   回测区间: {df.iloc[start_idx]['timestamp']} ~ {df.iloc[-1]['timestamp']}")
        logger.info(f"   初始资金: ${self.initial_capital:.2f}")
        
        # 3. 逐根K线回测
        total_bars = len(df) - start_idx
        logger.info(f"\n🔄 开始回测 ({total_bars} 根K线)...\n")
        
        for i in range(start_idx, len(df)):
            current_bar = df.iloc[i]
            
            # 准备市场数据
            market_data = self.prepare_market_data(df, i)
            
            # 检查平仓条件
            self.check_exit_conditions(current_bar)
            
            # 生成交易信号
            try:
                decision = self.multi_agent_system.run_analysis_cycle(market_data)
                
                if decision and decision.decision.name != 'HOLD':
                    logger.info(f"\n🎯 第{i}根K线 - 决策: {decision.decision.name} "
                              f"(置信度: {decision.confidence:.2f})")
                    
                    # 执行交易
                    self.execute_trade(decision, current_bar)
            
            except Exception as e:
                logger.warning(f"⚠️ K线{i}分析失败: {e}")
                continue
            
            # 记录权益曲线
            self.equity_curve.append({
                'index': i,
                'timestamp': current_bar['timestamp'],
                'equity': self.capital
            })
            
            # 进度显示
            if (i - start_idx + 1) % 100 == 0:
                progress = (i - start_idx + 1) / total_bars * 100
                logger.info(f"   进度: {progress:.1f}% ({i - start_idx + 1}/{total_bars})")
        
        # 4. 强制平掉所有未平仓头寸
        logger.info("\n📋 回测结束，强制平仓...")
        last_bar = df.iloc[-1]
        for pos in self.positions:
            if not pos['closed']:
                self._close_position(pos, last_bar['close'], last_bar['timestamp'], 'END_OF_TEST')
        
        # 5. 计算并输出结果
        self._print_results()
        
        # 6. 保存结果
        self.save_results()
    
    def _print_results(self):
        """打印回测结果"""
        logger.info("\n" + "="*70)
        logger.info("📊 回测结果汇总")
        logger.info("="*70)
        
        # 资金表现
        final_capital = self.capital
        net_profit = final_capital - self.initial_capital
        total_return = (net_profit / self.initial_capital) * 100
        
        logger.info(f"\n💰 资金表现:")
        logger.info(f"  初始资金:     ${self.initial_capital:.2f}")
        logger.info(f"  最终资金:     ${final_capital:.2f}")
        logger.info(f"  净收益:       ${net_profit:.2f}")
        logger.info(f"  总收益率:     {total_return:.2f}%")
        
        # 交易统计
        win_rate = (self.winning_trades / self.total_trades * 100) if self.total_trades > 0 else 0
        avg_profit = (self.total_profit / self.winning_trades) if self.winning_trades > 0 else 0
        avg_loss = (self.total_loss / self.losing_trades) if self.losing_trades > 0 else 0
        profit_factor = (self.total_profit / self.total_loss) if self.total_loss > 0 else 0
        
        logger.info(f"\n📈 交易统计:")
        logger.info(f"  总交易数:     {self.total_trades}")
        logger.info(f"  盈利交易:     {self.winning_trades}")
        logger.info(f"  亏损交易:     {self.losing_trades}")
        logger.info(f"  胜率:         {win_rate:.2f}%")
        logger.info(f"  平均盈利:     ${avg_profit:.2f}")
        logger.info(f"  平均亏损:     ${avg_loss:.2f}")
        logger.info(f"  盈利因子:     {profit_factor:.2f}")
        
        # 风险指标
        logger.info(f"\n⚠️  风险指标:")
        logger.info(f"  最大回撤:     {self.max_drawdown:.2f}%")
        
        # 计算夏普比率（简化版）
        if len(self.equity_curve) > 1:
            returns = [self.equity_curve[i]['equity'] / self.equity_curve[i-1]['equity'] - 1 
                      for i in range(1, len(self.equity_curve))]
            if returns:
                avg_return = np.mean(returns)
                std_return = np.std(returns)
                sharpe_ratio = (avg_return / std_return * np.sqrt(252)) if std_return > 0 else 0
                logger.info(f"  夏普比率:     {sharpe_ratio:.2f}")
        
        logger.info("="*70)
    
    def save_results(self):
        """保存回测结果"""
        results = {
            'initial_capital': self.initial_capital,
            'final_capital': self.capital,
            'net_profit': self.capital - self.initial_capital,
            'total_return_pct': (self.capital - self.initial_capital) / self.initial_capital * 100,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'win_rate': (self.winning_trades / self.total_trades * 100) if self.total_trades > 0 else 0,
            'total_profit': self.total_profit,
            'total_loss': self.total_loss,
            'profit_factor': (self.total_profit / self.total_loss) if self.total_loss > 0 else 0,
            'max_drawdown_pct': self.max_drawdown,
            'trades': [
                {
                    'ticket': t['ticket'],
                    'direction': t['direction'],
                    'entry_price': t['entry_price'],
                    'exit_price': t['exit_price'],
                    'volume': t['volume'],
                    'profit': t['profit'],
                    'exit_reason': t['exit_reason'],
                    'entry_time': str(t['entry_time']),
                    'exit_time': str(t['exit_time'])
                }
                for t in self.trades
            ],
            'equity_curve': self.equity_curve
        }
        
        # 保存为JSON
        output_dir = Path(__file__).parent / 'backtest' / 'results'
        output_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = output_dir / f'live_strategy_backtest_{timestamp}.json'
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        logger.info(f"\n💾 回测结果已保存: {output_file}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='实盘策略回测')
    parser.add_argument('--data', type=str, required=True, help='历史数据CSV文件路径')
    parser.add_argument('--capital', type=float, default=10000.0, help='初始资金')
    parser.add_argument('--start-idx', type=int, default=100, help='开始回测的索引')
    
    args = parser.parse_args()
    
    # 创建回测引擎
    backtester = LiveStrategyBacktester(initial_capital=args.capital)
    
    # 运行回测
    backtester.run_backtest(args.data, start_idx=args.start_idx)


if __name__ == '__main__':
    main()
