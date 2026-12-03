"""
决策融合引擎
基于 Dempster-Shafer 证据理论整合多个 Agent 的信号

功能:
1. 收集所有 Agent 信号
2. 转换为证据格式（belief function）
3. 使用 Dempster 规则组合证据
4. 生成最终交易决策
5. 计算最优仓位
"""

from typing import Dict, List, Optional, Tuple
from datetime import datetime
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

from .signal_types import (
    TradingSignal, 
    SignalType, 
    MultiAgentDecision,
    create_signal
)
from .tavily_enhanced_strategy import TavilyEnhancedStrategy  # ✅ Tavily 增强策略


class DempsterShaferFusion:
    """
    Dempster-Shafer 证据理论实现

    用于处理不确定性和冲突信息
    """

    def __init__(self):
        # 识别框架：{BUY, SELL, HOLD}
        self.frame = {'buy', 'sell', 'hold'}

        # 权重配置（可动态调整）
        self.base_weights = {
            'TechnicalAgent': 0.25,        # 技术分析 25%
            'FundamentalAgent': 0.20,      # 基本面 20%
            'SentimentAgent': 0.10,        # 情绪 10%
            'RiskAgent': 0.20,             # 风控 20%
            'SelfImprovingAgent': 0.15,    # 自我改进 15%
            'BreakoutPullbackAgent': 0.10  # 突破回调 10%
        }

        # 动态权重（根据历史准确率调整）
        self.dynamic_weights = self.base_weights.copy()

    def detect_signal_conflict(self, agent_signals: Dict[str, 'TradingSignal']) -> Tuple[float, Dict]:
        """
        🔧 新增: 检测Agent信号间的冲突程度

        Args:
            agent_signals: Agent信号字典

        Returns:
            Tuple: (冲突度 0-1, 详细统计)
        """
        if not agent_signals:
            return 0.0, {}

        # 统计各方向信号数量
        buy_count = 0
        sell_count = 0
        hold_count = 0
        allowed_count = 0

        for name, signal in agent_signals.items():
            signal_type = signal.signal_type if hasattr(signal, 'signal_type') else signal.get('signal_type', SignalType.HOLD)
            action = signal.get('action', '') if isinstance(signal, dict) else ''

            if signal_type == SignalType.BUY or action.upper() == 'BUY':
                buy_count += 1
            elif signal_type == SignalType.SELL or action.upper() == 'SELL':
                sell_count += 1
            elif signal_type == SignalType.ALLOWED or action.upper() == 'ALLOWED':
                allowed_count += 1
            else:
                hold_count += 1

        total = len(agent_signals)
        voting_count = total - allowed_count  # 不计ALLOWED

        stats = {
            'buy_count': buy_count,
            'sell_count': sell_count,
            'hold_count': hold_count,
            'allowed_count': allowed_count,
            'total': total,
            'voting_count': voting_count
        }

        if voting_count == 0:
            return 0.0, stats

        # 计算冲突度
        # 完美共识 = 0冲突
        if buy_count == voting_count or sell_count == voting_count:
            return 0.0, stats

        # 完全对立 (buy和sell都存在)
        if buy_count > 0 and sell_count > 0:
            # 冲突度 = 2 * min(buy, sell) / voting_count
            conflict_degree = 2 * min(buy_count, sell_count) / voting_count
            logger.info(f"🔄 信号冲突检测: buy={buy_count}, sell={sell_count}, conflict={conflict_degree:.2f}")
            return min(1.0, conflict_degree), stats

        # 部分共识 (包含HOLD的混合情况)
        if buy_count > 0 or sell_count > 0:
            non_hold = buy_count + sell_count
            if non_hold < voting_count:
                return 0.3, stats  # 包含HOLD的混合情况

        return 0.0, stats

    def combine_evidence(self, beliefs: Dict[str, Dict[str, float]]) -> Dict[str, float]:
        """
        组合多个 Agent 的证据
        
        Args:
            beliefs: {agent_name: {'buy': p1, 'sell': p2, 'hold': p3, 'uncertain': p4}}
        
        Returns:
            Dict: 组合后的信念 {'buy': p1, 'sell': p2, 'hold': p3, 'uncertain': p4}
        """
        if not beliefs:
            return {'buy': 0.33, 'sell': 0.33, 'hold': 0.33, 'uncertain': 0.01}
        
        # 使用加权 Dempster 组合规则
        combined = {'buy': 0.0, 'sell': 0.0, 'hold': 0.0, 'uncertain': 0.0}
        
        total_weight = 0.0
        
        for agent_name, belief in beliefs.items():
            weight = self.dynamic_weights.get(agent_name, 0.25)
            total_weight += weight
            
            # 归一化信念（确保总和为 1）
            total_belief = sum(belief.values())
            if total_belief > 0:
                normalized_belief = {k: v / total_belief for k, v in belief.items()}
            else:
                normalized_belief = belief
            
            # 加权累加
            for outcome in ['buy', 'sell', 'hold', 'uncertain']:
                prob = normalized_belief.get(outcome, 0.0)
                combined[outcome] += weight * prob
        
        # 归一化组合结果
        if total_weight > 0:
            combined = {k: v / total_weight for k, v in combined.items()}
        
        logger.debug(f"组合证据：{combined}")
        return combined
    
    def make_decision(
        self, 
        combined_belief: Dict[str, float],
        min_confidence: float = 0.6
    ) -> Tuple[SignalType, float, str]:
        """
        基于组合信念做决策
        
        Args:
            combined_belief: 组合后的信念
            min_confidence: 最小置信度阈值
        
        Returns:
            (SignalType, confidence, reasoning)
        """
        # 找出最大信念
        max_outcome = max(combined_belief, key=combined_belief.get)
        max_belief = combined_belief[max_outcome]
        
        # 检查不确定性
        uncertain_belief = combined_belief.get('uncertain', 0.0)
        
        # 如果不确定性太高，选择 HOLD
        if uncertain_belief > 0.5:
            return SignalType.HOLD, uncertain_belief, "不确定性过高"
        
        # 如果最大信念低于阈值，选择 HOLD
        if max_belief < min_confidence:
            return SignalType.HOLD, max_belief, f"置信度不足 ({max_belief:.2f} < {min_confidence})"
        
        # 映射到 SignalType
        signal_map = {
            'buy': SignalType.BUY,
            'sell': SignalType.SELL,
            'hold': SignalType.HOLD
        }
        
        signal = signal_map.get(max_outcome, SignalType.HOLD)
        
        # 构建推理说明
        reasoning = (
            f"Combined belief: {max_outcome}={max_belief:.2f}, "
            f"uncertain={uncertain_belief:.2f}"
        )
        
        return signal, max_belief, reasoning
    
    def update_weights(self, agent_accuracies: Dict[str, float]):
        """
        根据历史准确率更新权重
        
        Args:
            agent_accuracies: {agent_name: accuracy_rate}
        """
        total_accuracy = sum(agent_accuracies.values())
        
        if total_accuracy > 0:
            for agent_name, accuracy in agent_accuracies.items():
                # 新权重 = 该 Agent 准确率 / 总准确率
                self.dynamic_weights[agent_name] = accuracy / total_accuracy
            
            logger.info(f"更新权重：{self.dynamic_weights}")
        else:
            # 如果没有准确率数据，使用基础权重
            self.dynamic_weights = self.base_weights.copy()


class DecisionFusionEngine:
    """
    决策融合引擎主类
    
    整合所有 Agent 信号并生成最终决策
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        
        # Dempster-Shafer 融合器
        self.ds_fusion = DempsterShaferFusion()
        
        # ✅ Tavily 增强策略
        self.tavily_enhancer = TavilyEnhancedStrategy()
        
        # 配置参数
        self.min_confidence = self.config.get('min_confidence', 0.6)
        self.require_risk_approval = self.config.get('require_risk_approval', True)
        self.consensus_threshold = self.config.get('consensus_threshold', 0.5)
        
        # 🎯 V2.0: 仓位管理配置
        self.min_position = self.config.get('min_position', 0.01)  # 最小仓位
        self.max_position = self.config.get('max_position', 1.0)   # 最大仓位（默认1.0手）
        
        # 🎯 平滑机制：记录上一次仓位，限制变化幅度
        self.last_position = None  # 上一次的仓位
        self.max_change_ratio = 1.5  # 最大变化比例（50%）
        
        # 共识检查
        self.use_consensus = self.config.get('use_consensus', True)
        
        logger.info(f"🎯 DecisionFusionEngine 初始化完成 - 仓位范围: {self.min_position}-{self.max_position}手")
        logger.info(f"🎯 平滑机制已启用 - 最大变化比例: {self.max_change_ratio}x")
    
    def _dict_to_belief(self, signal_dict: Dict) -> Dict[str, float]:
        """
        将字典格式的信号转换为信念格式
        
        Args:
            signal_dict: 包含 'action' 和 'confidence' 的字典
        
        Returns:
            信念字典 {buy, sell, hold, uncertain}
        """
        try:
            action = signal_dict.get('action', 'hold').upper()
            confidence = signal_dict.get('confidence', 0.5)
            
            belief = {
                'buy': 0.0,
                'sell': 0.0,
                'hold': 0.0,
                'uncertain': 0.0
            }
            
            if action == 'BUY':
                belief['buy'] = confidence
            elif action == 'SELL':
                belief['sell'] = confidence
            elif action == 'HOLD':
                belief['hold'] = confidence
            else:
                belief['uncertain'] = confidence
            
            return belief
        except Exception as e:
            logger.error(f"❌ _dict_to_belief转换失败: {e}，使用默认信念")
            return {'buy': 0.0, 'sell': 0.0, 'hold': 0.5, 'uncertain': 0.5}
    
    def fuse_signals(
        self, 
        agent_signals: Dict[str, TradingSignal],
        market_data: Optional[Dict] = None  # 🎯 V2.0: 市场数据
    ) -> Optional[MultiAgentDecision]:
        """
        融合多个 Agent 的信号
        
        Args:
            agent_signals: {agent_name: TradingSignal}
        
        Returns:
            MultiAgentDecision 或 None
        """
        try:
            if not agent_signals:
                logger.warning("⚠️ 无 Agent 信号")
                return None

            # 1. 检查 Risk Agent 是否有一票否决权
            risk_signal = agent_signals.get('RiskAgent')

            if risk_signal and risk_signal.metadata.get('veto', False):
                logger.warning("🚫 RiskAgent 使用一票否决权")

                return MultiAgentDecision(
                    decision=SignalType.HOLD,
                    confidence=risk_signal.confidence,
                    agent_signals=agent_signals,
                    combined_belief={},
                    agreement_count=0,
                    disagreement_count=len(agent_signals),
                    veto_used=True,
                    position_size=0.0,
                    reasoning=f"Risk veto: {risk_signal.reasoning}"
                )

            # 🔧 新增: 2.5 信号冲突检测
            conflict_degree, conflict_stats = self.ds_fusion.detect_signal_conflict(agent_signals)
            if conflict_degree > 0.7:
                logger.warning(f"⚠️ Agent信号高度冲突: buy={conflict_stats.get('buy_count')}, "
                             f"sell={conflict_stats.get('sell_count')}, degree={conflict_degree:.2f}")
                return MultiAgentDecision(
                    decision=SignalType.HOLD,
                    confidence=1.0 - conflict_degree,
                    agent_signals=agent_signals,
                    combined_belief={},
                    agreement_count=conflict_stats.get('buy_count', 0),
                    disagreement_count=conflict_stats.get('sell_count', 0),
                    veto_used=False,
                    position_size=0.0,
                    reasoning=f"High signal conflict detected: {conflict_degree:.2f}"
                )

            # 3. 转换为证据格式
            beliefs = {}
            for agent_name, signal in agent_signals.items():
                if signal:
                    if isinstance(signal, dict):
                        beliefs[agent_name] = self._dict_to_belief(signal)
                    else:
                        beliefs[agent_name] = signal.to_belief()
                    logger.debug(f"{agent_name} 信念：{beliefs[agent_name]}")

            if not beliefs:
                logger.warning("⚠️ 无有效信念")
                return None
            
            # 🌐 2.5 Tavily 动态权重调整（基于实时新闻和市场情报）
            tavily_data = market_data.get('economic_data', {}) if market_data else {}
            
            if tavily_data.get('enhanced_analysis'):
                logger.info(f"🌐 应用 Tavily 动态权重调整...")
                
                # 获取 Technical Agent 信号用于一致性检查
                technical_signal = agent_signals.get('TechnicalAgent')
                
                # 调整 Agent 权重
                adjusted_weights = self.ds_fusion.dynamic_weights.copy()
                adjusted_weights = self.tavily_enhancer.adjust_agent_weights(
                    base_weights=adjusted_weights,
                    tavily_data=tavily_data,
                    technical_signal=technical_signal.to_dict() if technical_signal else None
                )
                
                # 应用调整后的权重
                old_weights = self.ds_fusion.dynamic_weights.copy()
                self.ds_fusion.dynamic_weights = adjusted_weights
                
                logger.info(f"🌐 权重调整: {old_weights} → {adjusted_weights}")
            
            # 3. 组合证据
            combined_belief = self.ds_fusion.combine_evidence(beliefs)
            
            # 4. 生成决策
            decision, confidence, reasoning = self.ds_fusion.make_decision(
                combined_belief,
                self.min_confidence
            )
            
            # 🌐 4.5 Tavily 入场条件检查（结合实时新闻过滤低质量信号）
            tavily_data = market_data.get('economic_data', {}) if market_data else {}
            
            if tavily_data.get('enhanced_analysis') and decision != SignalType.HOLD:
                logger.info(f"🌐 执行 Tavily 入场条件检查...")
                
                technical_signal = agent_signals.get('TechnicalAgent')
                
                if technical_signal:
                    entry_check = self.tavily_enhancer.should_enter_trade(
                        technical_signal=technical_signal.to_dict(),
                        tavily_data=tavily_data
                    )
                    
                    # 如果 Tavily 建议拒绝入场，强制 HOLD
                    if not entry_check.get('should_enter', True):
                        logger.warning(f"🌐 Tavily 拒绝入场: {entry_check.get('reason', '未知原因')}")
                        decision = SignalType.HOLD
                        confidence = entry_check.get('tavily_confidence', 0.5)
                        reasoning += f" | Tavily veto: {entry_check.get('reason')}"
                    elif entry_check.get('confidence_adjustment', 0) != 0:
                        # 应用置信度调整
                        adjustment = entry_check['confidence_adjustment']
                        confidence = max(0.0, min(1.0, confidence + adjustment))
                        reasoning += f" | Tavily adjustment: {adjustment:+.2f}"
                        
                        logger.info(f"🌐 Tavily 置信度调整: {confidence:.2f} ({adjustment:+.2f})")
            
            # 5. 共识检查
            agreement_count = 0
            disagreement_count = 0
            
            if self.use_consensus:
                for agent_name, signal in agent_signals.items():
                    # 获取信号类型
                    if isinstance(signal, dict):
                        signal_type_str = signal.get('action', 'HOLD').upper()
                        if signal_type_str == 'BUY':
                            signal_type = SignalType.BUY
                        elif signal_type_str == 'SELL':
                            signal_type = SignalType.SELL
                        elif signal_type_str == 'ALLOWED':
                            signal_type = SignalType.ALLOWED
                        else:
                            signal_type = SignalType.HOLD
                    else:
                        signal_type = signal.signal_type
                    
                    # 🔧 修复: ALLOWED信号不参与投票
                    if signal_type == SignalType.ALLOWED:
                        continue
                    
                    if signal_type == decision:
                        agreement_count += 1
                    # 🔧 修复: 正确判断方向相反 (一正一负)
                    elif (signal_type.value > 0 and decision.value < 0) or \
                         (signal_type.value < 0 and decision.value > 0):
                        disagreement_count += 1
                    # HOLD信号与任何非HOLD信号不算分歧
                    elif signal_type == SignalType.HOLD and decision != SignalType.HOLD:
                        # HOLD不反对任何方向
                        pass
                
                # 需要至少一半的 Agent 同意
                voting_agents = len(agent_signals) - sum(
                    1 for s in agent_signals.values()
                    if (isinstance(s, dict) and s.get('action', '').upper() == 'ALLOWED') or
                       (hasattr(s, 'signal_type') and s.signal_type == SignalType.ALLOWED)
                )
                
                if voting_agents > 0 and agreement_count < voting_agents * self.consensus_threshold:
                    logger.warning(f"⚠️ 共识不足：{agreement_count}/{voting_agents}")
                    decision = SignalType.HOLD
                    reasoning += f" | Consensus insufficient"
            
            # 6. 计算仓位
            position_size = self._calculate_position_size(
                decision, 
                confidence,
                agent_signals,
                market_data  # 🎯 V2.0: 传入市场数据进行精细计算
            )
            
            # 7. 创建决策对象
            final_decision = MultiAgentDecision(
                decision=decision,
                confidence=confidence,
                agent_signals=agent_signals,
                combined_belief=combined_belief,
                agreement_count=agreement_count,
                disagreement_count=disagreement_count,
                veto_used=False,
                position_size=position_size,
                reasoning=reasoning,
                market_data=market_data  # 🎯 V2.0: 传递市场数据
            )
            
            # 🌐 7.5 Tavily 风险预警（添加到决策元数据）
            tavily_data = market_data.get('economic_data', {}) if market_data else {}
            
            if tavily_data.get('enhanced_analysis'):
                risk_warning = self.tavily_enhancer.get_risk_warning(tavily_data)
                
                if risk_warning:
                    logger.warning(f"🌐 Tavily 风险预警: {risk_warning}")
                    # 将风险预警添加到决策的 reasoning 中
                    final_decision.reasoning += f" | ⚠️ Tavily Risk: {risk_warning}"
            
            logger.info(f"🎯 最终决策：{final_decision}")
            
            # 8. 发布到消息总线
            from .message_bus import publish, Topics
            publish(Topics.FINAL_DECISION, final_decision.to_dict(), sender="FusionEngine")
            
            return final_decision
            
        except Exception as e:
            logger.error(f"融合失败：{e}", exc_info=True)
            return None
    
    def _calculate_position_size(
        self,
        decision: SignalType,
        confidence: float,
        agent_signals: Dict[str, TradingSignal],
        market_data: Optional[Dict] = None  # 🎯 V2.0: 市场数据用于精细计算
    ) -> float:
        """
        🎯 V2.0: 基于多维度因素的精细化仓位计算
        
        考虑因素：
        1. 基础仓位（RiskAgent建议）
        2. 融合置信度（非线性调整）
        3. Agent一致性（阶梯式因子）
        4. 信号质量（平均置信度）
        5. 入场点位置（距离支撑/阻力位的远近）
        6. 波动率状态（ATR倍数）
        7. 风险收益比（SL/TP比例）
        8. 趋势强度（ADX指标）
        
        Args:
            decision: 决策类型
            confidence: 融合置信度 (0-1)
            agent_signals: 各 Agent 信号
            market_data: 市场数据（包含价格、ATR、ADX等）
        
        Returns:
            float: 建议手数
        """
        if decision == SignalType.HOLD:
            return 0.0
        
        # ===== 1. 基础仓位（来自 Risk Agent 建议）=====
        risk_signal = agent_signals.get('RiskAgent')
        base_position = risk_signal.suggested_position if risk_signal else 0.01
        
        # ===== 2. 基于融合置信度调整 =====
        # 🎯 V2.0: 非线性调整，高置信度给予更大权重
        if confidence < 0.5:
            # 低置信度: 保守 (0.5x-0.7x)
            confidence_factor = 0.5 + (confidence / 0.5) * 0.2
        elif confidence < 0.7:
            # 中等置信度: 标准 (0.7x-1.0x)
            confidence_factor = 0.7 + ((confidence - 0.5) / 0.2) * 0.3
        else:
            # 高置信度: 激进 (1.0x-1.2x)
            confidence_factor = 1.0 + min((confidence - 0.7) / 0.3 * 0.2, 0.2)
        
        # ===== 3. 基于一致性调整 =====
        agree_count = sum(1 for s in agent_signals.values() if s.signal_type == decision)
        total_agents = len(agent_signals)
        consensus_ratio = agree_count / total_agents if total_agents > 0 else 1.0
        
        # 🎯 V2.0: 阶梯式一致性因子
        if consensus_ratio >= 1.0:
            consensus_factor = 1.2  # 100%一致
        elif consensus_ratio >= 0.66:
            consensus_factor = 1.0  # 66%以上
        elif consensus_ratio >= 0.33:
            consensus_factor = 0.7  # 33%以上
        else:
            consensus_factor = 0.5  # 低于33%
        
        # ===== 4. 基于信号质量调整 =====
        # 🎯 V2.0: 考虑各Agent的信号置信度
        signal_confidences = [
            s.confidence for s in agent_signals.values() 
            if s.signal_type == decision and s.confidence > 0
        ]
        
        if signal_confidences:
            avg_signal_confidence = sum(signal_confidences) / len(signal_confidences)
            # 信号质量因子: 0.8-1.2
            quality_factor = 0.8 + (avg_signal_confidence * 0.4)
        else:
            quality_factor = 1.0
        
        # ===== 5. 🎯 V2.0: 入场点位置评估 =====
        entry_location_factor = self._evaluate_entry_location(decision, market_data)
        
        # ===== 6. 🎯 V2.0: 波动率状态调整 =====
        volatility_factor = self._evaluate_volatility(market_data)
        
        # ===== 7. 🎯 V2.0: 风险收益比优化 =====
        risk_reward_factor = self._evaluate_risk_reward(risk_signal)
        
        # ===== 8. 🎯 V2.0: 趋势强度评估 =====
        trend_strength_factor = self._evaluate_trend_strength(market_data)
        
        # ===== 9. 综合计算 =====
        position = (base_position * 
                   confidence_factor * 
                   consensus_factor * 
                   quality_factor *
                   entry_location_factor *
                   volatility_factor *
                   risk_reward_factor *
                   trend_strength_factor)
        
        # ===== 10. 🌐 Tavily 增强策略：基于实时新闻和市场情报优化仓位 =====
        tavily_data = market_data.get('economic_data', {}) if market_data else {}
        
        if tavily_data.get('enhanced_analysis') and tavily_data.get('tavily_confidence'):
            logger.info(f"🌐 应用 Tavily 仓位优化...")
            
            # 使用 Tavily 增强策略优化仓位
            optimized_position = self.tavily_enhancer.optimize_position_size(
                base_position_size=position,
                tavily_data=tavily_data,
                technical_signal=agent_signals.get('TechnicalAgent').to_dict() if agent_signals.get('TechnicalAgent') else None
            )
            
            logger.info(f"🌐 Tavily 优化: {position:.2f}手 → {optimized_position:.2f}手")
            position = optimized_position
        
        # ===== 10. 🎯 平滑机制：限制变化幅度 =====
        if self.last_position is not None and self.last_position > 0:
            # 计算允许的范围
            min_allowed = self.last_position / self.max_change_ratio
            max_allowed = self.last_position * self.max_change_ratio
            
            # 限制在范围内
            raw_position = position
            position = max(min_allowed, min(max_allowed, position))
            
            if raw_position != position:
                logger.info(f"🎯 平滑机制生效: {raw_position:.2f}手 → {position:.2f}手 "
                           f"(上次: {self.last_position:.2f}手, 限制: ±{((self.max_change_ratio-1)*100):.0f}%)")
        
        # ===== 11. 限制范围 =====
        # 🎯 V2.0: 使用配置的仓位范围
        position = max(self.min_position, min(position, self.max_position))
        
        # ===== 12. 调整为标准手数（0.01 的倍数）=====
        position = round(position * 100) / 100
        
        # ===== 13. 记录本次仓位供下次使用 =====
        self.last_position = position
        
        logger.debug(f"🎯 动态仓位计算: base={base_position:.2f}, "
                    f"conf={confidence_factor:.2f} (conf={confidence:.2f}), "
                    f"consensus={consensus_factor:.2f} ({agree_count}/{total_agents}), "
                    f"quality={quality_factor:.2f}, "
                    f"entry_loc={entry_location_factor:.2f}, "
                    f"volatility={volatility_factor:.2f}, "
                    f"risk_reward={risk_reward_factor:.2f}, "
                    f"trend={trend_strength_factor:.2f}, "
                    f"final={position:.2f}手")
        
        return position
    
    def _evaluate_entry_location(self, decision: SignalType, market_data: Optional[Dict]) -> float:
        """
        🎯 V2.0: 评估入场点位置的优劣
        
        BUY: 越接近支撑位越好
        SELL: 越接近阻力位越好
        
        Returns:
            float: 位置因子 (0.8-1.2)
        """
        if not market_data:
            return 1.0
        
        try:
            # 获取当前价格
            current_price = None
            if '5M' in market_data and hasattr(market_data['5M'], 'iloc'):
                current_price = float(market_data['5M']['close'].iloc[-1])
            elif isinstance(market_data.get('5M'), dict):
                current_price = market_data['5M'].get('close')
            
            if not current_price:
                return 1.0
            
            # 获取支撑阻力位
            support_levels = market_data.get('support_levels', [])
            resistance_levels = market_data.get('resistance_levels', [])
            
            if decision == SignalType.BUY and support_levels:
                # 找到最近的支撑位
                nearest_support = max([s for s in support_levels if s <= current_price], default=None)
                if nearest_support:
                    distance_pct = (current_price - nearest_support) / current_price
                    # 距离支撑位越近，因子越高
                    # 0%距离: 1.2x, 1%距离: 1.0x, 2%+距离: 0.8x
                    if distance_pct <= 0.005:  # 0.5%以内
                        location_factor = 1.2
                    elif distance_pct <= 0.01:  # 1%以内
                        location_factor = 1.0 + (0.01 - distance_pct) / 0.005 * 0.2
                    else:
                        location_factor = max(0.8, 1.0 - (distance_pct - 0.01) * 20)
                    
                    logger.debug(f"   📍 BUY入场位置: 距支撑{nearest_support:.2f} {distance_pct*100:.2f}% → 因子{location_factor:.2f}")
                    return location_factor
            
            elif decision == SignalType.SELL and resistance_levels:
                # 找到最近的阻力位
                nearest_resistance = min([r for r in resistance_levels if r >= current_price], default=None)
                if nearest_resistance:
                    distance_pct = (nearest_resistance - current_price) / current_price
                    # 距离阻力位越近，因子越高
                    if distance_pct <= 0.005:  # 0.5%以内
                        location_factor = 1.2
                    elif distance_pct <= 0.01:  # 1%以内
                        location_factor = 1.0 + (0.01 - distance_pct) / 0.005 * 0.2
                    else:
                        location_factor = max(0.8, 1.0 - (distance_pct - 0.01) * 20)
                    
                    logger.debug(f"   📍 SELL入场位置: 距阻力{nearest_resistance:.2f} {distance_pct*100:.2f}% → 因子{location_factor:.2f}")
                    return location_factor
        
        except Exception as e:
            logger.warning(f"⚠️ 入场位置评估失败: {e}")
        
        return 1.0
    
    def _evaluate_volatility(self, market_data: Optional[Dict]) -> float:
        """
        🎯 V2.0: 基于波动率调整仓位
        
        低波动: 可以适当增加仓位（止损更紧）
        高波动: 减少仓位（止损更宽）
        
        Returns:
            float: 波动率因子 (0.7-1.2)
        """
        if not market_data:
            return 1.0
        
        try:
            # 获取ATR值
            atr_value = None
            if '5M' in market_data and hasattr(market_data['5M'], 'columns'):
                if 'atr' in market_data['5M'].columns:
                    atr_series = market_data['5M']['atr'].dropna()
                    if len(atr_series) > 0:
                        atr_value = float(atr_series.iloc[-1])
            
            if not atr_value or atr_value <= 0:
                return 1.0
            
            # ATR转换为点数（黄金每点$0.01）
            atr_points = atr_value * 100
            
            # 根据ATR点数分档
            if atr_points < 300:
                # 低波动: 可以增加仓位
                vol_factor = 1.2
                vol_state = "LOW"
            elif atr_points < 600:
                # 中等波动: 标准
                vol_factor = 1.0
                vol_state = "NORMAL"
            elif atr_points < 1000:
                # 高波动: 减少仓位
                vol_factor = 0.85
                vol_state = "HIGH"
            else:
                # 极高波动: 大幅减少
                vol_factor = 0.7
                vol_state = "EXTREME"
            
            logger.debug(f"   📊 波动率状态: {vol_state} (ATR={atr_points:.0f}点) → 因子{vol_factor:.2f}")
            return vol_factor
        
        except Exception as e:
            logger.warning(f"⚠️ 波动率评估失败: {e}")
        
        return 1.0
    
    def _evaluate_risk_reward(self, risk_signal: Optional[TradingSignal]) -> float:
        """
        🎯 V2.0: 基于风险收益比调整仓位
        
        RR >= 3: 优秀，增加仓位
        RR >= 2: 良好，标准
        RR >= 1.5: 一般，减少
        RR < 1.5: 较差，大幅减少
        
        Returns:
            float: 风险收益因子 (0.6-1.2)
        """
        if not risk_signal or not hasattr(risk_signal, 'extra_data'):
            return 1.0
        
        try:
            extra = risk_signal.extra_data or {}
            sl_points = extra.get('sl_points')
            tp_points = extra.get('tp_points')
            
            if sl_points and tp_points and sl_points > 0:
                rr_ratio = tp_points / sl_points
                
                if rr_ratio >= 3.0:
                    # 优秀的风险收益比
                    rr_factor = 1.2
                elif rr_ratio >= 2.0:
                    # 良好的风险收益比
                    rr_factor = 1.0
                elif rr_ratio >= 1.5:
                    # 一般的风险收益比
                    rr_factor = 0.8
                else:
                    # 较差的风险收益比
                    rr_factor = 0.6
                
                logger.debug(f"   💰 风险收益比: {rr_ratio:.2f} (TP:{tp_points}/SL:{sl_points}) → 因子{rr_factor:.2f}")
                return rr_factor
        
        except Exception as e:
            logger.warning(f"⚠️ 风险收益评估失败: {e}")
        
        return 1.0
    
    def _evaluate_trend_strength(self, market_data: Optional[Dict]) -> float:
        """
        🎯 V2.0: 基于趋势强度（ADX）调整仓位
        
        ADX > 40: 强趋势，增加仓位
        ADX 25-40: 中等趋势，标准
        ADX < 25: 弱趋势/震荡，减少仓位
        
        Returns:
            float: 趋势强度因子 (0.7-1.2)
        """
        if not market_data:
            return 1.0
        
        try:
            # 获取ADX值
            adx_value = None
            if '4H' in market_data and hasattr(market_data['4H'], 'columns'):
                if 'adx' in market_data['4H'].columns:
                    adx_series = market_data['4H']['adx'].dropna()
                    if len(adx_series) > 0:
                        adx_value = float(adx_series.iloc[-1])
            
            if not adx_value or adx_value <= 0:
                return 1.0
            
            # 根据ADX分档
            if adx_value >= 40:
                # 强趋势
                trend_factor = 1.2
                trend_state = "STRONG"
            elif adx_value >= 25:
                # 中等趋势
                trend_factor = 1.0
                trend_state = "MODERATE"
            else:
                # 弱趋势/震荡
                trend_factor = 0.7 + (adx_value / 25) * 0.3
                trend_state = "WEAK"
            
            logger.debug(f"   📈 趋势强度: {trend_state} (ADX={adx_value:.1f}) → 因子{trend_factor:.2f}")
            return trend_factor
        
        except Exception as e:
            logger.warning(f"⚠️ 趋势强度评估失败: {e}")
        
        return 1.0
    
    def get_recommendation(self, decision: MultiAgentDecision) -> str:
        """
        获取人类可读的建议
        
        Args:
            decision: 多 Agent 决策
        
        Returns:
            str: 建议文本
        """
        if decision.decision == SignalType.HOLD:
            return "🤔 保持观望 - " + decision.reasoning
        
        action = "买入" if decision.decision.value > 0 else "卖出"
        
        reasons = []
        
        # 列出同意的 Agent
        agreeing_agents = [
            name for name, signal in decision.agent_signals.items()
            if signal.signal_type == decision.decision
        ]
        
        if agreeing_agents:
            reasons.append("、".join(agreeing_agents) + "支持")
        
        reasons.append(f"置信度：{decision.confidence:.0%}")
        reasons.append(f"仓位：{decision.position_size:.2f}手")
        
        if decision.veto_used:
            reasons.append("⚠️ 风控否决")
        
        return f"💡 建议{action}: " + ", ".join(reasons)
