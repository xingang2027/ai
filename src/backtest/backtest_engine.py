"""
AI 策略历史数据回测引擎

功能：
1. 基于历史K线数据模拟交易
2. 集成AI模型预测（LSTM + CNN + PPO）
3. 计算完整的绩效指标
4. 生成可视化报告
5. 支持参数优化和对比

作者：AI Trading System
日期：2026-04-09
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import json
from loguru import logger

# 导入AI模型
from ai_models.model_ensemble import ModelEnsemble
from ai_models.feature_engineering import FeatureExtractor

# 统一PnL计算
from core.pnl_calculator import calculate_pnl, calculate_pnl_with_costs


class BacktestEngine:
    """
    AI策略回测引擎
    
    使用事件驱动架构模拟真实交易环境
    """
    
    def __init__(self, initial_capital: float = 10000.0):
        """
        初始化回测引擎
        
        Args:
            initial_capital: 初始资金
        """
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.positions = []  # 持仓列表
        self.trades = []  # 已完成交易列表
        self.equity_curve = []  # 权益曲线
        
        # 交易统计
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0.0
        self.total_loss = 0.0
        
        # 加载AI模型
        self.model_ensemble = None
        self.feature_extractor = FeatureExtractor()
        
        logger.info(f"✅ 回测引擎初始化完成 - 初始资金: ${initial_capital:.2f}")
    
    def load_models(self, lstm_path: str, cnn_path: str, rl_path: str):
        """
        加载AI模型
        
        Args:
            lstm_path: LSTM模型路径
            cnn_path: CNN模型路径
            rl_path: PPO模型路径
        """
        try:
            self.model_ensemble = ModelEnsemble()
            self.model_ensemble.load_models(
                lstm_path=lstm_path,
                cnn_path=cnn_path,
                rl_path=rl_path
            )
            logger.info("✅ AI模型加载成功")
        except Exception as e:
            logger.error(f"❌ AI模型加载失败: {e}")
            raise
    
    def run_backtest(self, data: pd.DataFrame, start_date: str = None, 
                     end_date: str = None) -> Dict:
        """
        运行回测
        
        Args:
            data: 历史K线数据 (必须有: timestamp, open, high, low, close, volume)
            start_date: 回测开始日期 (YYYY-MM-DD)
            end_date: 回测结束日期 (YYYY-MM-DD)
            
        Returns:
            回测结果字典
        """
        logger.info("="*70)
        logger.info("🚀 开始AI策略回测")
        logger.info("="*70)
        
        # 数据预处理
        df = self._prepare_data(data, start_date, end_date)
        logger.info(f"📊 回测数据: {len(df)} 条K线")
        logger.info(f"   时间范围: {df['timestamp'].iloc[0]} ~ {df['timestamp'].iloc[-1]}")
        
        # 重置状态
        self._reset_state()
        
        # 主回测循环
        seq_len = 20  # LSTM序列长度
        min_data_for_features = 50  # 特征提取最少需要50条数据
        total_bars = len(df) - min_data_for_features
        
        logger.info(f"\n🔄 开始回测循环，共 {total_bars} 步...")
        
        for i in range(min_data_for_features, len(df)):
            # 显示进度（每100步）
            if (i - min_data_for_features) % 100 == 0:
                progress = (i - min_data_for_features) / total_bars * 100
                logger.info(f"   进度: {progress:.1f}% ({i - min_data_for_features}/{total_bars})")
            
            # 【前瞻偏差修复】使用预计算的特征，只取当前bar
            # 不再每次调用extract_all_features，避免future data泄露
            current_bar = df.iloc[i]
            
            # 提取预计算的特征（从_prepare_data中已经计算好的特征列）
            if hasattr(self.feature_extractor, 'feature_names') and self.feature_extractor.feature_names:
                feature_cols = [c for c in self.feature_extractor.feature_names if c in df.columns]
                if feature_cols:
                    latest_features = df[feature_cols].iloc[i:i+1].values.astype(np.float64)
                else:
                    numeric_features = df.select_dtypes(include=[np.number])
                    latest_features = numeric_features.iloc[i:i+1].values.astype(np.float64)
            else:
                numeric_features = df.select_dtypes(include=[np.number])
                latest_features = numeric_features.iloc[i:i+1].values.astype(np.float64)
            
            if latest_features.shape[1] < seq_len:
                continue
            
            # AI模型预测
            prediction = self._get_ai_prediction(
                market_data={
                    'current_price': float(current_bar['close']),
                    'timestamp': str(current_bar['timestamp'])  # 转换为字符串
                },
                features=latest_features,
                ohlc_data=historical_data[['open', 'high', 'low', 'close']].values[-seq_len:].astype(np.float64),
                account_info={'balance': float(self.capital), 'equity': float(self.capital)}
            )
            
            # 执行交易逻辑
            self._execute_trading_logic(prediction, current_bar)
            
            # 每500步输出一次统计
            if (i - min_data_for_features) % 500 == 0 and i > min_data_for_features:
                active = len([p for p in self.positions if not p['closed']])
                logger.info(f"   当前持仓: {active}, 已完成交易: {len(self.trades)}")
            
            # 记录权益曲线
            self.equity_curve.append({
                'timestamp': current_bar['timestamp'],
                'equity': self.capital,
                'position_count': len([p for p in self.positions if not p['closed']])
            })
        
        # 平仓所有未平仓位
        self._close_all_positions(df.iloc[-1])
        
        # 计算绩效指标
        results = self._calculate_performance()
        
        logger.info("="*70)
        logger.info("✅ 回测完成！")
        logger.info("="*70)
        
        return results
    
    def _prepare_data(self, data: pd.DataFrame, start_date: str, 
                     end_date: str) -> pd.DataFrame:
        """准备回测数据 - 一次性预计算所有特征"""
        df = data.copy()
        
        # 确保timestamp是datetime类型
        if not pd.api.types.is_datetime64_any_dtype(df['timestamp']):
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # 筛选日期范围
        if start_date:
            df = df[df['timestamp'] >= pd.to_datetime(start_date)]
        if end_date:
            df = df[df['timestamp'] <= pd.to_datetime(end_date)]
        
        # 按时间排序
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # 【前瞻偏差修复】预计算所有特征（使用lagging indicators，避免future data）
        # 一次性计算，后续循环中只做索引，不再重复调用extract_all_features
        precomputed = self.feature_extractor.extract_all_features(df)
        if precomputed is not None and len(precomputed) == len(df):
            # 只保留特征列（排除原始OHLCV列）
            feature_cols = [c for c in precomputed.columns 
                          if c not in ['timestamp', 'open', 'high', 'low', 'close', 'volume']]
            for col in feature_cols:
                df[col] = precomputed[col].values
        
        logger.info(f"✅ 数据预处理完成: {len(df)} 条K线, 预计算 {len(feature_cols) if precomputed is not None else 0} 个特征")
        
        return df
    
    def _reset_state(self):
        """重置回测状态"""
        self.capital = self.initial_capital
        self.positions = []
        self.trades = []
        self.equity_curve = []
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0.0
        self.total_loss = 0.0
    
    def _get_ai_prediction(self, market_data: Dict, features: np.ndarray,
                          ohlc_data: np.ndarray, account_info: Dict) -> Dict:
        """获取AI模型预测"""
        if self.model_ensemble is None:
            # 如果没有加载模型，返回默认信号
            return {
                'direction': 0,  # 0=持有, 1=买入, -1=卖出
                'confidence': 0.5,
                'position_size': 0.0
            }
        
        try:
            # 使用集成决策，但设置更低的阈值
            prediction = self.model_ensemble.predict(
                market_data=market_data,
                features=features,
                ohlc_data=ohlc_data,
                account_info=account_info
            )
            
            # 【优化7】如果集成决策是direction=0但LSTM有明确信号，使用LSTM
            if prediction['direction'] == 0 and self.model_ensemble.lstm_model:
                try:
                    lstm_pred_class, lstm_conf = self.model_ensemble.lstm_model.predict(features)
                    if lstm_conf > 0.5:  # LSTM置信度足够高
                        class_names = ['下跌', '震荡', '上涨']
                        direction_map = {'下跌': -1, '震荡': 0, '上涨': 1}
                        lstm_direction = direction_map[class_names[lstm_pred_class]]
                        logger.debug(f"🧠 使用LSTM信号: {class_names[lstm_pred_class]} conf={lstm_conf:.2f}")
                        prediction['direction'] = lstm_direction
                        prediction['confidence'] = lstm_conf
                        prediction['source'] = 'LSTM_fallback'
                except Exception as e:
                    logger.debug(f"LSTM fallback failed: {e}")
            
            return prediction
        except Exception as e:
            logger.warning(f"⚠️ AI预测失败: {e}，使用默认信号")
            return {
                'direction': 0,
                'confidence': 0.5,
                'position_size': 0.0
            }
    
    def _execute_trading_logic(self, prediction: Dict, current_bar: pd.Series):
        """
        执行交易逻辑
        
        Args:
            prediction: AI预测结果
            current_bar: 当前K线数据
        """
        direction = prediction.get('direction', 0)
        confidence = prediction.get('confidence', 0.5)
        position_size = prediction.get('position_size', 0.0)
        
        # 【优化3】调整置信度阈值 - 平衡信号质量和交易频率
        min_confidence = 0.50  # 从0.55降回0.50，增加交易机会
        
        # 【优化2】加强趋势过滤 - 只在趋势一致时交易
        current_price = current_bar['close']
        trend_filter_enabled = True  # 是否启用趋势过滤
        
        if trend_filter_enabled and 'ema_20' in current_bar:
            ma20 = current_bar['ema_20']
            
            # 计算MA20的趋势方向（需要前一根K线的MA20）
            # 简化版：价格相对MA20的位置判断趋势
            price_vs_ma_pct = (current_price - ma20) / ma20 * 100
            
            # 严格趋势过滤：
            # - BUY信号：要求价格在MA20上方，且偏离>1%
            # - SELL信号：要求价格在MA20下方，且偏离>1%
            if direction == 1:  # BUY信号
                if current_price <= ma20 or price_vs_ma_pct < 1.0:
                    logger.debug(f"⚠️ 跳过BUY信号: 价格{current_price:.2f} <= MA20 {ma20:.2f}, 偏离{price_vs_ma_pct:.2f}%")
                    return
            elif direction == -1:  # SELL信号
                if current_price >= ma20 or price_vs_ma_pct > -1.0:
                    logger.debug(f"⚠️ 跳过SELL信号: 价格{current_price:.2f} >= MA20 {ma20:.2f}, 偏离{price_vs_ma_pct:.2f}%")
                    return
        
        # 检查现有持仓的止盈止损（优先处理）
        self._check_exit_conditions(current_bar)
        
        # 统计当前持仓数
        active_positions = len([p for p in self.positions if not p['closed']])
        
        # 【网格搜索最优参数】max_positions: 2
        max_positions = 2
        
        # 【优化2】缩短持仓时间，避免过长持仓导致亏损扩大
        max_holding_bars = 50  # 从80恢复到50（200小时），控制风险
        
        if active_positions >= max_positions:
            return  # 已达最大持仓，不开新仓
        
        # 生成交易信号
        if direction == 1 and confidence >= min_confidence:
            # 买入信号
            logger.info(f"📈 买入信号: confidence={confidence:.2f}, price={current_bar['close']:.2f}")
            self._open_position('BUY', current_bar, position_size)
        elif direction == -1 and confidence >= min_confidence:
            # 卖出信号
            logger.info(f"📉 卖出信号: confidence={confidence:.2f}, price={current_bar['close']:.2f}")
            self._open_position('SELL', current_bar, position_size)
        self._check_exit_conditions(current_bar)
    
    def _open_position(self, direction: str, bar: pd.Series, size: float = 0.1):
        """
        开仓
        
        Args:
            direction: 'BUY' 或 'SELL'
            bar: K线数据
            size: 仓位大小（手数）
        """
        # 简化：固定0.1手，实际应根据风险管理计算
        # 【优化5】根据ATR动态调整仓位（如果ATR可用）
        base_lot_size = 0.1
        if 'atr' in bar and bar['atr'] > 0:
            # ATR越大，波动越大，仓位越小
            atr = bar['atr']
            # 基准ATR设为20点，根据实际ATR调整仓位
            lot_size = base_lot_size * (20.0 / atr)
            lot_size = max(0.05, min(0.2, lot_size))  # 限制在0.05-0.2之间
        else:
            lot_size = base_lot_size
        
        entry_price = bar['ask'] if 'ask' in bar else bar['close']
        
        # 【优化4】ATR动态止损止盈 - 根据市场波动率自适应调整
        atr_multiplier_sl = 2.0   # 止损倍数：2倍ATR
        atr_multiplier_tp = 3.0   # 止盈倍数：3倍ATR（盈亏比1:1.5）
        
        if 'atr' in bar and bar['atr'] > 0:
            atr = bar['atr']
            stop_loss_points = atr * atr_multiplier_sl
            take_profit_points = atr * atr_multiplier_tp
            logger.debug(f"📊 ATR={atr:.2f}, SL={stop_loss_points:.0f}点, TP={take_profit_points:.0f}点")
        else:
            # 备用方案：固定点数
            stop_loss_points = 120
            take_profit_points = 180
        
        if direction == 'BUY':
            stop_loss = entry_price - stop_loss_points
            take_profit = entry_price + take_profit_points
        else:  # SELL
            stop_loss = entry_price + stop_loss_points
            take_profit = entry_price - take_profit_points
        
        position = {
            'id': len(self.positions) + 1,
            'direction': direction,
            'entry_price': entry_price,
            'lot_size': lot_size,
            'entry_time': bar['timestamp'],
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'initial_stop_loss': stop_loss,  # 记录初始止损，用于移动止损
            'closed': False,
            'exit_price': None,
            'exit_time': None,
            'profit': 0.0,
            'max_profit': 0.0,  # 记录最高浮盈，用于移动止损
            'holding_bars': 0  # 持仓K线数，用于时间止损
        }
        
        self.positions.append(position)
        logger.debug(f"📈 开仓: {direction} @ {entry_price:.2f}, 手数: {lot_size}")
    
    def _check_exit_conditions(self, bar: pd.Series):
        """
        检查出场条件（止盈/止损）
        
        Args:
            bar: 当前K线数据
        """
        current_price = bar['close']
        
        for position in self.positions:
            if position['closed']:
                continue
            
            direction = position['direction']
            sl = position['stop_loss']
            tp = position['take_profit']
            entry_price = position['entry_price']
            
            # 【优化8】更新持仓K线数
            position['holding_bars'] += 1
            
            # 【优化9】计算当前浮盈，更新最高浮盈
            if direction == 'BUY':
                current_profit = current_price - entry_price
            else:
                current_profit = entry_price - current_price
            
            if current_profit > position['max_profit']:
                position['max_profit'] = current_profit
            
            # 【优化10】移动止损：当浮盈超过50点时，将止损移至保本价
            if position['max_profit'] >= 50:
                if direction == 'BUY' and sl < entry_price:
                    position['stop_loss'] = entry_price  # 移至保本
                    logger.debug(f"🔒 移动止损至保本: position {position['id']}")
                elif direction == 'SELL' and sl > entry_price:
                    position['stop_loss'] = entry_price  # 移至保本
                    logger.debug(f"🔒 移动止损至保本: position {position['id']}")
            
            # 【优化11】时间止损：持仓超过50根K线（200小时）强制平仓
            # 【优化2】缩短持仓时间，避免过长持仓导致亏损扩大
            max_holding_bars = 50  # 从80恢复到50（200小时），与开仓逻辑保持一致
            if position['holding_bars'] >= max_holding_bars:
                logger.info(f"⏰ 时间止损: position {position['id']} 持仓{position['holding_bars']}根K线")
                self._close_position(position, current_price, bar['timestamp'], 'TIME_STOP')
                continue
            
            should_close = False
            exit_reason = ''
            
            # 检查止损
            if direction == 'BUY' and current_price <= sl:
                should_close = True
                exit_reason = 'STOP_LOSS'
            elif direction == 'SELL' and current_price >= sl:
                should_close = True
                exit_reason = 'STOP_LOSS'
            
            # 检查止盈
            if direction == 'BUY' and current_price >= tp:
                should_close = True
                exit_reason = 'TAKE_PROFIT'
            elif direction == 'SELL' and current_price <= tp:
                should_close = True
                exit_reason = 'TAKE_PROFIT'
            
            if should_close:
                self._close_position(position, current_price, bar['timestamp'], exit_reason)
    
    def _close_position(self, position: Dict, exit_price: float, 
                       exit_time: datetime, reason: str):
        """
        平仓
        
        Args:
            position: 持仓信息
            exit_price: 出场价格
            exit_time: 出场时间
            reason: 出场原因
        """
        direction = position['direction']
        entry_price = position['entry_price']
        lot_size = position['lot_size']
        
        # 计算盈亏（黄金：1手=100盎司，1点=$1）
        if direction == 'BUY':
            profit_points = exit_price - entry_price
        else:
            profit_points = entry_price - exit_price
        
        # 使用统一PnL计算器
        direction_lower = direction.lower()
        pnl_result = calculate_pnl_with_costs(
            entry_price=entry_price,
            exit_price=exit_price,
            volume=lot_size,
            symbol='XAUUSD',
            direction=direction_lower,
            spread_points=30,  # XAUUSD典型点差
        )
        profit = pnl_result['net_pnl']
        
        # 更新持仓
        position['closed'] = True
        position['exit_price'] = exit_price
        position['exit_time'] = exit_time
        position['profit'] = profit
        position['exit_reason'] = reason
        
        # 更新资金
        self.capital += profit
        
        # 记录交易
        trade_record = {
            'trade_id': len(self.trades) + 1,
            'direction': direction,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'entry_time': position['entry_time'],
            'exit_time': exit_time,
            'lot_size': lot_size,
            'profit_points': profit_points,
            'profit': profit,
            'exit_reason': reason,
            'holding_time': (exit_time - position['entry_time']).total_seconds() / 3600  # 小时
        }
        
        self.trades.append(trade_record)
        
        # 更新统计
        self.total_trades += 1
        if profit > 0:
            self.winning_trades += 1
            self.total_profit += profit
        else:
            self.losing_trades += 1
            self.total_loss += abs(profit)
        
        logger.debug(f"📉 平仓: {direction} | 盈亏: ${profit:.2f} | 原因: {reason}")
    
    def _close_all_positions(self, final_bar: pd.Series):
        """强制平仓所有持仓"""
        for position in self.positions:
            if not position['closed']:
                self._close_position(
                    position, 
                    final_bar['close'], 
                    final_bar['timestamp'],
                    'END_OF_TEST'
                )
    
    def _calculate_performance(self) -> Dict:
        """
        计算绩效指标
        
        Returns:
            绩效指标字典
        """
        if self.total_trades == 0:
            logger.warning("⚠️ 没有完成任何交易")
            return {'error': 'No trades completed'}
        
        # 基本指标
        win_rate = self.winning_trades / self.total_trades * 100
        avg_win = self.total_profit / self.winning_trades if self.winning_trades > 0 else 0
        avg_loss = self.total_loss / self.losing_trades if self.losing_trades > 0 else 0
        profit_factor = self.total_profit / self.total_loss if self.total_loss > 0 else float('inf')
        
        # 权益曲线分析
        equity_series = pd.Series([e['equity'] for e in self.equity_curve])
        max_equity = equity_series.max()
        min_equity = equity_series.min()
        final_equity = equity_series.iloc[-1]
        
        # 最大回撤
        rolling_max = equity_series.cummax()
        drawdown = (equity_series - rolling_max) / rolling_max * 100
        max_drawdown = drawdown.min()
        
        # 总收益率
        total_return = (final_equity - self.initial_capital) / self.initial_capital * 100
        
        # 平均持仓时间
        avg_holding_time = np.mean([t['holding_time'] for t in self.trades])
        
        results = {
            'summary': {
                'initial_capital': self.initial_capital,
                'final_capital': final_equity,
                'total_return_pct': round(total_return, 2),
                'total_profit': round(self.total_profit, 2),
                'total_loss': round(self.total_loss, 2),
                'net_profit': round(final_equity - self.initial_capital, 2)
            },
            'trade_statistics': {
                'total_trades': self.total_trades,
                'winning_trades': self.winning_trades,
                'losing_trades': self.losing_trades,
                'win_rate_pct': round(win_rate, 2),
                'avg_win': round(avg_win, 2),
                'avg_loss': round(avg_loss, 2),
                'profit_factor': round(profit_factor, 2),
                'avg_holding_time_hours': round(avg_holding_time, 2)
            },
            'risk_metrics': {
                'max_drawdown_pct': round(max_drawdown, 2),
                'max_equity': round(max_equity, 2),
                'min_equity': round(min_equity, 2),
                'sharpe_ratio': self._calculate_sharpe_ratio(),
                'sortino_ratio': self._calculate_sortino_ratio()
            },
            'equity_curve': self.equity_curve,
            'trades': self.trades
        }
        
        # 打印结果
        self._print_results(results)
        
        return results
    
    def _calculate_sharpe_ratio(self, risk_free_rate: float = 0.02, bars_per_day: int = 6) -> float:
        """计算夏普比率
        Args:
            risk_free_rate: 年化无风险利率
            bars_per_day: 每日K线数（4H=6, 1H=24, 5M=288）
        """
        if len(self.equity_curve) < 2:
            return 0.0
        
        returns = pd.Series([e['equity'] for e in self.equity_curve]).pct_change().dropna()
        
        if returns.std() == 0:
            return 0.0
        
        # 修复：根据bars_per_day调整年化系数
        periods_per_year = 252 * bars_per_day
        sharpe = (returns.mean() - risk_free_rate / periods_per_year) / returns.std() * np.sqrt(periods_per_year)
        return round(sharpe, 2)
    
    def _calculate_sortino_ratio(self, risk_free_rate: float = 0.02, bars_per_day: int = 6) -> float:
        """计算索提诺比率"""
        if len(self.equity_curve) < 2:
            return 0.0
        
        returns = pd.Series([e['equity'] for e in self.equity_curve]).pct_change().dropna()
        downside_returns = returns[returns < 0]
        
        if len(downside_returns) == 0 or downside_returns.std() == 0:
            return 0.0
        
        periods_per_year = 252 * bars_per_day
        sortino = (returns.mean() - risk_free_rate / periods_per_year) / downside_returns.std() * np.sqrt(periods_per_year)
        return round(sortino, 2)
    
    def _print_results(self, results: Dict):
        """打印回测结果"""
        summary = results['summary']
        stats = results['trade_statistics']
        risk = results['risk_metrics']
        
        logger.info("\n" + "="*70)
        logger.info("📊 回测结果汇总")
        logger.info("="*70)
        
        logger.info(f"\n💰 资金表现:")
        logger.info(f"   初始资金:     ${summary['initial_capital']:.2f}")
        logger.info(f"   最终资金:     ${summary['final_capital']:.2f}")
        logger.info(f"   净收益:       ${summary['net_profit']:.2f}")
        logger.info(f"   总收益率:     {summary['total_return_pct']:.2f}%")
        
        logger.info(f"\n📈 交易统计:")
        logger.info(f"   总交易数:     {stats['total_trades']}")
        logger.info(f"   盈利交易:     {stats['winning_trades']}")
        logger.info(f"   亏损交易:     {stats['losing_trades']}")
        logger.info(f"   胜率:         {stats['win_rate_pct']:.2f}%")
        logger.info(f"   平均盈利:     ${stats['avg_win']:.2f}")
        logger.info(f"   平均亏损:     ${stats['avg_loss']:.2f}")
        logger.info(f"   盈利因子:     {stats['profit_factor']:.2f}")
        logger.info(f"   平均持仓:     {stats['avg_holding_time_hours']:.2f} 小时")
        
        logger.info(f"\n⚠️ 风险指标:")
        logger.info(f"   最大回撤:     {risk['max_drawdown_pct']:.2f}%")
        logger.info(f"   夏普比率:     {risk['sharpe_ratio']:.2f}")
        logger.info(f"   索提诺比率:   {risk['sortino_ratio']:.2f}")
        
        logger.info("="*70)
    
    def save_results(self, results: Dict, output_dir: str = "backtest/results"):
        """
        保存回测结果
        
        Args:
            results: 回测结果
            output_dir: 输出目录
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 保存JSON
        json_file = output_path / f"backtest_results_{timestamp}.json"
        
        # 转换datetime为字符串
        results_serializable = self._make_serializable(results)
        
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(results_serializable, f, ensure_ascii=False, indent=2)
        
        logger.info(f"💾 回测结果已保存: {json_file}")
        
        return json_file
    
    def _make_serializable(self, obj):
        """将对象转换为可JSON序列化的格式"""
        if isinstance(obj, dict):
            return {k: self._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._make_serializable(i) for i in obj]
        elif isinstance(obj, (pd.Timestamp, datetime)):
            return obj.isoformat()
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        else:
            return obj


def main():
    """主函数 - 示例用法"""
    logger.info("="*70)
    logger.info("🧪 AI策略回测系统 - 示例运行")
    logger.info("="*70)
    
    # 加载历史数据
    data_file = Path('data/XAUUSD_4H_training.csv')
    if not data_file.exists():
        logger.error(f"❌ 数据文件不存在: {data_file}")
        return
    
    df = pd.read_csv(data_file)
    logger.info(f"✅ 加载数据: {len(df)} 条记录")
    
    # 创建回测引擎
    engine = BacktestEngine(initial_capital=10000.0)
    
    # 加载AI模型
    model_files = {
        'lstm_path': 'models/lstm_model_20260409_151014.pth',  # 【最新重训模型】
        'cnn_path': 'models/cnn_model_20260409_105952.pth',
        'rl_path': 'models/ppo_model_20260409_110151.pth'
    }
    
    try:
        engine.load_models(**model_files)
    except Exception as e:
        logger.warning(f"⚠️ 模型加载失败，将使用随机信号: {e}")
    
    # 运行回测（使用最近1000条数据）
    test_data = df.tail(1000).reset_index(drop=True)
    
    results = engine.run_backtest(
        data=test_data,
        start_date=None,
        end_date=None
    )
    
    # 保存结果
    if 'error' not in results:
        engine.save_results(results)
        
        logger.info("\n✅ 回测完成！")
        logger.info("💡 提示: 查看 backtest/results/ 目录获取详细结果")


if __name__ == "__main__":
    main()
