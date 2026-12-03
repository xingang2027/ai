"""
自我改进智能体 (Self-Improving Agent)

职责：
- 分析历史交易数据
- 识别成功/失败模式
- 提出优化建议
- 自动调整策略参数
- 持续学习和进化
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from loguru import logger

from src.agents.base_agent import BaseAgent


class SelfImprovingAgent(BaseAgent):
    """自我改进智能体"""
    
    def __init__(self, config: Dict = None):
        super().__init__("SelfImprovingAgent", config or {})
        
        # 配置参数
        self.min_trades_for_analysis = 10  # 最少交易次数才进行分析
        self.optimization_frequency = 24   # 优化频率（小时）
        self.max_parameter_change = 0.3    # 最大参数变化幅度（30%）
        
        # 数据存储
        self.trade_history = []
        self.performance_metrics = {}
        self.optimization_history = []
        self.knowledge_base = {}  # ✅ Phase 2: 知识图谱
        self.time_pattern_analysis = {}  # ✅ Phase 2: 时间模式分析
        self.market_regime_stats = {}  # ✅ Phase 2: 市场状态统计
        
        # ✅ Phase 3: 自动优化引擎数据
        self.ab_test_results = {}  # A/B测试结果
        self.parameter_search_space = {}  # 参数搜索空间
        self.optimization_candidates = []  # 优化候选方案
        self.rollback_history = []  # 回滚历史
        self.current_optimization_config = None  # 当前优化配置
        
        # ✅ Phase 4: 持续学习系统数据
        self.strategy_library = {}  # 策略库
        self.current_strategy_id = None  # 当前使用的策略ID
        self.market_regime_classifier = None  # 市场状态分类器
        self.evolution_log = []  # 进化日志
        self.learning_metrics = {  # 学习指标
            'total_learning_cycles': 0,
            'successful_adaptations': 0,
            'failed_adaptations': 0,
            'avg_adaptation_time': 0,
            'knowledge_growth_rate': 0
        }
        self.persistence_path = 'data/self_improving_knowledge.json'  # 持久化路径
        
        # 上次优化时间
        self.last_optimization_time = None
        
        # ✅ Phase 4: 自动初始化策略库
        self.initialize_strategy_library()
        
        logger.info(f"✅ {self.name} 初始化完成")
    
    def analyze_simple(self, market_data: Dict = None) -> Dict:
        """
        简化版分析 - 用于fast_mode，快速返回策略选择结果
        
        Args:
            market_data: 市场数据
        
        Returns:
            简化的分析结果
        """
        result = {
            'agent_name': self.name,
            'signal_type': 'HOLD',
            'signal_value': 0,
            'confidence': 0.3,
            'reasoning': '快速分析模式',
            'suggestions': [],
            'timestamp': datetime.now().isoformat()
        }
        
        try:
            if market_data and 'candles' in market_data:
                current_regime = self.classify_market_regime(market_data)
                selected_strategy = self.select_optimal_strategy(current_regime)
                
                result['market_regime'] = current_regime
                result['selected_strategy'] = selected_strategy
                result['strategy_name'] = self.strategy_library[selected_strategy]['name']
                result['reasoning'] = f"快速模式: 当前市场状态={current_regime}, 策略={self.strategy_library[selected_strategy]['name']}"
                result['confidence'] = 0.5
        except Exception as e:
            logger.debug(f"快速分析失败: {e}")
        
        return result
    
    def analyze(self, market_data: Dict = None, account_info: Dict = None) -> Dict:
        """
        分析交易表现并提出改进建议
        
        Args:
            market_data: 市场数据
            account_info: 账户信息
        
        Returns:
            分析结果和建议
        """
        result = {
            'agent_name': self.name,
            'signal_type': 'HOLD',
            'signal_value': 0,
            'confidence': 0.0,
            'reasoning': '',
            'suggestions': [],
            'timestamp': datetime.now().isoformat()
        }
        
        # 🎯 Phase 4: 根据市场状态自动选择最优策略
        try:
            if market_data and 'candles' in market_data:
                # 有市场数据，基于技术指标识别市场状态
                current_regime = self.classify_market_regime(market_data)
                logger.info(f"🌍 当前市场状态: {current_regime}")
                
                # 自动选择最优策略
                selected_strategy = self.select_optimal_strategy(current_regime)
                logger.info(f"🎯 已自动切换策略: {self.strategy_library[selected_strategy]['name']}")
                
                result['market_regime'] = current_regime
                result['selected_strategy'] = selected_strategy
                result['strategy_name'] = self.strategy_library[selected_strategy]['name']
            else:
                # 无市场数据，使用默认策略
                logger.warning("⚠️  无市场数据，使用当前策略")
        except Exception as e:
            logger.error(f"❌ 策略选择失败: {e}")
        
        # 检查是否有足够的交易数据
        if len(self.trade_history) < self.min_trades_for_analysis:
            result['reasoning'] = f'交易数据不足 ({len(self.trade_history)}/{self.min_trades_for_analysis})'
            result['confidence'] = 0.0
            return result
        
        try:
            # 1. 计算性能指标
            metrics = self._calculate_performance_metrics()
            
            # 2. 识别模式（Phase 2 增强版）
            patterns = self._identify_patterns()
            
            # ✅ Phase 2: 提取洞察并存储到知识库
            self.extract_insights_from_analysis()
            
            # 3. 生成优化建议
            suggestions = self._generate_suggestions(metrics, patterns)
            
            # 4. 评估是否需要优化
            needs_optimization = self._check_if_optimization_needed(metrics)
            
            result['suggestions'] = suggestions
            result['metadata'] = {
                'metrics': metrics,
                'patterns': patterns,
                'needs_optimization': needs_optimization,
                'trade_count': len(self.trade_history),
                # ✅ Phase 2: 新增字段
                'knowledge_entries': len(self.knowledge_base),
                'time_analysis_summary': self.time_pattern_analysis,
                'market_regime_summary': self.market_regime_stats
            }
            
            if suggestions:
                result['reasoning'] = f'发现 {len(suggestions)} 个优化机会'
                result['confidence'] = min(0.9, len(suggestions) * 0.3)
            else:
                result['reasoning'] = '当前策略表现良好，无需优化'
                result['confidence'] = 0.8
            
        except Exception as e:
            logger.error(f"{self.name} 分析失败: {e}", exc_info=True)
            result['reasoning'] = f'分析失败: {str(e)}'
            result['confidence'] = 0.0
        
        return result
    
    def record_trade(self, trade_data: Dict):
        """
        记录交易数据
        
        Args:
            trade_data: 交易数据字典
        """
        try:
            trade_record = {
                'timestamp': datetime.now().isoformat(),
                'symbol': trade_data.get('symbol', 'XAUUSD'),
                'direction': trade_data.get('direction', 0),  # 1=BUY, -1=SELL
                'entry_price': trade_data.get('entry_price', 0),
                'exit_price': trade_data.get('exit_price', 0),
                'volume': trade_data.get('volume', 0),
                'pnl': trade_data.get('pnl', 0),
                'pnl_percentage': trade_data.get('pnl_percentage', 0),
                'duration_minutes': trade_data.get('duration_minutes', 0),
                'stop_loss': trade_data.get('stop_loss', 0),
                'take_profit': trade_data.get('take_profit', 0),
                'exit_reason': trade_data.get('exit_reason', 'unknown'),
                'market_conditions': trade_data.get('market_conditions', {})
            }
            
            self.trade_history.append(trade_record)
            
            # 保持历史记录在合理范围内（最多1000条）
            if len(self.trade_history) > 1000:
                self.trade_history = self.trade_history[-1000:]
            
            logger.debug(f"{self.name} 记录交易: PnL=${trade_record['pnl']:.2f}")
            
        except Exception as e:
            logger.error(f"{self.name} 记录交易失败: {e}")
    
    def calculate_agent_accuracies(self) -> Dict[str, float]:
        """
        计算各Agent的历史准确率
        
        Returns:
            Dict: {agent_name: accuracy_rate}
        """
        if len(self.trade_history) < 5:
            return {}
        
        agent_stats = {}
        
        for trade in self.trade_history:
            agent_signals = trade.get('market_conditions', {}).get('agent_signals', {})
            if not agent_signals:
                continue
            
            trade_direction = trade.get('direction', 0)
            pnl = trade.get('pnl', 0)
            is_profitable = pnl > 0
            
            for agent_name, signal in agent_signals.items():
                if agent_name not in agent_stats:
                    agent_stats[agent_name] = {'correct': 0, 'total': 0}
                
                try:
                    signal_action = signal.get('action', signal.get('signal_type', 'HOLD')).upper()
                    if signal_action in ['BUY', 'STRONG_BUY']:
                        signal_direction = 1
                    elif signal_action in ['SELL', 'STRONG_SELL']:
                        signal_direction = -1
                    else:
                        signal_direction = 0
                    
                    if signal_direction != 0:
                        agent_stats[agent_name]['total'] += 1
                        if (signal_direction == trade_direction and is_profitable) or \
                           (signal_direction != trade_direction and not is_profitable):
                            agent_stats[agent_name]['correct'] += 1
                except:
                    continue
        
        accuracies = {}
        for agent_name, stats in agent_stats.items():
            if stats['total'] > 0:
                accuracies[agent_name] = stats['correct'] / stats['total']
        
        return accuracies
    
    def optimize_parameters(self, current_params: Dict, use_advanced_optimization: bool = True) -> Dict:
        """
        优化策略参数（Phase 3 增强版）
        
        Args:
            current_params: 当前策略参数
            use_advanced_optimization: 是否使用高级优化（贝叶斯+A/B测试）
        
        Returns:
            优化后的参数
        """
        if len(self.trade_history) < self.min_trades_for_analysis:
            logger.warning(f"{self.name} 交易数据不足，跳过参数优化")
            return current_params
        
        try:
            logger.info(f"{self.name} 开始参数优化...")
            
            # 计算性能指标
            metrics_before = self._calculate_performance_metrics()
            
            if use_advanced_optimization and self.parameter_search_space:
                # ✅ Phase 3: 使用高级优化
                optimized_params = self._advanced_optimization(current_params, metrics_before)
            else:
                # 传统优化方法
                optimized_params = self._traditional_optimization(current_params, metrics_before)
            
            # 计算优化后指标
            metrics_after = self._calculate_performance_metrics()
            
            # 记录优化历史（包含前后对比）
            optimization_record = {
                'timestamp': datetime.now().isoformat(),
                'changes': [],
                'metrics_before': metrics_before,
                'metrics_after': metrics_after,
                'trade_count': len(self.trade_history),
                'optimization_type': 'advanced' if use_advanced_optimization else 'traditional'
            }
            
            # 记录参数变化
            for param_name in current_params:
                if param_name in optimized_params and current_params[param_name] != optimized_params[param_name]:
                    optimization_record['changes'].append({
                        'param': param_name,
                        'old': current_params[param_name],
                        'new': optimized_params[param_name]
                    })
            
            if optimization_record['changes']:
                self.optimization_history.append(optimization_record)
                
                # 保持优化历史在合理范围内
                if len(self.optimization_history) > 100:
                    self.optimization_history = self.optimization_history[-100:]
                
                self.last_optimization_time = datetime.now()
                
                logger.info(f"{self.name} 参数优化完成，应用 {len(optimization_record['changes'])} 项更改")
                for change in optimization_record['changes']:
                    logger.info(f"  - {change['param']}: {change['old']} → {change['new']}")
            else:
                logger.info(f"{self.name} 当前参数已最优，无需调整")
            
            return optimized_params
            
        except Exception as e:
            logger.error(f"{self.name} 参数优化失败: {e}", exc_info=True)
            return current_params
    
    def _traditional_optimization(self, current_params: Dict, metrics: Dict) -> Dict:
        """
        传统优化方法（基于规则）
        
        Args:
            current_params: 当前参数
            metrics: 性能指标
        
        Returns:
            优化后的参数
        """
        optimized_params = current_params.copy()
        
        # 1. 优化止损距离
        if metrics.get('avg_loss', 0) > 0 and metrics.get('win_rate', 1) < 0.5:
            current_sl = current_params.get('stop_loss_points', 100)
            suggested_sl = min(current_sl * 1.2, current_sl + 50)
            change_amount = abs(suggested_sl - current_sl) / current_sl if current_sl > 0 else 0
            
            if change_amount <= self.max_parameter_change:
                optimized_params['stop_loss_points'] = int(suggested_sl)
        
        # 2. 优化止盈距离
        if metrics.get('profit_factor', 2) < 1.5:
            current_tp = current_params.get('take_profit_points', 200)
            suggested_tp = current_tp * 1.15
            change_amount = abs(suggested_tp - current_tp) / current_tp if current_tp > 0 else 0
            
            if change_amount <= self.max_parameter_change:
                optimized_params['take_profit_points'] = int(suggested_tp)
        
        # 3. 优化仓位大小
        if metrics.get('max_drawdown', 0) > 0.1:
            current_pos = current_params.get('position_size', 0.01)
            suggested_pos = max(current_pos * 0.8, 0.01)
            optimized_params['position_size'] = round(suggested_pos, 3)
        
        return optimized_params
    
    def _advanced_optimization(self, current_params: Dict, metrics: Dict) -> Dict:
        """
        高级优化方法（贝叶斯优化 + A/B测试）
        
        Args:
            current_params: 当前参数
            metrics: 性能指标
        
        Returns:
            优化后的参数
        """
        # 1. 生成候选方案
        candidates = self.generate_optimization_candidates(num_candidates=5)
        
        if not candidates:
            logger.warning("⚠️ 无法生成候选方案，使用传统优化")
            return self._traditional_optimization(current_params, metrics)
        
        # 2. 选择最佳候选（基于历史表现预测）
        best_candidate = self._evaluate_candidates(candidates, current_params, metrics)
        
        # 3. 启动A/B测试验证（等待完成后再应用）
        test_name = f"opt_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.start_ab_test(
            test_name=test_name,
            control_params=current_params,
            test_params=best_candidate,
            duration_trades=10,
            callback=lambda winner: self.on_ab_test_complete(winner)
        )
        
        logger.info(f"🧪 已启动A/B测试验证优化效果（等待完成后再应用）")
        logger.info(f"   测试名称: {test_name}")
        logger.info(f"   候选参数: {best_candidate}")
        
        return best_candidate
    
    def on_ab_test_complete(self, winner_params: Dict):
        """A/B测试完成后的回调 - 应用胜出参数"""
        logger.info(f"✅ A/B测试完成，应用胜出参数: {winner_params}")
        self.apply_optimization(
            new_params=winner_params,
            reason="A/B测试胜出"
        )
    
    def _evaluate_candidates(self, candidates: List[Dict], 
                           current_params: Dict, metrics: Dict) -> Dict:
        """
        评估候选方案并选择最佳
        
        Args:
            candidates: 候选方案列表
            current_params: 当前参数
            metrics: 当前性能指标
        
        Returns:
            最佳候选方案
        """
        if not candidates:
            return current_params
        
        # 简单评分：基于与历史最优的相似度
        best_params = self._get_best_historical_params()
        
        scores = []
        for candidate in candidates:
            score = 0
            
            # 计算与历史最优的相似度
            if best_params:
                similarity = 0
                count = 0
                for param_name in candidate:
                    if param_name in best_params:
                        diff = abs(candidate[param_name] - best_params[param_name])
                        max_val = self.parameter_search_space.get(param_name, {}).get('max', 1)
                        normalized_diff = diff / max_val if max_val > 0 else 0
                        similarity += (1 - normalized_diff)
                        count += 1
                
                if count > 0:
                    score = similarity / count
            
            # 考虑当前问题
            if metrics.get('win_rate', 1) < 0.5 and 'stop_loss_points' in candidate:
                score += 0.2  # 优先调整止损
            
            if metrics.get('max_drawdown', 0) > 0.1 and 'position_size' in candidate:
                score += 0.3  # 优先调整仓位
            
            scores.append((candidate, score))
        
        # 选择得分最高的
        best_candidate = max(scores, key=lambda x: x[1])[0]
        
        logger.info(f"✅ 从 {len(candidates)} 个候选中选择了最佳方案")
        
        return best_candidate
    
    def _calculate_performance_metrics(self) -> Dict:
        """计算性能指标"""
        if not self.trade_history:
            return {}
        
        trades_df = pd.DataFrame(self.trade_history)
        
        # 基本统计
        total_trades = len(trades_df)
        winning_trades = trades_df[trades_df['pnl'] > 0]
        losing_trades = trades_df[trades_df['pnl'] <= 0]
        
        win_count = len(winning_trades)
        loss_count = len(losing_trades)
        win_rate = win_count / total_trades if total_trades > 0 else 0
        
        # 盈亏统计
        avg_win = winning_trades['pnl'].mean() if win_count > 0 else 0
        avg_loss = abs(losing_trades['pnl'].mean()) if loss_count > 0 else 0
        total_pnl = trades_df['pnl'].sum()
        
        # 盈亏比
        profit_factor = abs(avg_win / avg_loss) if avg_loss > 0 else 0
        
        # 最大回撤
        cumulative_pnl = trades_df['pnl'].cumsum()
        peak = cumulative_pnl.cummax()
        drawdown = (peak - cumulative_pnl) / (peak.replace(0, 1))
        max_drawdown = drawdown.max() if len(drawdown) > 0 else 0
        
        # 平均持仓时间
        avg_duration = trades_df['duration_minutes'].mean()
        
        metrics = {
            'total_trades': total_trades,
            'win_count': win_count,
            'loss_count': loss_count,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'total_pnl': total_pnl,
            'profit_factor': profit_factor,
            'max_drawdown': max_drawdown,
            'avg_duration_minutes': avg_duration,
            'expectancy': (win_rate * avg_win) - ((1 - win_rate) * avg_loss)
        }
        
        self.performance_metrics = metrics
        return metrics
    
    def _identify_patterns(self) -> Dict:
        """识别交易模式（Phase 2 增强版）"""
        if not self.trade_history:
            return {}
        
        trades_df = pd.DataFrame(self.trade_history)
        
        patterns = {
            'best_timeframe': None,
            'worst_timeframe': None,
            'best_direction': None,
            'common_exit_reasons': {},
            'profitable_patterns': [],
            'losing_patterns': [],
            # ✅ Phase 2: 新增高级分析
            'time_based_analysis': self._analyze_time_patterns(trades_df),
            'market_regime_performance': self._analyze_market_regimes(trades_df),
            'advanced_metrics': self._calculate_advanced_metrics(trades_df)
        }
        
        try:
            # 分析退出原因
            if 'exit_reason' in trades_df.columns:
                exit_reasons = trades_df['exit_reason'].value_counts().to_dict()
                patterns['common_exit_reasons'] = exit_reasons
            
            # 分析方向表现
            if 'direction' in trades_df.columns and 'pnl' in trades_df.columns:
                direction_stats = trades_df.groupby('direction')['pnl'].agg(['mean', 'count'])
                if len(direction_stats) > 0:
                    best_dir = direction_stats['mean'].idxmax()
                    patterns['best_direction'] = 'BUY' if best_dir == 1 else 'SELL'
            
            # 识别盈利模式
            profitable = trades_df[trades_df['pnl'] > 0]
            if len(profitable) > 3:
                patterns['profitable_patterns'].append({
                    'description': f'平均盈利 ${profitable["pnl"].mean():.2f}',
                    'count': len(profitable)
                })
            
            # 识别亏损模式
            losing = trades_df[trades_df['pnl'] <= 0]
            if len(losing) > 3:
                patterns['losing_patterns'].append({
                    'description': f'平均亏损 ${losing["pnl"].mean():.2f}',
                    'count': len(losing)
                })
        
        except Exception as e:
            logger.warning(f"{self.name} 模式识别失败: {e}")
        
        return patterns
    
    def _generate_suggestions(self, metrics: Dict, patterns: Dict) -> List[Dict]:
        """生成优化建议"""
        suggestions = []
        
        if not metrics:
            return suggestions
        
        # 1. 胜率过低
        if metrics.get('win_rate', 0) < 0.4:
            suggestions.append({
                'type': 'WARNING',
                'priority': 'HIGH',
                'title': '胜率偏低',
                'description': f'当前胜率 {metrics["win_rate"]:.1%}，建议优化入场时机',
                'action': 'review_entry_criteria'
            })
        
        # 2. 盈亏比不佳
        if metrics.get('profit_factor', 0) < 1.5:
            suggestions.append({
                'type': 'WARNING',
                'priority': 'MEDIUM',
                'title': '盈亏比不理想',
                'description': f'盈亏比 {metrics["profit_factor"]:.2f}，建议调整止盈止损比例',
                'action': 'adjust_risk_reward'
            })
        
        # 3. 回撤过大
        if metrics.get('max_drawdown', 0) > 0.15:
            suggestions.append({
                'type': 'CRITICAL',
                'priority': 'HIGH',
                'title': '回撤过大',
                'description': f'最大回撤 {metrics["max_drawdown"]:.1%}，建议降低仓位或收紧止损',
                'action': 'reduce_position_size'
            })
        
        # 4. 期望值为负
        if metrics.get('expectancy', 0) < 0:
            suggestions.append({
                'type': 'CRITICAL',
                'priority': 'CRITICAL',
                'title': '策略期望值为负',
                'description': f'期望值 ${metrics["expectancy"]:.2f}/笔，建议暂停交易并重新评估策略',
                'action': 'pause_and_review'
            })
        
        # 5. 平均持仓时间异常
        avg_duration = metrics.get('avg_duration_minutes', 0)
        if avg_duration > 1440:  # 超过24小时
            suggestions.append({
                'type': 'INFO',
                'priority': 'LOW',
                'title': '持仓时间过长',
                'description': f'平均持仓 {avg_duration/60:.1f} 小时，考虑添加时间止损',
                'action': 'add_time_stop'
            })
        
        return suggestions
    
    def _check_if_optimization_needed(self, metrics: Dict) -> bool:
        """检查是否需要进行优化"""
        # 检查上次优化时间
        if self.last_optimization_time:
            hours_since_last = (datetime.now() - self.last_optimization_time).total_seconds() / 3600
            if hours_since_last < self.optimization_frequency:
                return False
        
        # 检查关键指标
        if metrics.get('win_rate', 1) < 0.4:
            return True
        if metrics.get('profit_factor', 2) < 1.3:
            return True
        if metrics.get('max_drawdown', 0) > 0.15:
            return True
        if metrics.get('expectancy', 1) < 0:
            return True
        
        return False
    
    def get_evolution_report(self) -> Dict:
        """生成进化报告（Phase 3 增强版）"""
        # ✅ Phase 3: 获取优化效果追踪
        optimization_performance = self.track_optimization_performance()
        
        return {
            'agent_name': self.name,
            'total_trades_analyzed': len(self.trade_history),
            'current_metrics': self.performance_metrics,
            'optimizations_applied': len(self.optimization_history),
            'last_optimization': self.last_optimization_time.isoformat() if self.last_optimization_time else None,
            'recent_optimizations': self.optimization_history[-5:],  # 最近5次优化
            'knowledge_entries': len(self.knowledge_base),
            # ✅ Phase 2: 新增分析结果
            'time_pattern_analysis': self.time_pattern_analysis,
            'market_regime_stats': self.market_regime_stats,
            # ✅ Phase 3: 自动优化引擎信息
            'ab_tests': {
                'total_tests': len(self.ab_test_results),
                'active_tests': sum(1 for t in self.ab_test_results.values() if t['status'] == 'running'),
                'completed_tests': sum(1 for t in self.ab_test_results.values() if t['status'] == 'completed')
            },
            'optimization_performance': optimization_performance,
            'rollback_available': len(self.rollback_history) > 0,
            'current_config': self.current_optimization_config,
            'timestamp': datetime.now().isoformat()
        }
    
    # ==========================================
    # ✅ Phase 2: 高级分析方法
    # ==========================================
    
    def _analyze_time_patterns(self, trades_df: pd.DataFrame) -> Dict:
        """
        时间段分析 - 识别最佳交易时间
        
        Returns:
            时间模式分析结果
        """
        try:
            if 'timestamp' not in trades_df.columns or len(trades_df) < 5:
                return {}
            
            # 解析时间戳
            trades_df['datetime'] = pd.to_datetime(trades_df['timestamp'])
            trades_df['hour'] = trades_df['datetime'].dt.hour
            trades_df['day_of_week'] = trades_df['datetime'].dt.dayofweek
            trades_df['is_weekend'] = trades_df['day_of_week'].isin([5, 6])
            
            analysis = {
                'best_hours': [],
                'worst_hours': [],
                'best_days': [],
                'weekend_performance': None
            }
            
            # 按小时分析
            hourly_stats = trades_df.groupby('hour')['pnl'].agg(['mean', 'count', 'sum'])
            hourly_stats = hourly_stats[hourly_stats['count'] >= 2]  # 至少2笔交易
            
            if len(hourly_stats) > 0:
                # 找出最佳和最差的小时
                best_hours = hourly_stats.nlargest(3, 'mean').index.tolist()
                worst_hours = hourly_stats.nsmallest(3, 'mean').index.tolist()
                
                analysis['best_hours'] = [
                    {'hour': int(h), 'avg_pnl': float(hourly_stats.loc[h, 'mean']), 
                     'trades': int(hourly_stats.loc[h, 'count'])}
                    for h in best_hours
                ]
                analysis['worst_hours'] = [
                    {'hour': int(h), 'avg_pnl': float(hourly_stats.loc[h, 'mean']),
                     'trades': int(hourly_stats.loc[h, 'count'])}
                    for h in worst_hours
                ]
            
            # 按星期分析
            day_names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
            daily_stats = trades_df.groupby('day_of_week')['pnl'].agg(['mean', 'count'])
            daily_stats = daily_stats[daily_stats['count'] >= 2]
            
            if len(daily_stats) > 0:
                best_days = daily_stats.nlargest(2, 'mean').index.tolist()
                analysis['best_days'] = [
                    {'day': day_names[int(d)], 'avg_pnl': float(daily_stats.loc[d, 'mean']),
                     'trades': int(daily_stats.loc[d, 'count'])}
                    for d in best_days
                ]
            
            # 周末vs工作日表现
            if 'is_weekend' in trades_df.columns:
                weekend_stats = trades_df.groupby('is_weekend')['pnl'].mean()
                if len(weekend_stats) == 2:
                    analysis['weekend_performance'] = {
                        'weekday_avg': float(weekend_stats.get(False, 0)),
                        'weekend_avg': float(weekend_stats.get(True, 0))
                    }
            
            self.time_pattern_analysis = analysis
            logger.info(f"✅ 时间模式分析完成: 最佳时段={analysis.get('best_hours', [])}")
            
            return analysis
            
        except Exception as e:
            logger.warning(f"{self.name} 时间模式分析失败: {e}")
            return {}
    
    def _analyze_market_regimes(self, trades_df: pd.DataFrame) -> Dict:
        """
        市场状态分析 - 识别趋势/震荡市场的表现
        
        Returns:
            市场状态统计
        """
        try:
            if len(trades_df) < 5:
                return {}
            
            regime_stats = {
                'trending_market': {'trades': 0, 'win_rate': 0, 'avg_pnl': 0},
                'ranging_market': {'trades': 0, 'win_rate': 0, 'avg_pnl': 0},
                'high_volatility': {'trades': 0, 'win_rate': 0, 'avg_pnl': 0},
                'low_volatility': {'trades': 0, 'win_rate': 0, 'avg_pnl': 0}
            }
            
            # 根据持仓时间和盈亏判断市场状态
            for _, trade in trades_df.iterrows():
                duration = trade.get('duration_minutes', 0)
                pnl = trade.get('pnl', 0)
                pnl_pct = abs(pnl) / max(abs(trade.get('entry_price', 1)), 1) * 100
                
                # 简单分类逻辑（可根据实际情况优化）
                if duration < 60 and pnl_pct > 0.5:  # 快速大幅波动
                    regime = 'high_volatility'
                elif duration > 240:  # 长时间持仓
                    regime = 'trending_market'
                elif 30 <= duration <= 120:  # 中等时间
                    regime = 'ranging_market'
                else:
                    regime = 'low_volatility'
                
                regime_stats[regime]['trades'] += 1
                regime_stats[regime]['avg_pnl'] += pnl
                if pnl > 0:
                    regime_stats[regime]['win_rate'] += 1
            
            # 计算平均值和胜率
            for regime in regime_stats:
                stats = regime_stats[regime]
                if stats['trades'] > 0:
                    stats['avg_pnl'] /= stats['trades']
                    stats['win_rate'] /= stats['trades']
                else:
                    stats['avg_pnl'] = 0
                    stats['win_rate'] = 0
            
            self.market_regime_stats = regime_stats
            logger.info(f"✅ 市场状态分析完成")
            
            return regime_stats
            
        except Exception as e:
            logger.warning(f"{self.name} 市场状态分析失败: {e}")
            return {}
    
    def _calculate_advanced_metrics(self, trades_df: pd.DataFrame) -> Dict:
        """
        计算高级指标
        
        Returns:
            高级指标字典
        """
        try:
            if len(trades_df) < 5:
                return {}
            
            advanced = {}
            
            # 1. 连续盈利/亏损分析
            consecutive_wins = []
            consecutive_losses = []
            current_streak = 0
            
            for pnl in trades_df['pnl']:
                if pnl > 0:
                    if current_streak > 0:
                        current_streak += 1
                    else:
                        if current_streak < 0:
                            consecutive_losses.append(abs(current_streak))
                        current_streak = 1
                else:
                    if current_streak < 0:
                        current_streak -= 1
                    else:
                        if current_streak > 0:
                            consecutive_wins.append(current_streak)
                        current_streak = -1
            
            # 记录最后一个序列
            if current_streak > 0:
                consecutive_wins.append(current_streak)
            elif current_streak < 0:
                consecutive_losses.append(abs(current_streak))
            
            advanced['consecutive_wins'] = {
                'max': max(consecutive_wins) if consecutive_wins else 0,
                'avg': np.mean(consecutive_wins) if consecutive_wins else 0,
                'count': len(consecutive_wins)
            }
            
            advanced['consecutive_losses'] = {
                'max': max(consecutive_losses) if consecutive_losses else 0,
                'avg': np.mean(consecutive_losses) if consecutive_losses else 0,
                'count': len(consecutive_losses)
            }
            
            # 2. 风险调整收益 (Sharpe-like ratio)
            if len(trades_df) > 1:
                returns = trades_df['pnl'].values
                avg_return = np.mean(returns)
                std_return = np.std(returns)
                advanced['sharpe_ratio'] = float(avg_return / std_return) if std_return > 0 else 0
            
            # 3. 最大连续回撤
            cumulative = trades_df['pnl'].cumsum()
            peak = cumulative.cummax()
            drawdown = (peak - cumulative) / (peak.replace(0, 1))
            advanced['max_consecutive_drawdown'] = float(drawdown.max())
            
            # 4. 恢复因子 (Recovery Factor)
            total_profit = trades_df[trades_df['pnl'] > 0]['pnl'].sum()
            total_loss = abs(trades_df[trades_df['pnl'] <= 0]['pnl'].sum())
            max_dd = advanced.get('max_consecutive_drawdown', 0)
            advanced['recovery_factor'] = float(total_profit / max_dd) if max_dd > 0 else 0
            
            # 5. Ulcer Index (溃疡指数)
            if len(drawdown) > 0:
                advanced['ulcer_index'] = float(np.sqrt(np.mean(drawdown**2)))
            
            logger.info(f"✅ 高级指标计算完成")
            
            return advanced
            
        except Exception as e:
            logger.warning(f"{self.name} 高级指标计算失败: {e}")
            return {}
    
    # ==========================================
    # ✅ Phase 2: 知识图谱管理
    # ==========================================
    
    def add_knowledge(self, category: str, key: str, value: any, confidence: float = 1.0):
        """
        添加知识到知识库
        
        Args:
            category: 知识类别 (e.g., 'time_pattern', 'market_regime', 'strategy')
            key: 知识键
            value: 知识值
            confidence: 置信度 (0-1)
        """
        if category not in self.knowledge_base:
            self.knowledge_base[category] = {}
        
        self.knowledge_base[category][key] = {
            'value': value,
            'confidence': confidence,
            'timestamp': datetime.now().isoformat(),
            'trade_count': len(self.trade_history)
        }
        
        logger.debug(f"📚 知识已添加: {category}.{key} = {value} (conf={confidence:.2f})")
    
    def get_knowledge(self, category: str, key: str = None) -> any:
        """
        从知识库获取知识
        
        Args:
            category: 知识类别
            key: 知识键（可选）
        
        Returns:
            知识值或None
        """
        if category not in self.knowledge_base:
            return None
        
        if key:
            entry = self.knowledge_base[category].get(key)
            return entry['value'] if entry else None
        else:
            return self.knowledge_base[category]
    
    def extract_insights_from_analysis(self):
        """
        从分析结果中提取洞察并存储到知识库
        """
        if len(self.trade_history) < self.min_trades_for_analysis:
            return
        
        try:
            metrics = self._calculate_performance_metrics()
            patterns = self._identify_patterns()
            
            # 1. 存储时间模式洞察
            time_analysis = patterns.get('time_based_analysis', {})
            if time_analysis.get('best_hours'):
                best_hour = time_analysis['best_hours'][0]
                self.add_knowledge(
                    'time_pattern',
                    'best_trading_hour',
                    best_hour['hour'],
                    confidence=min(0.9, best_hour['trades'] / 20)
                )
            
            # 2. 存储市场状态洞察
            regime_stats = patterns.get('market_regime_performance', {})
            if regime_stats:
                best_regime = max(regime_stats.items(), key=lambda x: x[1]['win_rate'])
                if best_regime[1]['trades'] >= 5:
                    self.add_knowledge(
                        'market_regime',
                        'best_regime',
                        best_regime[0],
                        confidence=best_regime[1]['win_rate']
                    )
            
            # 3. 存储策略洞察
            advanced = patterns.get('advanced_metrics', {})
            if advanced.get('sharpe_ratio', 0) > 1.0:
                self.add_knowledge(
                    'strategy',
                    'sharpe_ratio',
                    advanced['sharpe_ratio'],
                    confidence=0.8
                )
            
            logger.info(f"✅ 从分析中提取了 {len(self.knowledge_base)} 个知识类别的洞察")
            
        except Exception as e:
            logger.warning(f"{self.name} 提取洞察失败: {e}")
    
    # ==========================================
    # ✅ Phase 3: 自动优化引擎
    # ==========================================
    
    def initialize_parameter_space(self, param_config: Dict):
        """
        初始化参数搜索空间
        
        Args:
            param_config: 参数配置字典
                {
                    'stop_loss_points': {'min': 50, 'max': 200, 'step': 10},
                    'take_profit_points': {'min': 100, 'max': 400, 'step': 20},
                    'position_size': {'min': 0.01, 'max': 0.1, 'step': 0.01}
                }
        """
        self.parameter_search_space = param_config
        logger.info(f"✅ 参数搜索空间已初始化: {len(param_config)} 个参数")
    
    def generate_optimization_candidates(self, num_candidates: int = 5) -> List[Dict]:
        """
        生成优化候选方案（使用贝叶斯优化思想）
        
        Args:
            num_candidates: 候选方案数量
        
        Returns:
            候选方案列表
        """
        if not self.parameter_search_space:
            logger.warning("⚠️ 参数搜索空间未初始化")
            return []
        
        candidates = []
        
        for i in range(num_candidates):
            candidate = {}
            
            for param_name, param_range in self.parameter_search_space.items():
                min_val = param_range['min']
                max_val = param_range['max']
                step = param_range.get('step', (max_val - min_val) / 10)
                
                # 贝叶斯优化：基于历史表现调整采样概率
                if self.optimization_history:
                    # 从历史最优解附近采样（exploitation）
                    best_params = self._get_best_historical_params()
                    if param_name in best_params:
                        center = best_params[param_name]
                        # 70%概率在最优解附近采样，30%全局探索
                        if np.random.random() < 0.7:
                            value = np.random.normal(center, step * 2)
                        else:
                            value = np.random.uniform(min_val, max_val)
                    else:
                        value = np.random.uniform(min_val, max_val)
                else:
                    # 无历史数据，均匀采样
                    value = np.random.uniform(min_val, max_val)
                
                # 确保在范围内并取整
                value = max(min_val, min(max_val, value))
                if step >= 1:
                    value = round(value / step) * step
                else:
                    value = round(value, 2)
                
                candidate[param_name] = value
            
            candidates.append(candidate)
        
        self.optimization_candidates = candidates
        logger.info(f"✅ 生成了 {len(candidates)} 个优化候选方案")
        
        return candidates
    
    def start_ab_test(self, test_name: str, control_params: Dict, 
                     test_params: Dict, duration_trades: int = 20,
                     callback: callable = None) -> Dict:
        """
        启动A/B测试
        
        Args:
            test_name: 测试名称
            control_params: 对照组参数（当前参数）
            test_params: 实验组参数（待测试参数）
            duration_trades: 测试持续交易数
        
        Returns:
            测试配置
        """
        test_config = {
            'test_name': test_name,
            'control_params': control_params,
            'test_params': test_params,
            'duration_trades': duration_trades,
            'start_time': datetime.now().isoformat(),
            'control_results': [],
            'test_results': [],
            'status': 'running',
            'completed_trades': 0,
            'callback': callback  # A/B测试完成回调
        }
        
        self.ab_test_results[test_name] = test_config
        logger.info(f"🧪 A/B测试已启动: {test_name}")
        logger.info(f"   对照组: {control_params}")
        logger.info(f"   实验组: {test_params}")
        logger.info(f"   持续交易数: {duration_trades}")
        
        return test_config
    
    def record_ab_test_trade(self, test_name: str, trade_result: Dict, 
                            is_test_group: bool = False):
        """
        记录A/B测试的交易结果
        
        Args:
            test_name: 测试名称
            trade_result: 交易结果
            is_test_group: 是否为实验组
        """
        if test_name not in self.ab_test_results:
            logger.warning(f"⚠️ 测试 {test_name} 不存在")
            return
        
        test = self.ab_test_results[test_name]
        
        if is_test_group:
            test['test_results'].append(trade_result)
        else:
            test['control_results'].append(trade_result)
        
        test['completed_trades'] += 1
        
        # 检查测试是否完成
        if test['completed_trades'] >= test['duration_trades'] * 2:
            self._finalize_ab_test(test_name)
    
    def _finalize_ab_test(self, test_name: str):
        """
        完成A/B测试并分析结果
        
        Args:
            test_name: 测试名称
        """
        test = self.ab_test_results[test_name]
        
        # 计算对照组统计
        control_pnls = [t['pnl'] for t in test['control_results']]
        control_win_rate = sum(1 for p in control_pnls if p > 0) / len(control_pnls) if control_pnls else 0
        control_avg_pnl = np.mean(control_pnls) if control_pnls else 0
        
        # 计算实验组统计
        test_pnls = [t['pnl'] for t in test['test_results']]
        test_win_rate = sum(1 for p in test_pnls if p > 0) / len(test_pnls) if test_pnls else 0
        test_avg_pnl = np.mean(test_pnls) if test_pnls else 0
        
        # 统计分析
        improvement = {
            'win_rate_change': test_win_rate - control_win_rate,
            'avg_pnl_change': test_avg_pnl - control_avg_pnl,
            'is_better': test_avg_pnl > control_avg_pnl and test_win_rate >= control_win_rate * 0.9
        }
        
        test['status'] = 'completed'
        test['end_time'] = datetime.now().isoformat()
        test['control_stats'] = {
            'win_rate': control_win_rate,
            'avg_pnl': control_avg_pnl,
            'total_pnl': sum(control_pnls),
            'trade_count': len(control_pnls)
        }
        test['test_stats'] = {
            'win_rate': test_win_rate,
            'avg_pnl': test_avg_pnl,
            'total_pnl': sum(test_pnls),
            'trade_count': len(test_pnls)
        }
        test['improvement'] = improvement
        
        logger.info(f"✅ A/B测试完成: {test_name}")
        logger.info(f"   对照组胜率: {control_win_rate:.1%}, 平均盈亏: ${control_avg_pnl:.2f}")
        logger.info(f"   实验组胜率: {test_win_rate:.1%}, 平均盈亏: ${test_avg_pnl:.2f}")
        logger.info(f"   改进: 胜率{improvement['win_rate_change']:+.1%}, 盈亏${improvement['avg_pnl_change']:+.2f}")
        
        if improvement['is_better']:
            logger.info(f"🎉 实验组表现更优，建议采用新参数！")
            # 调用回调应用胜出参数
            callback = test.get('callback')
            if callback:
                callback(test['test_params'])
        else:
            logger.info(f"⚠️ 实验组未显著优于对照组，保持原参数")
    
    def apply_optimization(self, new_params: Dict, reason: str = "") -> bool:
        """
        应用优化参数（带回滚机制）
        
        Args:
            new_params: 新参数
            reason: 优化原因
        
        Returns:
            是否成功应用
        """
        try:
            # 保存当前配置用于回滚
            rollback_config = {
                'timestamp': datetime.now().isoformat(),
                'old_params': self.current_optimization_config.copy() if self.current_optimization_config else {},
                'new_params': new_params.copy(),
                'reason': reason,
                'performance_before': self.performance_metrics.copy()
            }
            
            # 应用新参数
            self.current_optimization_config = new_params
            
            # 记录到回滚历史
            self.rollback_history.append(rollback_config)
            
            # 保持回滚历史在合理范围内（最多20次）
            if len(self.rollback_history) > 20:
                self.rollback_history = self.rollback_history[-20:]
            
            logger.info(f"✅ 优化参数已应用")
            logger.info(f"   原因: {reason}")
            logger.info(f"   新参数: {new_params}")
            logger.info(f"   回滚点已保存")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 应用优化参数失败: {e}")
            return False
    
    def rollback_optimization(self, steps: int = 1) -> bool:
        """
        回滚优化参数
        
        Args:
            steps: 回滚步数
        
        Returns:
            是否成功回滚
        """
        if not self.rollback_history or len(self.rollback_history) < steps:
            logger.warning(f"⚠️ 无法回滚 {steps} 步，历史记录不足")
            return False
        
        try:
            # 获取回滚配置
            rollback_config = self.rollback_history[-steps]
            
            # 恢复到旧参数
            old_params = rollback_config['old_params']
            self.current_optimization_config = old_params if old_params else None
            
            # 记录回滚操作
            logger.info(f"↩️ 已回滚 {steps} 步")
            logger.info(f"   恢复到: {old_params}")
            logger.info(f"   原优化原因: {rollback_config['reason']}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 回滚失败: {e}")
            return False
    
    def track_optimization_performance(self) -> Dict:
        """
        追踪优化效果
        
        Returns:
            优化效果报告
        """
        if not self.optimization_history:
            return {'status': 'no_optimizations'}
        
        report = {
            'total_optimizations': len(self.optimization_history),
            'successful_optimizations': 0,
            'failed_optimizations': 0,
            'avg_improvement': 0,
            'optimizations': []
        }
        
        total_improvement = 0
        count = 0
        
        for opt in self.optimization_history:
            opt_info = {
                'timestamp': opt.get('timestamp'),
                'changes': opt.get('changes', []),
                'metrics_before': opt.get('metrics_before', {}),
                'metrics_after': opt.get('metrics_after', {})
            }
            
            # 计算改进
            before_sharpe = opt.get('metrics_before', {}).get('sharpe_ratio', 0)
            after_sharpe = opt.get('metrics_after', {}).get('sharpe_ratio', 0)
            
            if after_sharpe > before_sharpe:
                report['successful_optimizations'] += 1
                improvement = after_sharpe - before_sharpe
                total_improvement += improvement
                count += 1
                opt_info['improvement'] = improvement
                opt_info['status'] = 'success'
            else:
                report['failed_optimizations'] += 1
                opt_info['improvement'] = 0
                opt_info['status'] = 'no_improvement'
            
            report['optimizations'].append(opt_info)
        
        report['avg_improvement'] = total_improvement / count if count > 0 else 0
        report['success_rate'] = report['successful_optimizations'] / len(self.optimization_history)
        
        logger.info(f"📊 优化效果追踪报告:")
        logger.info(f"   总优化次数: {report['total_optimizations']}")
        logger.info(f"   成功次数: {report['successful_optimizations']}")
        logger.info(f"   成功率: {report['success_rate']:.1%}")
        logger.info(f"   平均改进: {report['avg_improvement']:.3f}")
        
        return report
    
    def _get_best_historical_params(self) -> Dict:
        """
        获取历史最优参数
        
        Returns:
            最优参数字典
        """
        if not self.optimization_history:
            return {}
        
        # 找到Sharpe Ratio最高的那次优化
        best_opt = max(
            self.optimization_history,
            key=lambda x: x.get('metrics_after', {}).get('sharpe_ratio', 0)
        )
        
        # 提取该次优化的参数变化
        best_params = {}
        for change in best_opt.get('changes', []):
            param_name = change.get('param')
            new_value = change.get('new')
            if param_name and new_value is not None:
                best_params[param_name] = new_value
        
        return best_params
    
    # ==========================================
    # ✅ Phase 4: 持续学习系统
    # ==========================================
    
    def initialize_strategy_library(self):
        """
        初始化策略库
        
        预定义多种策略配置，适用于不同市场状态
        """
        self.strategy_library = {
            'trend_following': {
                'name': '趋势跟踪策略',
                'description': '适用于明显趋势市场，放宽止损，追逐大行情',
                'params': {
                    'stop_loss_points': 150,
                    'take_profit_points': 300,
                    'position_size': 0.05,
                    'trailing_stop': True
                },
                'best_regime': 'trending_market',
                'performance_metrics': {},
                'activation_count': 0
            },
            'mean_reversion': {
                'name': '均值回归策略',
                'description': '适用于震荡市场，收紧止损，快速止盈（固定止盈，不使用分批）',
                'params': {
                    'stop_loss_points': 80,
                    'take_profit_points': 150,
                    'position_size': 0.06,
                    'trailing_stop': False  # 均值回归策略不使用移动止损
                },
                'best_regime': 'ranging_market',
                'performance_metrics': {},
                'activation_count': 0
            },
            'breakout': {
                'name': '突破策略',
                'description': '适用于高波动市场，捕捉突破行情',
                'params': {
                    'stop_loss_points': 120,
                    'take_profit_points': 250,
                    'position_size': 0.04,
                    'trailing_stop': True
                },
                'best_regime': 'high_volatility',
                'performance_metrics': {},
                'activation_count': 0
            },
            'conservative': {
                'name': '保守策略',
                'description': '适用于低波动或不确定市场，降低风险',
                'params': {
                    'stop_loss_points': 100,
                    'take_profit_points': 180,
                    'position_size': 0.03,
                    'trailing_stop': False
                },
                'best_regime': 'low_volatility',
                'performance_metrics': {},
                'activation_count': 0
            },
            # ✅ 新增专业策略
            'scalping': {
                'name': '剥头皮策略',
                'description': '超短线高频交易，快速进出，积小胜为大胜',
                'params': {
                    'stop_loss_points': 50,
                    'take_profit_points': 80,
                    'position_size': 0.08,
                    'trailing_stop': False,
                    'max_hold_time_minutes': 30  # 最大持仓时间
                },
                'best_regime': 'high_volatility',
                'performance_metrics': {},
                'activation_count': 0
            },
            'momentum': {
                'name': '动量策略',
                'description': '追随强劲动能，顺势加仓，让利润奔跑',
                'params': {
                    'stop_loss_points': 180,
                    'take_profit_points': 400,
                    'position_size': 0.06,
                    'trailing_stop': True,
                    'pyramid_enabled': True  # 允许金字塔加仓
                },
                'best_regime': 'trending_market',
                'performance_metrics': {},
                'activation_count': 0
            },
            'grid_trading': {
                'name': '网格交易策略',
                'description': '在震荡区间内分批建仓，高抛低吸',
                'params': {
                    'stop_loss_points': 200,
                    'take_profit_points': 120,
                    'position_size': 0.04,
                    'trailing_stop': False,
                    'grid_levels': 5,  # 网格层数
                    'grid_spacing': 50  # 网格间距（点）
                },
                'best_regime': 'ranging_market',
                'performance_metrics': {},
                'activation_count': 0
            },
            'news_trading': {
                'name': '新闻交易策略',
                'description': '捕捉重大新闻发布后的剧烈波动',
                'params': {
                    'stop_loss_points': 100,
                    'take_profit_points': 250,
                    'position_size': 0.05,
                    'trailing_stop': True,
                    'news_sensitivity': 'high'  # 新闻敏感度
                },
                'best_regime': 'high_volatility',
                'performance_metrics': {},
                'activation_count': 0
            },
            'swing_trading': {
                'name': '波段交易策略',
                'description': '捕捉中期波段行情，持仓数天',
                'params': {
                    'stop_loss_points': 250,
                    'take_profit_points': 500,
                    'position_size': 0.04,
                    'trailing_stop': True,
                    'min_hold_hours': 24  # 最小持仓小时数
                },
                'best_regime': 'trending_market',
                'performance_metrics': {},
                'activation_count': 0
            },
            'hedging': {
                'name': '对冲策略',
                'description': '同时持有多空仓位，降低单边风险',
                'params': {
                    'stop_loss_points': 150,
                    'take_profit_points': 200,
                    'position_size': 0.03,
                    'trailing_stop': False,
                    'hedge_ratio': 0.5  # 对冲比例
                },
                'best_regime': 'low_volatility',
                'performance_metrics': {},
                'activation_count': 0
            },
            # ✅ Phase 5: 多因子组合策略（XAUUSD专用）
            'multi_factor_combo': {
                'name': '多因子组合策略',
                'description': '结合动量、趋势、波动率、均值回归4大因子，智能权重分配，XAUUSD专用优化',
                'params': {
                    'stop_loss_points': 120,
                    'take_profit_points': 280,
                    'position_size': 0.05,
                    # 分批止盈配置
                    'use_partial_tp': True,
                    'partial_tp_1_points': 140,  # 第一目标：140点
                    'partial_tp_1_ratio': 0.5,   # 平仓50%
                    'partial_tp_2_points': 280,  # 第二目标：280点
                    'partial_tp_2_ratio': 1.0,   # 平仓剩余100%
                    # 移动止损（在第一目标后启动）
                    'trailing_stop': True,
                    'trailing_stop_points': 100,  # 盈利100点后启动
                    'trailing_distance': 80,       # 追踪距离80点
                    # 多因子配置
                    'momentum_weight': 0.30,      # 动量因子权重 30%
                    'trend_weight': 0.30,         # 趋势因子权重 30%
                    'volatility_weight': 0.25,    # 波动率因子权重 25%
                    'mean_reversion_weight': 0.15,# 均值回归因子权重 15%
                    # 因子参数
                    'momentum_period': 14,        # 动量周期（小时）
                    'trend_ma_fast': 20,          # 趋势快均线
                    'trend_ma_slow': 50,          # 趋势慢均线
                    'volatility_atr_period': 14,  # ATR周期
                    'mean_reversion_z_threshold': 2.0,  # Z-score阈值
                    # XAUUSD专用参数
                    'gold_session_filter': True,  # 黄金交易时段过滤
                    'news_event_buffer_minutes': 30,  # 新闻事件缓冲时间
                    'min_confidence_score': 0.55  # 最低置信度（从0.50升至0.55以提高胜率）
                },
                'best_regime': 'all_regimes',  # 适用于所有市场状态
                'performance_metrics': {},
                'activation_count': 0
            }
        }
        
        logger.info(f"✅ 策略库已初始化: {len(self.strategy_library)} 个策略")
        
        # 自动选择默认策略（如果没有当前策略）
        if not self.current_strategy_id:
            # 默认使用多因子组合策略
            self.current_strategy_id = 'multi_factor_combo'
            self.strategy_library['multi_factor_combo']['activation_count'] += 1
            logger.info(f"🎯 自动选择默认策略: {self.strategy_library['multi_factor_combo']['name']}")
    
    def classify_market_regime(self, market_data: Dict = None) -> str:
        """
        识别当前市场状态（增强版）
        
        Args:
            market_data: 市场数据（可选，包含K线数据时可计算技术指标）
        
        Returns:
            市场状态: 'trending_market', 'ranging_market', 'high_volatility', 'low_volatility'
        """
        # 优先使用市场数据计算技术指标（如果提供）
        if market_data and 'candles' in market_data:
            try:
                regime = self._classify_from_technical_indicators(market_data['candles'])
                logger.info(f"🌍 市场状态识别（技术指标）: {regime}")
                return regime
            except Exception as e:
                logger.warning(f"⚠️  技术指标分类失败，回退到交易历史分析: {e}")
        
        # 回退方案：基于交易历史的特征判断
        if not self.trade_history:
            return 'unknown'
        
        # 基于最近交易的特征判断
        recent_trades = self.trade_history[-10:] if len(self.trade_history) >= 10 else self.trade_history
        
        avg_duration = np.mean([t.get('duration_minutes', 60) for t in recent_trades])
        avg_pnl_pct = np.mean([abs(t.get('pnl_percentage', 0)) for t in recent_trades])
        
        # 计算持仓时间的标准差（衡量一致性）
        duration_std = np.std([t.get('duration_minutes', 60) for t in recent_trades]) if len(recent_trades) > 1 else 0
        
        # 🎯 优化后的分类规则（降低阈值 + 多维度判断）
        if avg_duration > 180 and avg_pnl_pct > 0.3:  # 从 1.0% 降至 0.3%
            regime = 'trending_market'
        elif avg_duration < 60 and avg_pnl_pct > 0.4:  # 从 1.5% 降至 0.4%
            regime = 'high_volatility'
        elif 60 <= avg_duration <= 120:
            regime = 'ranging_market'
        elif avg_duration > 120 and avg_pnl_pct < 0.3:  # 新增：长持仓但低盈利
            regime = 'low_volatility'
        else:
            # 默认根据持仓时间判断
            if avg_duration > 120:
                regime = 'trending_market'  # 长持仓倾向于趋势
            elif avg_duration < 60:
                regime = 'high_volatility'  # 短持仓倾向于高波动
            else:
                regime = 'ranging_market'  # 中等持仓倾向于震荡
        
        logger.info(f"🌍 市场状态识别（交易历史）: {regime} (avg_duration={avg_duration:.0f}min, avg_pnl%={avg_pnl_pct:.2f}%, std={duration_std:.0f}min)")
        
        return regime
    
    def _classify_from_technical_indicators(self, candles_df) -> str:
        """
        基于技术指标的市场状态分类（增强版）
        
        Args:
            candles_df: K线数据 DataFrame（需包含 open, high, low, close, volume）
        
        Returns:
            市场状态
        """
        try:
            import pandas as pd
            
            # 确保有足够的数据
            if len(candles_df) < 20:
                return 'unknown'
            
            closes = candles_df['close'].values
            highs = candles_df['high'].values
            lows = candles_df['low'].values
            
            # 1. 计算 ADX（平均趋向指数）- 衡量趋势强度
            adx = self._calculate_adx(highs, lows, closes, period=14)
            
            # 2. 计算 ATR（平均真实波幅）- 衡量波动率
            atr = self._calculate_atr(highs, lows, closes, period=14)
            atr_pct = (atr / closes[-1]) * 100  # 转换为百分比
            
            # 3. 计算布林带宽度 - 衡量波动性
            bb_width = self._calculate_bollinger_band_width(closes, period=20)
            
            # 4. 计算价格变化率 - 衡量趋势方向
            price_change_pct = ((closes[-1] - closes[-20]) / closes[-20]) * 100
            
            logger.debug(f"   技术指标: ADX={adx:.1f}, ATR%={atr_pct:.2f}%, BB_Width={bb_width:.2f}%, Price_Change={price_change_pct:.2f}%")
            
            # 🎯 优化后的分类规则（简化逻辑，避免多条件组合误判）
            if adx > 25:  # ADX > 25 即为强趋势（不需要价格变化率）
                return 'trending_market'
            elif atr_pct > 1.0:  # ATR% > 1.0 即为高波动
                return 'high_volatility'
            elif adx < 20 and atr_pct < 0.5:  # 低波动+无趋势
                return 'low_volatility'
            else:  # 默认震荡
                return 'ranging_market'
                
        except Exception as e:
            logger.warning(f"⚠️  技术指标计算失败: {e}")
            return 'unknown'
    
    def _calculate_adx(self, highs, lows, closes, period=14) -> float:
        """
        计算 ADX（Average Directional Index）
        
        Args:
            highs: 最高价数组
            lows: 最低价数组
            closes: 收盘价数组
            period: 周期
        
        Returns:
            ADX 值（0-100）
        """
        try:
            n = len(closes)
            if n < period * 2 + 1:  # 需要足够的数据进行平滑
                return 20.0  # 默认值
            
            # 计算 +DM 和 -DM
            plus_dm = np.zeros(n)
            minus_dm = np.zeros(n)
            
            for i in range(1, n):
                high_diff = highs[i] - highs[i-1]
                low_diff = lows[i-1] - lows[i]
                
                if high_diff > low_diff and high_diff > 0:
                    plus_dm[i] = high_diff
                else:
                    plus_dm[i] = 0
                    
                if low_diff > high_diff and low_diff > 0:
                    minus_dm[i] = low_diff
                else:
                    minus_dm[i] = 0
            
            # 计算 TR（真实波幅）
            tr = np.zeros(n)
            for i in range(1, n):
                hl = highs[i] - lows[i]
                hc = abs(highs[i] - closes[i-1])
                lc = abs(lows[i] - closes[i-1])
                tr[i] = max(hl, hc, lc)
            
            # 🎯 使用 Wilder's Smoothing 计算 ATR
            atr = np.zeros(n)
            atr[period] = np.mean(tr[1:period+1])  # 初始 ATR
            for i in range(period+1, n):
                atr[i] = (atr[i-1] * (period-1) + tr[i]) / period
            
            # 🎯 计算 +DI 和 -DI
            plus_di = np.zeros(n)
            minus_di = np.zeros(n)
            
            # 初始 DI
            plus_di[period] = 100 * np.sum(plus_dm[1:period+1]) / (period * atr[period]) if atr[period] > 0 else 0
            minus_di[period] = 100 * np.sum(minus_dm[1:period+1]) / (period * atr[period]) if atr[period] > 0 else 0
            
            # 平滑 DI
            for i in range(period+1, n):
                plus_di[i] = (plus_di[i-1] * (period-1) + 100 * plus_dm[i] / atr[i]) / period if atr[i] > 0 else plus_di[i-1]
                minus_di[i] = (minus_di[i-1] * (period-1) + 100 * minus_dm[i] / atr[i]) / period if atr[i] > 0 else minus_di[i-1]
            
            # 🎯 计算 DX
            dx = np.zeros(n)
            for i in range(period, n):
                di_sum = plus_di[i] + minus_di[i]
                if di_sum > 0:
                    dx[i] = 100 * abs(plus_di[i] - minus_di[i]) / di_sum
                else:
                    dx[i] = 0
            
            # 🎯 计算 ADX（对 DX 进行 Wilder's Smoothing）
            adx = np.zeros(n)
            adx[period*2] = np.mean(dx[period:period*2+1])  # 初始 ADX
            for i in range(period*2+1, n):
                adx[i] = (adx[i-1] * (period-1) + dx[i]) / period
            
            # 返回最新的 ADX 值
            return min(max(adx[-1], 0), 100.0)
            
        except Exception as e:
            print(f"⚠️ ADX 计算错误: {e}")
            return 20.0
    
    def _calculate_atr(self, highs, lows, closes, period=14) -> float:
        """
        计算 ATR（Average True Range）
        
        Args:
            highs: 最高价数组
            lows: 最低价数组
            closes: 收盘价数组
            period: 周期
        
        Returns:
            ATR 值
        """
        try:
            n = len(closes)
            if n < period + 1:
                return 0.0
            
            # 计算 TR（真实波幅）
            tr = np.zeros(n)
            for i in range(1, n):
                hl = highs[i] - lows[i]
                hc = abs(highs[i] - closes[i-1])
                lc = abs(lows[i] - closes[i-1])
                tr[i] = max(hl, hc, lc)
            
            # 🎯 使用 Wilder's Smoothing 计算 ATR
            atr = np.zeros(n)
            atr[period] = np.mean(tr[1:period+1])  # 初始 ATR（简单平均）
            
            # Wilder's Smoothing: ATR[i] = (ATR[i-1] * (period-1) + TR[i]) / period
            for i in range(period+1, n):
                atr[i] = (atr[i-1] * (period-1) + tr[i]) / period
            
            # 返回最新的 ATR 值
            return atr[-1]
            
        except Exception as e:
            print(f"⚠️ ATR 计算错误: {e}")
            return 0.0
    
    def _calculate_bollinger_band_width(self, closes, period=20) -> float:
        """
        计算布林带宽度（标准化）
        
        Args:
            closes: 收盘价数组
            period: 周期
        
        Returns:
            布林带宽度（标准差倍数）
        """
        try:
            if len(closes) < period:
                return 2.0  # 默认值
            
            recent_closes = closes[-period:]
            mean = np.mean(recent_closes)
            std = np.std(recent_closes)
            
            if mean == 0:
                return 2.0
            
            # 布林带宽度 = 2 * 标准差 / 均值 * 100
            bandwidth = (2 * std / mean) * 100
            
            return bandwidth
            
        except Exception:
            return 2.0
    
    def select_optimal_strategy(self, market_regime: str = None) -> str:
        """
        根据市场状态选择最优策略
        
        Args:
            market_regime: 市场状态（可选，如未提供则自动识别）
        
        Returns:
            策略ID
        """
        if not self.strategy_library:
            self.initialize_strategy_library()
        
        # 如果未提供市场状态，自动识别
        if market_regime is None:
            market_regime = self.classify_market_regime()
        
        # 找到最适合当前市场状态的策略
        best_strategy_id = None
        best_score = -1
        
        for strategy_id, strategy in self.strategy_library.items():
            score = 0
            
            # 1. 市场状态匹配度（权重50%）
            if strategy.get('best_regime') == market_regime:
                score += 0.5
            
            # 2. 历史表现（权重30%）
            perf = strategy.get('performance_metrics', {})
            if perf:
                win_rate = perf.get('win_rate', 0.5)
                sharpe = perf.get('sharpe_ratio', 0)
                score += 0.2 * win_rate + 0.1 * min(sharpe / 2, 1)
            
            # 3. 使用频率平衡（权重20%，避免过度依赖单一策略）
            activation_count = strategy.get('activation_count', 0)
            total_activations = sum(s.get('activation_count', 0) for s in self.strategy_library.values())
            if total_activations > 0:
                usage_ratio = activation_count / total_activations
                score += 0.2 * (1 - usage_ratio)  # 使用越少，得分越高
            
            if score > best_score:
                best_score = score
                best_strategy_id = strategy_id
        
        # 激活选中的策略
        if best_strategy_id:
            self.current_strategy_id = best_strategy_id
            self.strategy_library[best_strategy_id]['activation_count'] += 1
            
            logger.info(f"🎯 选择策略: {self.strategy_library[best_strategy_id]['name']}")
            logger.info(f"   市场状态: {market_regime}")
            logger.info(f"   策略评分: {best_score:.2f}")
        
        return best_strategy_id
    
    def apply_strategy(self, strategy_id: str) -> Dict:
        """
        应用指定策略
        
        Args:
            strategy_id: 策略ID
        
        Returns:
            策略参数
        """
        if strategy_id not in self.strategy_library:
            logger.error(f"❌ 策略 {strategy_id} 不存在")
            return {}
        
        strategy = self.strategy_library[strategy_id]
        params = strategy['params'].copy()
        
        # 记录到进化日志
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'event_type': 'strategy_switch',
            'from_strategy': self.current_strategy_id,
            'to_strategy': strategy_id,
            'strategy_name': strategy['name'],
            'params': params,
            'reason': f"市场状态适配"
        }
        self.evolution_log.append(log_entry)
        
        # 🔧 修复: 更新当前策略ID
        old_strategy_id = self.current_strategy_id
        self.current_strategy_id = strategy_id
        
        # 更新激活次数
        strategy['activation_count'] += 1
        
        # 保持日志在合理范围内（最多100条）
        if len(self.evolution_log) > 100:
            self.evolution_log = self.evolution_log[-100:]
        
        logger.info(f"✅ 策略已切换: {strategy['name']}")
        logger.info(f"   从: {self.strategy_library.get(old_strategy_id, {}).get('name', 'N/A')}")
        logger.info(f"   到: {strategy['name']}")
        logger.info(f"   参数: {params}")
        
        return params
    
    def update_strategy_performance(self, strategy_id: str, trade_result: Dict):
        """
        更新策略表现统计
        
        Args:
            strategy_id: 策略ID
            trade_result: 交易结果
        """
        if strategy_id not in self.strategy_library:
            return
        
        strategy = self.strategy_library[strategy_id]
        
        # 初始化性能指标
        if not strategy['performance_metrics']:
            strategy['performance_metrics'] = {
                'total_trades': 0,
                'winning_trades': 0,
                'total_pnl': 0,
                'win_rate': 0,
                'avg_pnl': 0,
                'sharpe_ratio': 0,
                'last_updated': None
            }
        
        metrics = strategy['performance_metrics']
        pnl = trade_result.get('pnl', 0)
        
        # 更新统计
        metrics['total_trades'] += 1
        metrics['total_pnl'] += pnl
        if pnl > 0:
            metrics['winning_trades'] += 1
        
        # 计算派生指标
        metrics['win_rate'] = metrics['winning_trades'] / metrics['total_trades'] if metrics['total_trades'] > 0 else 0
        metrics['avg_pnl'] = metrics['total_pnl'] / metrics['total_trades'] if metrics['total_trades'] > 0 else 0
        metrics['last_updated'] = datetime.now().isoformat()
        
        # 简化Sharpe Ratio计算
        if metrics['total_trades'] > 1:
            returns = [t.get('pnl', 0) for t in self.trade_history[-metrics['total_trades']:]]
            if returns:
                avg_return = np.mean(returns)
                std_return = np.std(returns)
                metrics['sharpe_ratio'] = float(avg_return / std_return) if std_return > 0 else 0
    
    def save_knowledge(self, filepath: str = None):
        """
        保存知识到文件（持久化）
        
        Args:
            filepath: 文件路径（可选）
        """
        if filepath is None:
            filepath = self.persistence_path
        
        try:
            import json
            import os
            
            # 确保目录存在
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
            # 准备保存的数据
            knowledge_data = {
                'trade_history': self.trade_history[-100:],  # 只保存最近100笔
                'knowledge_base': self.knowledge_base,
                'optimization_history': self.optimization_history[-20:],
                'strategy_library': self.strategy_library,
                'current_strategy_id': self.current_strategy_id,
                'evolution_log': self.evolution_log[-50:],
                'learning_metrics': self.learning_metrics,
                'saved_at': datetime.now().isoformat()
            }
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(knowledge_data, f, ensure_ascii=False, indent=2)
            
            logger.info(f"💾 知识已保存到: {filepath}")
            
        except Exception as e:
            logger.error(f"❌ 保存知识失败: {e}")
    
    def load_knowledge(self, filepath: str = None) -> bool:
        """
        从文件加载知识（持久化）
        
        Args:
            filepath: 文件路径（可选）
        
        Returns:
            是否成功加载
        """
        if filepath is None:
            filepath = self.persistence_path
        
        try:
            import json
            import os
            
            if not os.path.exists(filepath):
                logger.warning(f"⚠️ 知识文件不存在: {filepath}")
                return False
            
            with open(filepath, 'r', encoding='utf-8') as f:
                knowledge_data = json.load(f)
            
            # 恢复数据
            self.trade_history = knowledge_data.get('trade_history', [])
            self.knowledge_base = knowledge_data.get('knowledge_base', {})
            self.optimization_history = knowledge_data.get('optimization_history', [])
            self.strategy_library = knowledge_data.get('strategy_library', {})
            self.current_strategy_id = knowledge_data.get('current_strategy_id')
            self.evolution_log = knowledge_data.get('evolution_log', [])
            self.learning_metrics = knowledge_data.get('learning_metrics', self.learning_metrics)
            
            logger.info(f"📂 知识已从 {filepath} 加载")
            logger.info(f"   交易历史: {len(self.trade_history)} 笔")
            logger.info(f"   知识库条目: {len(self.knowledge_base)}")
            logger.info(f"   策略数量: {len(self.strategy_library)}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ 加载知识失败: {e}")
            return False
    
    def record_learning_cycle(self, success: bool, adaptation_time: float = 0):
        """
        记录学习周期
        
        Args:
            success: 是否成功
            adaptation_time: 适应时间（秒）
        """
        self.learning_metrics['total_learning_cycles'] += 1
        
        if success:
            self.learning_metrics['successful_adaptations'] += 1
        else:
            self.learning_metrics['failed_adaptations'] += 1
        
        # 更新平均适应时间
        total_cycles = self.learning_metrics['total_learning_cycles']
        current_avg = self.learning_metrics['avg_adaptation_time']
        self.learning_metrics['avg_adaptation_time'] = (
            (current_avg * (total_cycles - 1) + adaptation_time) / total_cycles
        )
        
        # 计算知识增长率
        self.learning_metrics['knowledge_growth_rate'] = len(self.knowledge_base) / max(total_cycles, 1)
        
        logger.debug(f"📚 学习周期 #{total_cycles}: {'成功' if success else '失败'} ({adaptation_time:.1f}s)")
    
    def get_comprehensive_report(self) -> Dict:
        """
        获取综合报告（包含所有Phase的信息）
        
        Returns:
            综合报告字典
        """
        # 基础报告（Phase 1-3）
        base_report = self.get_evolution_report()
        
        # ✅ Phase 4: 添加持续学习系统信息
        # 🎯 获取当前市场状态（优先使用技术指标，回退到交易历史）
        try:
            # 尝试从 MT5 获取实时数据计算技术指标
            import MetaTrader5 as mt5
            from src.core.mt5_connector import MT5Connector
            
            # 获取全局 MT5 连接器实例
            global mt5_connector
            if 'mt5_connector' in globals() and mt5_connector:
                # 获取最新 K 线数据
                candles_df = mt5_connector.get_historical_data(
                    symbol=mt5_connector.symbol if mt5_connector.symbol else 'XAUUSD.s',
                    timeframe=mt5.TIMEFRAME_H1,
                    bars=100
                )
                
                if candles_df is not None and len(candles_df) >= 20:
                    # ✅ 使用技术指标分类（最准确）
                    current_regime = self._classify_from_technical_indicators(candles_df)
                    logger.info(f"📊 市场状态（技术指标）: {current_regime}")
                else:
                    # 数据不足，回退到交易历史
                    logger.warning("⚠️  K线数据不足，回退到交易历史分析")
                    if self.trade_history:
                        current_regime = self.classify_market_regime()
                    else:
                        current_regime = 'unknown'
                        logger.warning("⚠️  无交易历史，市场状态未知")
            else:
                # MT5 未连接，使用交易历史
                logger.warning("⚠️  MT5 未连接，使用交易历史分析")
                if self.trade_history:
                    current_regime = self.classify_market_regime()
                else:
                    current_regime = 'unknown'
                    logger.warning("⚠️  无交易历史，市场状态未知")
                    
        except Exception as e:
            logger.error(f"❌ 获取市场状态失败: {e}")
            import traceback
            traceback.print_exc()
            # 降级方案
            if self.trade_history:
                current_regime = self.classify_market_regime()
            else:
                current_regime = 'unknown'
        
        # 获取当前策略信息
        current_strategy_info = None
        if self.current_strategy_id and self.current_strategy_id in self.strategy_library:
            current_strategy_info = {
                'id': self.current_strategy_id,
                'name': self.strategy_library[self.current_strategy_id]['name'],
                'description': self.strategy_library[self.current_strategy_id].get('description', ''),
                'best_regime': self.strategy_library[self.current_strategy_id].get('best_regime', 'unknown')
            }
        
        phase4_info = {
            'strategy_library': {
                'total_strategies': len(self.strategy_library),
                'current_strategy': self.current_strategy_id,
                'current_strategy_info': current_strategy_info,
                'strategies': {
                    sid: {
                        'name': s['name'],
                        'description': s.get('description', ''),
                        'activation_count': s['activation_count'],
                        'best_regime': s.get('best_regime', 'unknown'),
                        'performance': s.get('performance_metrics', {})
                    }
                    for sid, s in self.strategy_library.items()
                }
            },
            'market_regime': {
                'current_regime': current_regime,
                'regime_description': {
                    'trending_market': '趋势市场 - 适合趋势跟踪策略',
                    'ranging_market': '震荡市场 - 适合均值回归策略',
                    'high_volatility': '高波动市场 - 适合突破策略',
                    'low_volatility': '低波动市场 - 适合保守策略',
                    'unknown': '未知状态 - 数据不足'
                }.get(current_regime, '未知状态')
            },
            'learning_metrics': self.learning_metrics,
            'evolution_log_summary': {
                'total_events': len(self.evolution_log),
                'recent_events': self.evolution_log[-10:],
                'event_types': list(set(e.get('event_type') for e in self.evolution_log))
            },
            'persistence': {
                'knowledge_file': self.persistence_path,
                'can_save': True,
                'last_saved': None  # 可以添加最后保存时间
            }
        }
        
        # 合并报告
        comprehensive_report = {**base_report, 'phase4_continuous_learning': phase4_info}
        
        return comprehensive_report
