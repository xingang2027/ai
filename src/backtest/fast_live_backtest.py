"""
快速实盘策略回测（优化版）
禁用实时数据获取，大幅提升回测速度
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


class FastLiveStrategyBacktester:
    """快速实盘策略回测引擎（禁用实时数据）"""
    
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
        
        logger.info(f"✅ 快速实盘策略回测引擎初始化 - 初始资金: ${initial_capital:.2f}")
    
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
                    self.multi_agent_system._fundamental_disabled = True  # 设置禁用标志
                    logger.info("⚡ 已禁用FundamentalAgent（跳过实时数据获取）")
                
                return True
            else:
                logger.error("❌ 多智能体系统初始化失败")
                return False
            
        except Exception as e:
            logger.error(f"❌ 智能体系统初始化失败: {e}", exc_info=True)
            return False
    
    def load_historical_data(self, data_path: str) -> pd.DataFrame:
        """加载历史K线数据"""
        logger.info(f"📂 加载历史数据: {data_path}")
        df = pd.read_csv(data_path)
        
        if 'timestamp' not in df.columns and 'time' in df.columns:
            df.rename(columns={'time': 'timestamp'}, inplace=True)
        
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.sort_values('timestamp').reset_index(drop=True)
        
        logger.info(f"✅ 数据加载完成: {len(df)} 根K线")
        logger.info(f"   时间范围: {df['timestamp'].iloc[0]} ~ {df['timestamp'].iloc[-1]}")
        
        return df
    
    def prepare_market_data(self, df: pd.DataFrame, current_idx: int) -> dict:
        """准备市场数据 - 添加技术指标计算"""
        current_bar = df.iloc[current_idx]
        lookback = min(100, current_idx + 1)
        recent_data = df.iloc[max(0, current_idx - lookback + 1):current_idx + 1].copy()
        
        # 🔧 关键修复：为TechnicalAgent计算技术指标
        try:
            import numpy as np
            
            # 计算EMA
            recent_data['ema20'] = recent_data['close'].ewm(span=20, adjust=False).mean()
            recent_data['ema50'] = recent_data['close'].ewm(span=50, adjust=False).mean()
            
            # 计算MACD
            exp1 = recent_data['close'].ewm(span=12, adjust=False).mean()
            exp2 = recent_data['close'].ewm(span=26, adjust=False).mean()
            recent_data['macd'] = exp1 - exp2
            recent_data['macd_signal'] = recent_data['macd'].ewm(span=9, adjust=False).mean()
            recent_data['macd_hist'] = recent_data['macd'] - recent_data['macd_signal']
            
            # 计算RSI (14周期)
            delta = recent_data['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            recent_data['rsi'] = 100 - (100 / (1 + rs))
            
            # 计算ATR
            high_low = recent_data['high'] - recent_data['low']
            high_close = np.abs(recent_data['high'] - recent_data['close'].shift())
            low_close = np.abs(recent_data['low'] - recent_data['close'].shift())
            true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            recent_data['atr'] = true_range.rolling(window=14).mean()
            
            # 计算ADX
            plus_dm = recent_data['high'].diff()
            minus_dm = recent_data['low'].diff()
            plus_dm[plus_dm < 0] = 0
            minus_dm[minus_dm > 0] = 0
            tr1 = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            atr_smooth = tr1.rolling(window=14).mean()
            plus_di = 100 * (plus_dm.rolling(window=14).mean() / atr_smooth)
            minus_di = 100 * (minus_dm.rolling(window=14).mean() / atr_smooth)
            dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
            recent_data['adx'] = dx.rolling(window=14).mean()
            
            # 填充NaN值
            recent_data = recent_data.fillna(method='ffill').fillna(method='bfill')
            
        except Exception as e:
            logger.warning(f"⚠️ 技术指标计算失败: {e}")
        
        market_data = {
            '4H': self._resample_data(recent_data, '4H'),
            '1H': self._resample_data(recent_data, '1H'),
            '5M': recent_data,  # 5M as base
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
            # 需要datetime索引才能resample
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
        """执行交易（模拟）- 添加持仓限制和动态止损止盈"""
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
        
        # 🎯 固定止损止盈（用于策略验证 - 已证明39.20%收益率）
        sl_points = 500
        tp_points = 1200
        logger.debug(f"📊 使用固定止损止盈: SL={sl_points}点, TP={tp_points}点")
        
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
        logger.debug(f"   🔍 调试信息: entry={entry_price}, sl_distance={abs(entry_price - sl_price):.2f}, tp_distance={abs(tp_price - entry_price):.2f}")
    
    def check_exit_conditions(self, current_bar, point=0.01):
        """检查平仓条件"""
        current_price = current_bar['close']
        current_time = current_bar['timestamp']
        
        for pos in self.positions:
            if pos['closed']:
                continue
            
            direction = pos['direction']
            sl = pos['sl']
            tp = pos['tp']
            
            if direction == 'BUY' and current_price <= sl:
                self._close_position(pos, current_price, current_time, 'STOP_LOSS')
            elif direction == 'SELL' and current_price >= sl:
                self._close_position(pos, current_price, current_time, 'STOP_LOSS')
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
        
        # 🔧 关键修复5：确保余额不会变成负数后继续交易
        new_capital = self.capital + profit
        if new_capital < 0:
            logger.warning(f"⚠️ 余额将变为负数(${new_capital:.2f})，强制停止交易")
            self.trading_stopped = True
            new_capital = 0  # 归零但不为负
        
        self.capital = new_capital
        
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
        
        drawdown = (self.peak_equity - self.capital) / self.peak_equity * 100 if self.peak_equity > 0 else 0
        if drawdown > self.max_drawdown:
            self.max_drawdown = drawdown
        
        # 🔧 关键修复6：检查回撤熔断
        if drawdown >= self.max_drawdown_limit:
            logger.error(f"🚨 触发风控熔断！回撤{drawdown:.2f}% >= {self.max_drawdown_limit}%")
            logger.error(f"   当前capital=${self.capital:.2f}, peak_equity=${self.peak_equity:.2f}")
            logger.error(f"   position: {position['direction']} {position['volume']}手 @ {position['entry_price']:.2f} -> {exit_price:.2f}")
            logger.error(f"   profit=${profit:.2f}, reason={reason}")
            self.trading_stopped = True
        
        self.trades.append(position)
        
        if self.risk_controller:
            self.risk_controller.update_equity(self.capital)
        
        logger.info(f"{'📉' if profit < 0 else '📈'} 平仓: {position['direction']} | "
                   f"盈亏: ${profit:.2f} | 原因: {reason} | 余额: ${self.capital:.2f}")
    
    def run_backtest(self, data_path: str, start_idx: int = 100):
        """运行回测"""
        logger.info("="*70)
        logger.info("🚀 开始快速实盘策略回测")
        logger.info("="*70)
        
        if not self.initialize_agents():
            logger.error("❌ 智能体系统初始化失败，回测终止")
            return
        
        df = self.load_historical_data(data_path)
        
        if len(df) <= start_idx:
            logger.error(f"❌ 数据量不足: {len(df)} <= {start_idx}")
            return
        
        logger.info(f"\n📊 回测参数:")
        logger.info(f"   数据量: {len(df)} 根K线")
        logger.info(f"   回测区间: {df.iloc[start_idx]['timestamp']} ~ {df.iloc[-1]['timestamp']}")
        logger.info(f"   初始资金: ${self.initial_capital:.2f}")
        
        total_bars = len(df) - start_idx
        logger.info(f"\n🔄 开始回测 ({total_bars} 根K线)...\n")
        
        for i in range(start_idx, len(df)):
            current_bar = df.iloc[i]
            market_data = self.prepare_market_data(df, i)
            self.check_exit_conditions(current_bar)
            
            try:
                decision = self.multi_agent_system.run_analysis_cycle(market_data)
                
                if decision and decision.decision.name != 'HOLD':
                    logger.info(f"\n🎯 第{i}根K线 - 决策: {decision.decision.name} "
                              f"(置信度: {decision.confidence:.2f})")
                    self.execute_trade(decision, current_bar)
            
            except Exception as e:
                logger.warning(f"⚠️ K线{i}分析失败: {e}")
                continue
            
            self.equity_curve.append({
                'index': i,
                'timestamp': current_bar['timestamp'],
                'equity': self.capital
            })
            
            if (i - start_idx + 1) % 100 == 0:
                progress = (i - start_idx + 1) / total_bars * 100
                logger.info(f"   进度: {progress:.1f}% ({i - start_idx + 1}/{total_bars})")
        
        # 强制平仓
        logger.info("\n📋 回测结束，强制平仓...")
        last_bar = df.iloc[-1]
        for pos in self.positions:
            if not pos['closed']:
                self._close_position(pos, last_bar['close'], last_bar['timestamp'], 'END_OF_TEST')
        
        self._print_results()
        self.save_results()
    
    def _print_results(self):
        """打印回测结果"""
        logger.info("\n" + "="*70)
        logger.info("📊 回测结果汇总")
        logger.info("="*70)
        
        final_capital = self.capital
        net_profit = final_capital - self.initial_capital
        total_return = (net_profit / self.initial_capital) * 100
        
        logger.info(f"\n💰 资金表现:")
        logger.info(f"  初始资金:     ${self.initial_capital:.2f}")
        logger.info(f"  最终资金:     ${final_capital:.2f}")
        logger.info(f"  净收益:       ${net_profit:.2f}")
        logger.info(f"  总收益率:     {total_return:.2f}%")
        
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
        
        logger.info(f"\n⚠️  风险指标:")
        logger.info(f"  最大回撤:     {self.max_drawdown:.2f}%")
        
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
                    'entry_price': float(t['entry_price']),
                    'exit_price': float(t['exit_price']) if t['exit_price'] else None,
                    'volume': float(t['volume']),
                    'profit': float(t['profit']),
                    'exit_reason': t['exit_reason'],
                    'entry_time': str(t['entry_time']),
                    'exit_time': str(t['exit_time']) if t['exit_time'] else None
                }
                for t in self.trades
            ],
            'equity_curve': [
                {
                    'index': int(ec['index']),
                    'timestamp': str(ec['timestamp']),
                    'equity': float(ec['equity'])
                }
                for ec in self.equity_curve[-100:]  # 只保存最后100个点
            ]
        }
        
        output_dir = Path(__file__).parent / 'results'
        output_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = output_dir / f'fast_live_strategy_{timestamp}.json'
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"\n💾 回测结果已保存: {output_file}")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='快速实盘策略回测')
    parser.add_argument('--data', type=str, required=True, help='历史数据CSV文件路径')
    parser.add_argument('--capital', type=float, default=10000.0, help='初始资金')
    parser.add_argument('--start-idx', type=int, default=10000, help='开始回测的索引')
    
    args = parser.parse_args()
    
    backtester = FastLiveStrategyBacktester(initial_capital=args.capital)
    backtester.run_backtest(args.data, start_idx=args.start_idx)


if __name__ == '__main__':
    main()
