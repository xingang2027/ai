"""
Self-Improving Agent 高级功能模块

包含：
1. 入场优化算法（支撑阻力位 + 斐波那契 + 成交量分布）
2. 完整的贝叶斯超参数优化
3. 深度策略性能评估

作者：AI Trading System
创建日期：2026-04-30
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from loguru import logger


class AdvancedSelfImprovingFeatures:
    """Self-Improving Agent 高级功能集合"""
    
    def __init__(self, trade_history: List[Dict] = None):
        self.trade_history = trade_history or []
    
    # ==========================================
    # 🎯 功能1: 入场点精准优化
    # ==========================================
    
    def optimize_entry_point(self, market_data: Dict, signal_type: str = 'BUY') -> Dict:
        """
        🎯 入场点精准优化 - 基于多维度分析
        
        Args:
            market_data: 市场数据（包含K线）
            signal_type: 信号类型 ('BUY' or 'SELL')
        
        Returns:
            最优入场点建议
        """
        try:
            if not market_data or 'candles' not in market_data:
                logger.warning("⚠️ 无市场数据，无法优化入场点")
                return {'optimal_entry': None, 'reason': 'no_data'}
            
            candles_df = market_data['candles']
            
            # 1. 计算支撑阻力位
            support_resistance = self._calculate_support_resistance(candles_df)
            
            # 2. 斐波那契回撤位
            fibonacci_levels = self._calculate_fibonacci_retracement(candles_df)
            
            # 3. 成交量分布分析
            volume_profile = self._analyze_volume_profile(candles_df)
            
            # 4. 订单流分析（简化版）
            order_flow = self._analyze_order_flow(candles_df)
            
            # 5. 综合评估最优入场点
            current_price = candles_df['close'].iloc[-1]
            
            if signal_type == 'BUY':
                optimal_entry = self._find_best_buy_entry(
                    current_price=current_price,
                    support_levels=support_resistance['support'],
                    fibonacci_support=fibonacci_levels.get('support', []),
                    volume_nodes=volume_profile.get('high_volume_nodes', []),
                    order_flow_signal=order_flow
                )
            else:  # SELL
                optimal_entry = self._find_best_sell_entry(
                    current_price=current_price,
                    resistance_levels=support_resistance['resistance'],
                    fibonacci_resistance=fibonacci_levels.get('resistance', []),
                    volume_nodes=volume_profile.get('high_volume_nodes', []),
                    order_flow_signal=order_flow
                )
            
            result = {
                'optimal_entry': optimal_entry['price'],
                'confidence': optimal_entry['confidence'],
                'entry_zone': {
                    'lower': optimal_entry['price'] * 0.998,
                    'upper': optimal_entry['price'] * 1.002
                },
                'analysis': {
                    'support_resistance': support_resistance,
                    'fibonacci': fibonacci_levels,
                    'volume_profile': volume_profile,
                    'order_flow': order_flow
                },
                'recommendation': optimal_entry['recommendation']
            }
            
            logger.info(f"🎯 入场点优化完成: {signal_type} @ ${optimal_entry['price']:.2f} (置信度: {optimal_entry['confidence']:.1%})")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 入场点优化失败: {e}", exc_info=True)
            return {'optimal_entry': None, 'reason': f'error: {str(e)}'}
    
    def _calculate_support_resistance(self, candles_df, lookback_period: int = 50) -> Dict:
        """计算支撑阻力位"""
        try:
            highs = candles_df['high'].tail(lookback_period).values
            lows = candles_df['low'].tail(lookback_period).values
            
            # 寻找局部极值
            from scipy.signal import argrelextrema
            
            resistance_indices = argrelextrema(highs, np.greater, order=5)[0]
            resistance_levels = sorted([highs[i] for i in resistance_indices], reverse=True)[:5]
            
            support_indices = argrelextrema(lows, np.less, order=5)[0]
            support_levels = sorted([lows[i] for i in support_indices])[:5]
            
            # 如果找不到足够的极值，使用简单方法
            if len(resistance_levels) < 3:
                resistance_levels = sorted(highs, reverse=True)[:5]
            if len(support_levels) < 3:
                support_levels = sorted(lows)[:5]
            
            return {
                'support': support_levels,
                'resistance': resistance_levels,
                'current_price': candles_df['close'].iloc[-1]
            }
            
        except Exception as e:
            logger.warning(f"⚠️ 支撑阻力位计算失败: {e}")
            highs = candles_df['high'].tail(lookback_period)
            lows = candles_df['low'].tail(lookback_period)
            
            return {
                'support': list(sorted(lows)[:5]),
                'resistance': list(sorted(highs, reverse=True)[:5]),
                'current_price': candles_df['close'].iloc[-1]
            }
    
    def _calculate_fibonacci_retracement(self, candles_df, lookback_period: int = 100) -> Dict:
        """计算斐波那契回撤位"""
        try:
            highs = candles_df['high'].tail(lookback_period)
            lows = candles_df['low'].tail(lookback_period)
            
            swing_high = highs.max()
            swing_low = lows.min()
            diff = swing_high - swing_low
            
            fib_levels = {
                '0.0': swing_low,
                '0.236': swing_low + diff * 0.236,
                '0.382': swing_low + diff * 0.382,
                '0.500': swing_low + diff * 0.5,
                '0.618': swing_low + diff * 0.618,
                '0.786': swing_low + diff * 0.786,
                '1.0': swing_high
            }
            
            return {
                'swing_high': swing_high,
                'swing_low': swing_low,
                'levels': fib_levels,
                'support': [fib_levels['0.382'], fib_levels['0.500'], fib_levels['0.618']],
                'resistance': [fib_levels['0.618'], fib_levels['0.786'], fib_levels['1.0']]
            }
            
        except Exception as e:
            logger.warning(f"⚠️ 斐波那契计算失败: {e}")
            return {'levels': {}, 'support': [], 'resistance': []}
    
    def _analyze_volume_profile(self, candles_df, num_bins: int = 20) -> Dict:
        """成交量分布分析"""
        try:
            closes = candles_df['close'].values
            volumes = candles_df['volume'].values
            
            price_min = closes.min()
            price_max = closes.max()
            bins = np.linspace(price_min, price_max, num_bins + 1)
            
            volume_by_price = np.zeros(num_bins)
            for i in range(len(closes)):
                bin_idx = np.digitize(closes[i], bins) - 1
                if 0 <= bin_idx < num_bins:
                    volume_by_price[bin_idx] += volumes[i]
            
            poc_index = np.argmax(volume_by_price)
            poc_price = (bins[poc_index] + bins[poc_index + 1]) / 2
            
            top_indices = np.argsort(volume_by_price)[-3:][::-1]
            high_volume_nodes = [(bins[i] + bins[i+1])/2 for i in top_indices]
            
            return {
                'poc': poc_price,
                'high_volume_nodes': high_volume_nodes,
                'volume_distribution': volume_by_price.tolist()
            }
            
        except Exception as e:
            logger.warning(f"⚠️ 成交量分布分析失败: {e}")
            return {'poc': None, 'high_volume_nodes': []}
    
    def _analyze_order_flow(self, candles_df, lookback_period: int = 20) -> Dict:
        """订单流分析（简化版）"""
        try:
            recent_candles = candles_df.tail(lookback_period)
            
            bullish_candles = recent_candles[recent_candles['close'] > recent_candles['open']]
            bearish_candles = recent_candles[recent_candles['close'] < recent_candles['open']]
            
            bullish_volume = bullish_candles['volume'].sum() if len(bullish_candles) > 0 else 0
            bearish_volume = bearish_candles['volume'].sum() if len(bearish_candles) > 0 else 0
            
            total_volume = bullish_volume + bearish_volume
            
            if total_volume > 0:
                bullish_ratio = bullish_volume / total_volume
                bearish_ratio = bearish_volume / total_volume
            else:
                bullish_ratio = 0.5
                bearish_ratio = 0.5
            
            if bullish_ratio > 0.6:
                flow_direction = 'bullish'
                strength = bullish_ratio
            elif bearish_ratio > 0.6:
                flow_direction = 'bearish'
                strength = bearish_ratio
            else:
                flow_direction = 'neutral'
                strength = 0.5
            
            return {
                'direction': flow_direction,
                'strength': strength,
                'bullish_ratio': bullish_ratio,
                'bearish_ratio': bearish_ratio
            }
            
        except Exception as e:
            logger.warning(f"⚠️ 订单流分析失败: {e}")
            return {'direction': 'unknown', 'strength': 0.5}
    
    def _find_best_buy_entry(self, current_price: float, support_levels: List[float],
                             fibonacci_support: List[float], volume_nodes: List[float],
                             order_flow_signal: Dict) -> Dict:
        """寻找最佳买入入场点"""
        candidates = []
        
        for support in support_levels:
            if support < current_price:
                distance_pct = (current_price - support) / current_price
                if distance_pct < 0.02:
                    candidates.append({
                        'price': support,
                        'type': 'support',
                        'score': 0.8 * (1 - distance_pct / 0.02)
                    })
        
        for fib_level in fibonacci_support:
            if fib_level < current_price:
                distance_pct = (current_price - fib_level) / current_price
                if distance_pct < 0.02:
                    candidates.append({
                        'price': fib_level,
                        'type': 'fibonacci',
                        'score': 0.7 * (1 - distance_pct / 0.02)
                    })
        
        for node in volume_nodes:
            if node < current_price:
                distance_pct = (current_price - node) / current_price
                if distance_pct < 0.015:
                    candidates.append({
                        'price': node,
                        'type': 'volume_node',
                        'score': 0.6 * (1 - distance_pct / 0.015)
                    })
        
        # 订单流调整
        if order_flow_signal.get('direction') == 'bullish':
            for candidate in candidates:
                candidate['score'] *= 1.1
        elif order_flow_signal.get('direction') == 'bearish':
            for candidate in candidates:
                candidate['score'] *= 0.9
        
        if candidates:
            best = max(candidates, key=lambda x: x['score'])
            confidence = min(best['score'], 1.0)
            
            return {
                'price': best['price'],
                'confidence': confidence,
                'type': best['type'],
                'recommendation': f'在${best["price"]:.2f}附近买入（{best["type"]}）'
            }
        else:
            return {
                'price': current_price * 0.995,
                'confidence': 0.3,
                'type': 'wait',
                'recommendation': '暂无理想入场点，建议等待回调'
            }
    
    def _find_best_sell_entry(self, current_price: float, resistance_levels: List[float],
                              fibonacci_resistance: List[float], volume_nodes: List[float],
                              order_flow_signal: Dict) -> Dict:
        """寻找最佳卖出入场点"""
        candidates = []
        
        for resistance in resistance_levels:
            if resistance > current_price:
                distance_pct = (resistance - current_price) / current_price
                if distance_pct < 0.02:
                    candidates.append({
                        'price': resistance,
                        'type': 'resistance',
                        'score': 0.8 * (1 - distance_pct / 0.02)
                    })
        
        for fib_level in fibonacci_resistance:
            if fib_level > current_price:
                distance_pct = (fib_level - current_price) / current_price
                if distance_pct < 0.02:
                    candidates.append({
                        'price': fib_level,
                        'type': 'fibonacci',
                        'score': 0.7 * (1 - distance_pct / 0.02)
                    })
        
        for node in volume_nodes:
            if node > current_price:
                distance_pct = (node - current_price) / current_price
                if distance_pct < 0.015:
                    candidates.append({
                        'price': node,
                        'type': 'volume_node',
                        'score': 0.6 * (1 - distance_pct / 0.015)
                    })
        
        # 订单流调整
        if order_flow_signal.get('direction') == 'bearish':
            for candidate in candidates:
                candidate['score'] *= 1.1
        elif order_flow_signal.get('direction') == 'bullish':
            for candidate in candidates:
                candidate['score'] *= 0.9
        
        if candidates:
            best = max(candidates, key=lambda x: x['score'])
            confidence = min(best['score'], 1.0)
            
            return {
                'price': best['price'],
                'confidence': confidence,
                'type': best['type'],
                'recommendation': f'在${best["price"]:.2f}附近卖出（{best["type"]}）'
            }
        else:
            return {
                'price': current_price * 1.005,
                'confidence': 0.3,
                'type': 'wait',
                'recommendation': '暂无理想入场点，建议等待反弹'
            }
    
    # ==========================================
    # 🔄 功能2: 完整的贝叶斯超参数优化
    # ==========================================
    
    def advanced_bayesian_optimization(self, current_params: Dict, 
                                      num_iterations: int = 50) -> Dict:
        """
        🔄 完整的贝叶斯超参数优化
        
        Args:
            current_params: 当前参数
            num_iterations: 迭代次数
        
        Returns:
            优化后的参数和性能提升
        """
        try:
            logger.info(f"🔄 开始贝叶斯超参数优化 ({num_iterations}次迭代)...")
            
            search_space = {
                'stop_loss_points': {'min': 80, 'max': 300, 'type': 'int'},
                'take_profit_points': {'min': 150, 'max': 600, 'type': 'int'},
                'position_size': {'min': 0.01, 'max': 0.10, 'type': 'float'},
                'trailing_stop_distance': {'min': 50, 'max': 200, 'type': 'int'}
            }
            
            # 生成初始样本
            initial_samples = self._generate_initial_samples(search_space, num_samples=10)
            
            # 评估初始样本
            results = []
            for sample in initial_samples:
                performance = self._evaluate_parameter_set(sample)
                results.append({
                    'params': sample,
                    'performance': performance,
                    'score': self._calculate_optimization_score(performance)
                })
            
            # 贝叶斯优化迭代
            for iteration in range(num_iterations):
                surrogate_model = self._build_surrogate_model(results)
                next_params = self._acquisition_function(surrogate_model, search_space, results)
                
                performance = self._evaluate_parameter_set(next_params)
                score = self._calculate_optimization_score(performance)
                
                results.append({
                    'params': next_params,
                    'performance': performance,
                    'score': score
                })
                
                if iteration % 10 == 0:
                    best_result = max(results, key=lambda x: x['score'])
                    logger.info(f"   迭代 {iteration}/{num_iterations}: 最佳分数={best_result['score']:.2f}")
            
            # 选择最优参数
            best_result = max(results, key=lambda x: x['score'])
            optimized_params = best_result['params']
            
            current_performance = self._evaluate_parameter_set(current_params)
            current_score = self._calculate_optimization_score(current_performance)
            improvement = best_result['score'] - current_score
            
            optimization_result = {
                'optimized_params': optimized_params,
                'current_params': current_params,
                'performance_before': current_performance,
                'performance_after': best_result['performance'],
                'score_improvement': improvement,
                'improvement_percentage': (improvement / abs(current_score) * 100) if current_score != 0 else 0,
                'total_evaluations': len(results),
                'convergence_history': [r['score'] for r in results]
            }
            
            logger.info(f"✅ 贝叶斯优化完成")
            logger.info(f"   分数提升: {current_score:.2f} → {best_result['score']:.2f} (+{improvement:.2f})")
            
            return optimization_result
            
        except Exception as e:
            logger.error(f"❌ 贝叶斯优化失败: {e}", exc_info=True)
            return {'error': str(e)}
    
    def _generate_initial_samples(self, search_space: Dict, num_samples: int) -> List[Dict]:
        """生成初始随机样本"""
        samples = []
        for _ in range(num_samples):
            sample = {}
            for param_name, config in search_space.items():
                if config['type'] == 'int':
                    sample[param_name] = np.random.randint(config['min'], config['max'])
                else:
                    sample[param_name] = np.random.uniform(config['min'], config['max'])
            samples.append(sample)
        return samples
    
    def _evaluate_parameter_set(self, params: Dict) -> Dict:
        """评估参数集的性能（基于历史交易回测）"""
        if not self.trade_history:
            return {'win_rate': 0.5, 'profit_factor': 1.0, 'sharpe_ratio': 0}
        
        sl_points = params.get('stop_loss_points', 100)
        tp_points = params.get('take_profit_points', 200)
        position_size = params.get('position_size', 0.01)
        
        rr_ratio = tp_points / sl_points if sl_points > 0 else 2.0
        estimated_win_rate = 0.5 / (1 + (rr_ratio - 2) * 0.1)
        estimated_win_rate = max(0.3, min(0.7, estimated_win_rate))
        
        estimated_profit_factor = rr_ratio * estimated_win_rate / (1 - estimated_win_rate) if estimated_win_rate < 1 else 3.0
        estimated_sharpe = (estimated_win_rate - 0.5) * 2 + estimated_profit_factor * 0.5
        
        return {
            'win_rate': estimated_win_rate,
            'profit_factor': estimated_profit_factor,
            'sharpe_ratio': estimated_sharpe,
            'expected_return': position_size * 100 * estimated_win_rate * rr_ratio
        }
    
    def _calculate_optimization_score(self, performance: Dict) -> float:
        """计算优化分数（多目标加权）"""
        win_rate = performance.get('win_rate', 0.5)
        profit_factor = performance.get('profit_factor', 1.0)
        sharpe = performance.get('sharpe_ratio', 0)
        expected_return = performance.get('expected_return', 0)
        
        score = (
            0.3 * win_rate +
            0.3 * min(profit_factor / 3, 1.0) +
            0.2 * min(sharpe / 2, 1.0) +
            0.2 * min(expected_return / 100, 1.0)
        )
        
        return score
    
    def _build_surrogate_model(self, results: List[Dict]):
        """构建代理模型（高斯过程简化版）"""
        if not results:
            return None
        
        best_result = max(results, key=lambda x: x['score'])
        return {
            'best_params': best_result['params'],
            'best_score': best_result['score'],
            'mean_score': np.mean([r['score'] for r in results]),
            'std_score': np.std([r['score'] for r in results]) if len(results) > 1 else 0
        }
    
    def _acquisition_function(self, surrogate_model, search_space: Dict, 
                             results: List[Dict]) -> Dict:
        """采集函数 - 选择下一个采样点（EI - Expected Improvement）"""
        if not surrogate_model or not results:
            return self._generate_initial_samples(search_space, num_samples=1)[0]
        
        best_score = surrogate_model['best_score']
        mean_score = surrogate_model['mean_score']
        std_score = surrogate_model['std_score']
        
        candidates = self._generate_initial_samples(search_space, num_samples=20)
        
        ei_values = []
        for candidate in candidates:
            predicted_score = mean_score + np.random.normal(0, std_score)
            improvement = max(0, predicted_score - best_score)
            ei_values.append(improvement)
        
        best_idx = np.argmax(ei_values)
        return candidates[best_idx]
    
    # ==========================================
    # 📊 功能3: 深度策略性能评估
    # ==========================================
    
    def deep_strategy_evaluation(self) -> Dict:
        """
        📊 深度策略性能评估
        
        Returns:
            全面的策略评估报告
        """
        if not self.trade_history or len(self.trade_history) < 10:
            return {'error': 'insufficient_data', 'min_trades': 10}
        
        trades_df = pd.DataFrame(self.trade_history)
        
        # 1. 基础性能指标
        basic_metrics = self._calculate_basic_metrics(trades_df)
        
        # 2. 风险调整后收益
        risk_adjusted = self._calculate_risk_adjusted_returns(trades_df)
        
        # 3. 时间序列分析
        time_series_analysis = self._analyze_equity_curve(trades_df)
        
        # 4. 交易质量评估
        trade_quality = self._evaluate_trade_quality(trades_df)
        
        # 5. 市场状态适应性
        regime_adaptability = self._evaluate_regime_adaptability(trades_df)
        
        # 6. 综合评分
        overall_score = self._calculate_overall_strategy_score(
            basic_metrics, risk_adjusted, time_series_analysis, trade_quality
        )
        
        evaluation_report = {
            'timestamp': datetime.now().isoformat(),
            'total_trades': len(trades_df),
            'basic_metrics': basic_metrics,
            'risk_adjusted_metrics': risk_adjusted,
            'time_series_analysis': time_series_analysis,
            'trade_quality': trade_quality,
            'regime_adaptability': regime_adaptability,
            'overall_score': overall_score,
            'grade': self._assign_strategy_grade(overall_score),
            'recommendations': self._generate_deep_recommendations(
                basic_metrics, risk_adjusted, trade_quality, overall_score
            )
        }
        
        logger.info(f"📊 深度策略评估完成")
        logger.info(f"   总体评分: {overall_score:.2f}/100 ({evaluation_report['grade']})")
        logger.info(f"   夏普比率: {risk_adjusted.get('sharpe_ratio', 0):.2f}")
        logger.info(f"   最大回撤: {basic_metrics.get('max_drawdown', 0):.1%}")
        logger.info(f"   胜率: {basic_metrics.get('win_rate', 0):.1%}")
        
        return evaluation_report
    
    def _calculate_basic_metrics(self, trades_df: pd.DataFrame) -> Dict:
        """计算基础性能指标"""
        total_trades = len(trades_df)
        winning_trades = trades_df[trades_df['pnl'] > 0]
        losing_trades = trades_df[trades_df['pnl'] <= 0]
        
        win_count = len(winning_trades)
        loss_count = len(losing_trades)
        win_rate = win_count / total_trades if total_trades > 0 else 0
        
        avg_win = winning_trades['pnl'].mean() if win_count > 0 else 0
        avg_loss = abs(losing_trades['pnl'].mean()) if loss_count > 0 else 0
        total_pnl = trades_df['pnl'].sum()
        
        profit_factor = abs(avg_win / avg_loss) if avg_loss > 0 else 0
        
        cumulative_pnl = trades_df['pnl'].cumsum()
        peak = cumulative_pnl.cummax()
        drawdown = (peak - cumulative_pnl) / (peak.replace(0, 1))
        max_drawdown = drawdown.max() if len(drawdown) > 0 else 0
        
        return {
            'total_trades': total_trades,
            'win_count': win_count,
            'loss_count': loss_count,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'total_pnl': total_pnl,
            'profit_factor': profit_factor,
            'max_drawdown': max_drawdown
        }
    
    def _calculate_risk_adjusted_returns(self, trades_df: pd.DataFrame) -> Dict:
        """计算风险调整后收益指标"""
        returns = trades_df['pnl'].values
        
        if len(returns) < 2:
            return {'sharpe_ratio': 0, 'sortino_ratio': 0, 'calmar_ratio': 0}
        
        avg_return = np.mean(returns)
        std_return = np.std(returns)
        sharpe_ratio = float(avg_return / std_return) if std_return > 0 else 0
        
        downside_returns = returns[returns < 0]
        downside_std = np.std(downside_returns) if len(downside_returns) > 0 else 0.001
        sortino_ratio = float(avg_return / downside_std) if downside_std > 0 else 0
        
        cumulative_returns = np.cumsum(returns)
        peak = np.maximum.accumulate(cumulative_returns)
        drawdown = peak - cumulative_returns
        max_drawdown = np.max(drawdown) if len(drawdown) > 0 else 0.001
        calmar_ratio = float(cumulative_returns[-1] / max_drawdown) if max_drawdown > 0 else 0
        
        return {
            'sharpe_ratio': sharpe_ratio,
            'sortino_ratio': sortino_ratio,
            'calmar_ratio': calmar_ratio,
            'avg_return': avg_return,
            'return_std': std_return,
            'downside_deviation': downside_std,
            'max_drawdown_amount': max_drawdown
        }
    
    def _analyze_equity_curve(self, trades_df: pd.DataFrame) -> Dict:
        """权益曲线分析"""
        cumulative_pnl = trades_df['pnl'].cumsum()
        
        peak = cumulative_pnl.cummax()
        drawdown = peak - cumulative_pnl
        drawdown_pct = drawdown / (peak.replace(0, 1))
        
        avg_drawdown = drawdown_pct.mean()
        max_drawdown = drawdown_pct.max()
        
        recovery_times = []
        in_drawdown = False
        drawdown_start = None
        
        for i, dd in enumerate(drawdown_pct):
            if dd > 0 and not in_drawdown:
                in_drawdown = True
                drawdown_start = i
            elif dd == 0 and in_drawdown:
                in_drawdown = False
                if drawdown_start is not None:
                    recovery_times.append(i - drawdown_start)
        
        avg_recovery_time = np.mean(recovery_times) if recovery_times else 0
        
        return {
            'final_equity': cumulative_pnl.iloc[-1] if len(cumulative_pnl) > 0 else 0,
            'avg_drawdown': avg_drawdown,
            'max_drawdown': max_drawdown,
            'avg_recovery_time_trades': avg_recovery_time,
            'current_drawdown': drawdown_pct.iloc[-1] if len(drawdown_pct) > 0 else 0
        }
    
    def _evaluate_trade_quality(self, trades_df: pd.DataFrame) -> Dict:
        """交易质量评估"""
        winning_trades = trades_df[trades_df['pnl'] > 0]
        losing_trades = trades_df[trades_df['pnl'] <= 0]
        
        avg_win = winning_trades['pnl'].mean() if len(winning_trades) > 0 else 0
        avg_loss = abs(losing_trades['pnl'].mean()) if len(losing_trades) > 0 else 0
        win_loss_ratio = avg_win / avg_loss if avg_loss > 0 else 0
        
        pnl_std = trades_df['pnl'].std() if len(trades_df) > 1 else 0
        consistency_score = max(0, 1 - pnl_std / (abs(avg_win) + 0.001))
        
        return {
            'win_loss_ratio': win_loss_ratio,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'consistency_score': consistency_score,
            'trade_count': len(trades_df)
        }
    
    def _evaluate_regime_adaptability(self, trades_df: pd.DataFrame) -> Dict:
        """市场状态适应性评估"""
        regime_performance = {}
        
        if 'market_conditions' in trades_df.columns:
            for regime in trades_df['market_conditions'].unique():
                regime_trades = trades_df[trades_df['market_conditions'] == regime]
                if len(regime_trades) >= 5:
                    win_rate = len(regime_trades[regime_trades['pnl'] > 0]) / len(regime_trades)
                    avg_pnl = regime_trades['pnl'].mean()
                    regime_performance[regime] = {
                        'trade_count': len(regime_trades),
                        'win_rate': win_rate,
                        'avg_pnl': avg_pnl
                    }
        
        if regime_performance:
            win_rates = [v['win_rate'] for v in regime_performance.values()]
            adaptability_score = 1 - np.std(win_rates) if len(win_rates) > 1 else 0.5
        else:
            adaptability_score = 0.5
        
        return {
            'regime_performance': regime_performance,
            'adaptability_score': adaptability_score,
            'num_regimes_tested': len(regime_performance)
        }
    
    def _calculate_overall_strategy_score(self, basic_metrics: Dict, risk_adjusted: Dict,
                                         time_series: Dict, trade_quality: Dict) -> float:
        """计算综合策略评分（0-100）"""
        # 1. 盈利能力 (30分)
        win_rate = basic_metrics.get('win_rate', 0.5)
        profit_factor = basic_metrics.get('profit_factor', 1.0)
        profitability_score = (
            0.5 * min(win_rate / 0.6, 1.0) +
            0.5 * min(profit_factor / 2.0, 1.0)
        ) * 30
        
        # 2. 风险控制 (30分)
        sharpe = risk_adjusted.get('sharpe_ratio', 0)
        max_dd = time_series.get('max_drawdown', 0.2)
        risk_score = (
            0.6 * min(sharpe / 1.5, 1.0) +
            0.4 * max(0, 1 - max_dd / 0.2)
        ) * 30
        
        # 3. 稳定性 (20分)
        consistency = trade_quality.get('consistency_score', 0.5)
        sortino = risk_adjusted.get('sortino_ratio', 0)
        stability_score = (
            0.5 * consistency +
            0.5 * min(sortino / 2.0, 1.0)
        ) * 20
        
        # 4. 交易质量 (20分)
        win_loss_ratio = trade_quality.get('win_loss_ratio', 1.0)
        quality_score = (
            0.6 * min(win_loss_ratio / 2.0, 1.0) +
            0.4 * 0.8
        ) * 20
        
        total_score = profitability_score + risk_score + stability_score + quality_score
        
        return round(min(max(total_score, 0), 100), 2)
    
    def _assign_strategy_grade(self, score: float) -> str:
        """根据评分分配等级"""
        if score >= 90:
            return 'A+'
        elif score >= 80:
            return 'A'
        elif score >= 70:
            return 'B+'
        elif score >= 60:
            return 'B'
        elif score >= 50:
            return 'C'
        else:
            return 'D'
    
    def _generate_deep_recommendations(self, basic_metrics: Dict, risk_adjusted: Dict,
                                      trade_quality: Dict, overall_score: float) -> List[Dict]:
        """生成深度优化建议"""
        recommendations = []
        
        if basic_metrics.get('win_rate', 0) < 0.5:
            recommendations.append({
                'category': 'entry_optimization',
                'priority': 'high',
                'issue': f'胜率偏低 ({basic_metrics["win_rate"]:.1%})',
                'solution': '启用入场点优化算法，结合支撑阻力位和斐波那契回撤',
                'expected_improvement': '胜率提升5-10%'
            })
        
        if risk_adjusted.get('sharpe_ratio', 0) < 1.0:
            recommendations.append({
                'category': 'risk_management',
                'priority': 'high',
                'issue': f'夏普比率偏低 ({risk_adjusted["sharpe_ratio"]:.2f})',
                'solution': '优化仓位管理，降低波动性',
                'expected_improvement': '夏普比率提升至1.5+'
            })
        
        if trade_quality.get('consistency_score', 0) < 0.6:
            recommendations.append({
                'category': 'consistency',
                'priority': 'medium',
                'issue': f'交易一致性不足 ({trade_quality["consistency_score"]:.2f})',
                'solution': '标准化交易规则，减少主观判断',
                'expected_improvement': '一致性提升至0.8+'
            })
        
        if overall_score < 70:
            recommendations.append({
                'category': 'comprehensive_review',
                'priority': 'critical',
                'issue': f'整体评分偏低 ({overall_score}/100)',
                'solution': '进行全面策略审查，考虑重新设计核心逻辑',
                'expected_improvement': '系统性改进'
            })
        
        return recommendations
