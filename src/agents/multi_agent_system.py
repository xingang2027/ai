"""
多智能体系统总协调器
整合所有 Agent 和决策融合引擎

功能:
- 初始化所有 Agent
- 协调分析流程
- 生成最终交易信号
"""

from typing import Dict, Optional
from datetime import datetime
import pandas as pd
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

from .signal_types import TradingSignal, SignalType, MultiAgentDecision
from .technical_agent import TechnicalAgent
from .fundamental_agent import FundamentalAgent
from .sentiment_agent import SentimentAgent
from .risk_agent import RiskAgent
from .self_improving_agent import SelfImprovingAgent  # ✅ 新增
from .enhanced_fundamental_agent import EnhancedFundamentalAgent  # ✅ Tavily 增强版
from .breakout_pullback_agent import BreakoutPullbackAgent  # 🚀 突破回调策略
from .decision_fusion import DecisionFusionEngine
from .message_bus import subscribe, publish, Topics


class MultiAgentSystem:
    """
    多智能体系统主类
    
    使用示例:
        system = MultiAgentSystem(config)
        system.initialize()
        
        while True:
            decision = system.run_analysis_cycle(market_data)
            if decision:
                execute_trade(decision)
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        
        # 组件容器
        self.technical_agent: Optional[TechnicalAgent] = None
        self.fundamental_agent: Optional[FundamentalAgent] = None
        self.enhanced_fundamental_agent: Optional[EnhancedFundamentalAgent] = None  # ✅ Tavily 增强版
        self.sentiment_agent: Optional[SentimentAgent] = None
        self.risk_agent: Optional[RiskAgent] = None
        self.self_improving_agent: Optional[SelfImprovingAgent] = None  # ✅ 新增
        self.breakout_pullback_agent: Optional[BreakoutPullbackAgent] = None  # 🚀 突破回调策略
        self.fusion_engine: Optional[DecisionFusionEngine] = None
        
        # 状态
        self.is_initialized = False
        self.last_cycle_time: Optional[datetime] = None
        self.last_decision: Optional[MultiAgentDecision] = None
        
        # 性能统计
        self.stats = {
            'total_cycles': 0,
            'successful_decisions': 0,
            'trades_generated': 0
        }
        
        logger.info("🎯 MultiAgentSystem 创建完成")
    
    def initialize(self, risk_controller=None) -> bool:
        """
        初始化所有 Agent
        
        Args:
            risk_controller: 风控控制器实例（来自 Phase 1）
        
        Returns:
            bool: 是否成功初始化
        """
        try:
            logger.info("开始初始化多智能体系统...")
            logger.info(f"🔍 MultiAgentSystem 接收到的完整配置键: {list(self.config.keys())}")
            logger.info(f"🔍 配置中的 'risk' 键是否存在: {'risk' in self.config}")
            if 'risk' in self.config:
                logger.info(f"🔍 Risk 配置内容: {self.config['risk']}")
            
            # ⚡ 优化: 并行初始化独立的 Agent（加快速度）
            from concurrent.futures import ThreadPoolExecutor, as_completed
            import time
            
            parallel_start = time.time()
            agents = {}
            errors = []
            
            def init_technical():
                try:
                    agent = TechnicalAgent(self.config.get('technical', {}))
                    return ('technical', agent, None)
                except Exception as e:
                    return ('technical', None, str(e))
            
            def init_sentiment():
                try:
                    agent = SentimentAgent(self.config.get('sentiment', {}))
                    return ('sentiment', agent, None)
                except Exception as e:
                    return ('sentiment', None, str(e))
            
            def init_risk():
                try:
                    risk_config = self.config.get('risk', {})
                    agent = RiskAgent(risk_config, risk_controller=risk_controller)
                    return ('risk', agent, None)
                except Exception as e:
                    return ('risk', None, str(e))
            
            # 使用线程池并行初始化
            with ThreadPoolExecutor(max_workers=3) as executor:
                futures = {
                    executor.submit(init_technical): 'TechnicalAgent',
                    executor.submit(init_sentiment): 'SentimentAgent',
                    executor.submit(init_risk): 'RiskAgent'
                }
                
                for future in as_completed(futures):
                    agent_name = futures[future]
                    try:
                        agent_type, agent, error = future.result()
                        if agent:
                            agents[agent_type] = agent
                            logger.info(f"✅ {agent_name} 已激活")
                        else:
                            errors.append(f"{agent_name}: {error}")
                            logger.error(f"❌ {agent_name} 初始化失败: {error}")
                    except Exception as e:
                        errors.append(f"{agent_name}: {str(e)}")
                        logger.error(f"❌ {agent_name} 初始化异常: {e}")
            
            parallel_elapsed = time.time() - parallel_start
            logger.info(f"⚡ 并行初始化完成 ({parallel_elapsed:.2f}秒)")
            
            # 赋值给实例变量
            self.technical_agent = agents.get('technical')
            self.sentiment_agent = agents.get('sentiment')
            self.risk_agent = agents.get('risk')
            
            # ✅ 初始化 Self-Improving Agent
            try:
                self_improving_config = self.config.get('self_improving', {})
                self.self_improving_agent = SelfImprovingAgent(self_improving_config)
                logger.info("✅ SelfImprovingAgent 已激活")
            except Exception as e:
                logger.warning(f"⚠️ SelfImprovingAgent 初始化失败: {e}")
                self.self_improving_agent = None
            
            # 🚀 初始化 BreakoutPullbackAgent (突破回调策略)
            try:
                breakout_config = self.config.get('breakout_pullback', {})
                self.breakout_pullback_agent = BreakoutPullbackAgent(breakout_config)
                logger.info("✅ BreakoutPullbackAgent 已激活 - Sunrise Ogle Strategy")
            except Exception as e:
                logger.warning(f"⚠️ BreakoutPullbackAgent 初始化失败: {e}")
                self.breakout_pullback_agent = None
            
            # 检查是否有错误
            if errors:
                logger.warning(f"⚠️ 部分 Agent 初始化失败: {', '.join(errors)}")
            
            # ⚡ FundamentalAgent 懒加载（慢速，延迟到首次使用）
            self.fundamental_agent = None
            self._fundamental_config = self.config.get('fundamental', {})
            logger.info("⏭️ FundamentalAgent 延迟加载（首次分析时初始化）")
            
            # ✅ EnhancedFundamentalAgent 懒加载（Tavily 增强版）
            self.enhanced_fundamental_agent = None
            self._enhanced_fundamental_disabled = False
            logger.info("⏭️ EnhancedFundamentalAgent 延迟加载（Tavily 增强版）")
            
            # 5. 决策融合引擎
            # 🎯 V2.0: 合并 fusion 和 risk 配置（包含 position_management）
            fusion_config = self.config.get('fusion', {})
            risk_config = self.config.get('risk', {})
            
            # 如果 risk 中有 position_management，合并到 fusion_config
            if 'position_management' in risk_config:
                fusion_config.update(risk_config['position_management'])
                logger.info(f"🎯 DecisionFusion 加载仓位配置: {risk_config['position_management']}")
            
            self.fusion_engine = DecisionFusionEngine(fusion_config)
            logger.info("✅ DecisionFusionEngine 已激活")
            
            self.is_initialized = True
            
            # 发布系统启动事件
            publish(Topics.SYSTEM_START, {'status': 'initialized'}, sender="MultiAgentSystem")
            
            logger.info("🎉 多智能体系统初始化完成!")
            return True
            
        except Exception as e:
            logger.error(f"初始化失败：{e}", exc_info=True)
            return False
    
    def _ensure_fundamental_agent(self):
        """确保 FundamentalAgent 已初始化（懒加载）"""
        # 🔧 回测优化：如果已明确禁用，直接返回None
        if self.fundamental_agent is None and hasattr(self, '_fundamental_disabled'):
            return None
        
        if self.fundamental_agent is None:
            logger.info("🔄 首次使用，正在初始化 FundamentalAgent...")
            import time
            start_time = time.time()
            
            try:
                from src.agents.fundamental_agent import FundamentalAgent
                self.fundamental_agent = FundamentalAgent(self._fundamental_config)
                
                elapsed = time.time() - start_time
                logger.info(f"✅ FundamentalAgent 初始化完成 ({elapsed:.1f}秒)")
            except Exception as e:
                logger.error(f"❌ FundamentalAgent 初始化失败: {e}")
                self.fundamental_agent = None  # 保持 None，下次再试
        
        return self.fundamental_agent
    
    def _ensure_enhanced_fundamental_agent(self):
        """确保 EnhancedFundamentalAgent 已初始化（懒加载，Tavily 增强版）"""
        # 🔧 如果已明确禁用，直接返回None
        if self.enhanced_fundamental_agent is None and getattr(self, '_enhanced_fundamental_disabled', False):
            return None
        
        if self.enhanced_fundamental_agent is None:
            logger.info("🔄 首次使用，正在初始化 EnhancedFundamentalAgent (Tavily增强版)...")
            import time
            start_time = time.time()
            
            try:
                self.enhanced_fundamental_agent = EnhancedFundamentalAgent()
                
                # 检查 Tavily 是否配置成功
                if self.enhanced_fundamental_agent.search_tool:
                    elapsed = time.time() - start_time
                    logger.info(f"✅ EnhancedFundamentalAgent 初始化完成 ({elapsed:.1f}秒) - Tavily 已配置")
                else:
                    logger.warning("⚠️  EnhancedFundamentalAgent 初始化成功，但 Tavily 未配置")
                    logger.info("   将使用传统基本面分析")
            except Exception as e:
                logger.error(f"❌ EnhancedFundamentalAgent 初始化失败: {e}")
                self.enhanced_fundamental_agent = None  # 保持 None，下次再试
        
        return self.enhanced_fundamental_agent
    
    def run_analysis_cycle(self, market_data: Dict, fast_mode: bool = False) -> Optional[MultiAgentDecision]:
        """
        执行一轮完整的多 Agent 分析
        
        Args:
            market_data: 市场数据字典
                {
                    '4H': DataFrame,
                    '1H': DataFrame,
                    '5M': DataFrame,
                    'headlines': List[str],
                    'economic_data': Dict
                }
            fast_mode: 快速模式（跳过耗时Agent，用于手动触发分析）
        
        Returns:
            MultiAgentDecision 或 None
        """
        if not self.is_initialized:
            logger.error("❌ 系统未初始化，无法运行")
            return None
        
        try:
            # 记录开始时间
            import time
            start_time = time.time()
            logger.info(f"🚀 开始多智能体分析 (fast_mode={fast_mode})...")
            
            # 1. 收集所有 Agent 信号
            agent_signals: Dict[str, TradingSignal] = {}
            
            # Technical Agent（核心，始终执行）
            tech_signal = self.technical_agent.analyze(market_data)
            logger.debug(f"🔍 TechnicalAgent返回信号: {tech_signal}")
            if tech_signal:
                agent_signals['TechnicalAgent'] = tech_signal
                logger.info(f"✅ TechnicalAgent信号已收集: {tech_signal.signal_type.name} (conf={tech_signal.confidence:.2f})")
            else:
                logger.warning("⚠️ TechnicalAgent返回None，未收集到信号")
            
            # Fundamental Agent - ⚡ 懒加载，fast_mode下跳过
            if not fast_mode:
                fundamental_agent = self._ensure_fundamental_agent()
                if fundamental_agent:
                    fund_signal = fundamental_agent.analyze(market_data.get('economic_data'))
                    if fund_signal:
                        agent_signals['FundamentalAgent'] = fund_signal
            else:
                logger.debug("⏭️ Fast mode: 跳过FundamentalAgent")
            
            # ✅ EnhancedFundamentalAgent - Tavily 增强版（实时新闻 + 市场情绪）- 🚀 fast_mode下跳过
            if not fast_mode:
                enhanced_fundamental_agent = self._ensure_enhanced_fundamental_agent()
                if enhanced_fundamental_agent and enhanced_fundamental_agent.search_tool:
                    try:
                        # 🚀 检查是否到了分析时间
                        now = datetime.now()
                        should_analyze = False
                                    
                        if enhanced_fundamental_agent.last_analysis_time is None:
                            # 首次分析，执行
                            should_analyze = True
                            logger.info("🔍 EnhancedFundamentalAgent: 首次Tavily分析")
                        else:
                            hours_since_last = (now - enhanced_fundamental_agent.last_analysis_time).total_seconds() / 3600
                            if hours_since_last >= enhanced_fundamental_agent.analysis_interval_hours:
                                should_analyze = True
                                logger.info(f"🔍 EnhancedFundamentalAgent: 距离上次{hours_since_last:.1f}小时，执行Tavily分析")
                            else:
                                logger.debug(f"⏭️ EnhancedFundamentalAgent: 跳过Tavily分析（距离上次{hours_since_last:.1f}小时）")
                                    
                        if should_analyze:
                            # 获取交易品种
                            symbol = market_data.get('symbol', 'XAUUSD')
                                        
                            # 使用 Tavily 增强的基本面分析
                            enhanced_analysis = enhanced_fundamental_agent.analyze_with_news(symbol)
                                        
                            if enhanced_analysis and 'error' not in enhanced_analysis and not enhanced_analysis.get('skipped'):
                                # 将增强分析结果添加到 market_data 供其他 Agent 使用
                                if 'economic_data' not in market_data:
                                    market_data['economic_data'] = {}
                                            
                                market_data['economic_data']['enhanced_analysis'] = enhanced_analysis
                                market_data['economic_data']['news_sentiment'] = enhanced_analysis.get('news_analysis', {}).get('sentiment', 'neutral')
                                market_data['economic_data']['market_sentiment'] = enhanced_analysis.get('market_sentiment', {}).get('sentiment', 'neutral')
                                market_data['economic_data']['tavily_confidence'] = enhanced_analysis.get('confidence', 0.5)
                                            
                                logger.info(f"✅ EnhancedFundamentalAgent 分析完成: 置信度={enhanced_analysis['confidence']:.2f}")
                            elif enhanced_analysis and enhanced_analysis.get('skipped'):
                                logger.debug(f"⏭️ Tavily分析已跳过: {enhanced_analysis.get('reason', '')}")
                            else:
                                logger.warning(f"⚠️ EnhancedFundamentalAgent 分析失败: {enhanced_analysis.get('error', '未知错误')}")
                        # else: 已记录debug日志
                    except Exception as e:
                        logger.error(f"❌ EnhancedFundamentalAgent 分析异常: {e}")
                elif enhanced_fundamental_agent:
                    logger.debug("⏭️ EnhancedFundamentalAgent 已加载但 Tavily 未配置，跳过增强分析")
            else:
                logger.debug("⏭️ Fast mode: 跳过EnhancedFundamentalAgent")
            
            # Sentiment Agent（轻量级，始终执行）
            sent_signal = self.sentiment_agent.analyze(market_data)
            if sent_signal:
                agent_signals['SentimentAgent'] = sent_signal
            
            # Risk Agent (最后，因为它有一票否决权，始终执行）
            risk_signal = self.risk_agent.analyze(market_data)
            if risk_signal:
                agent_signals['RiskAgent'] = risk_signal
            
            # ✅ Self-Improving Agent (始终执行，但在fast_mode下使用简化模式)
            if self.self_improving_agent:
                if fast_mode:
                    improvement_signal = self.self_improving_agent.analyze_simple(market_data)
                else:
                    improvement_signal = self.self_improving_agent.analyze(market_data)
                
                if improvement_signal:
                    agent_signals['SelfImprovingAgent'] = improvement_signal
                    logger.info(f"✅ SelfImprovingAgent信号已收集: {improvement_signal.get('reasoning', '')}")
            
            elapsed_time = time.time() - start_time
            logger.info(f"📊 收集到 {len(agent_signals)} 个 Agent 信号用于融合 (耗时: {elapsed_time:.2f}秒)")
            
            # 2. 融合决策（不包含BreakoutPullbackAgent）
            if not agent_signals:
                logger.warning("⚠️ 无有效信号")
                
                # 🎯 修复: 即使没有信号也要更新统计
                self.last_cycle_time = datetime.now()
                self.stats['total_cycles'] += 1
                
                return None
            
            # 🎯 V2.0: 传递 market_data 给融合引擎
            final_decision = self.fusion_engine.fuse_signals(agent_signals, market_data)
            
            # 🚀 V3.0: BreakoutPullbackAgent独立执行，不参与投票融合
            breakout_decision = None
            if self.breakout_pullback_agent:
                breakout_signal = self.breakout_pullback_agent.analyze(market_data)
                if breakout_signal:
                    logger.info(f"🚀 BreakoutPullbackAgent独立信号: {breakout_signal.signal_type.name} "
                               f"(conf={breakout_signal.confidence:.2f}, phase={breakout_signal.metadata.get('state_machine_phase', 'N/A')})")
                    
                    # 🎯 独立信号处理策略：如果BreakoutPullbackAgent给出强信号，优先采用
                    if breakout_signal.signal_type in [SignalType.STRONG_BUY, SignalType.STRONG_SELL]:
                        logger.info(f"💥 BreakoutPullbackAgent强信号 detected! 覆盖融合决策")
                        # 创建新的决策对象，使用BreakoutPullbackAgent的信号
                        from .signal_types import MultiAgentDecision
                        breakout_decision = MultiAgentDecision(
                            decision=breakout_signal.signal_type,
                            confidence=breakout_signal.confidence,
                            agent_signals={'BreakoutPullbackAgent': breakout_signal},
                            combined_belief={'buy': 0.0, 'sell': 0.0, 'hold': 0.0, 'uncertain': 0.0},
                            agreement_count=1,
                            disagreement_count=0,
                            veto_used=False,
                            position_size=breakout_signal.suggested_position or 0.15,
                            reasoning=f"BreakoutPullback独立强信号: {breakout_signal.reasoning}",
                            market_data=market_data
                        )
                        final_decision = breakout_decision  # 覆盖原决策
                    elif final_decision and final_decision.decision == breakout_signal.signal_type:
                        # 方向一致，增强置信度
                        logger.info(f"✅ BreakoutPullbackAgent与融合决策方向一致，增强置信度")
                        final_decision.confidence = min(0.95, final_decision.confidence * 1.1)
                        final_decision.reasoning += f" | BreakoutPullback确认"
                    else:
                        # 方向不一致或融合决策为HOLD，记录但不覆盖
                        logger.info(f"⚠️ BreakoutPullbackAgent信号与融合决策不一致，保持融合决策")
            
            if final_decision:
                self.last_decision = final_decision
                self.last_cycle_time = datetime.now()
                
                self.stats['total_cycles'] += 1
                if final_decision.decision != SignalType.HOLD:
                    self.stats['trades_generated'] += 1
                
                # 打印决策摘要
                self._print_decision_summary(final_decision)
            
            return final_decision
            
        except Exception as e:
            logger.error(f"分析周期失败：{e}", exc_info=True)
            return None
    
    def _print_decision_summary(self, decision: MultiAgentDecision):
        """打印决策摘要"""
        
        emoji_map = {
            SignalType.BUY: "🟢",
            SignalType.SELL: "🔴",
            SignalType.HOLD: "⚪"
        }
        
        emoji = emoji_map.get(decision.decision, "⚪")
        
        print("\n" + "="*60)
        print(f"{emoji} 多智能体决策结果")
        print("="*60)
        print(f"决策：{decision.decision.name}")
        print(f"置信度：{decision.confidence:.1%}")
        print(f"仓位：{decision.position_size:.2f}手")
        print(f"同意：{decision.agreement_count} | 反对：{decision.disagreement_count}")
        
        if decision.veto_used:
            print("⚠️ 风控一票否决")
        
        print(f"\n推理：{decision.reasoning}")
        
        # 各 Agent 观点
        print("\n各 Agent 观点:")
        for name, signal in decision.agent_signals.items():
            if hasattr(signal, 'signal_type'):
                status = "✓" if signal.signal_type == decision.decision else "✗"
                print(f"  {status} {name}: {signal.signal_type.name} (conf={signal.confidence:.2f})")
            elif isinstance(signal, dict):
                signal_type_str = signal.get('signal_type', 'HOLD')
                status = "✓" if signal_type_str == decision.decision.name else "✗"
                print(f"  {status} {name}: {signal_type_str} (conf={signal.get('confidence', 0):.2f})")
            else:
                print(f"  ? {name}: {str(signal)}")
        
        print("="*60 + "\n")
    
    def get_system_status(self) -> Dict:
        """获取系统状态"""
        return {
            'initialized': self.is_initialized,
            'last_cycle': self.last_cycle_time.isoformat() if self.last_cycle_time else None,
            'last_decision': self.last_decision.to_dict() if self.last_decision else None,
            'stats': self.stats,
            'agents': {
                'technical': self.technical_agent.get_status() if self.technical_agent else None,
                'fundamental': self.fundamental_agent.get_status() if self.fundamental_agent else None,
                'enhanced_fundamental': self.enhanced_fundamental_agent.get_status() if self.enhanced_fundamental_agent else None,
                'sentiment': self.sentiment_agent.get_status() if self.sentiment_agent else None,
                'risk': self.risk_agent.get_status() if self.risk_agent else None
            }
        }
    
    def get_recommendation(self) -> str:
        """获取人类可读的建议"""
        if not self.last_decision:
            return "暂无决策"
        
        return self.fusion_engine.get_recommendation(self.last_decision)
    
    def cleanup(self):
        """清理资源"""
        logger.info("清理多智能体系统资源...")
        
        if self.technical_agent:
            self.technical_agent.cleanup()
        if self.fundamental_agent:
            self.fundamental_agent.cleanup()
        if self.sentiment_agent:
            self.sentiment_agent.cleanup()
        if self.risk_agent:
            self.risk_agent.cleanup()
        
        self.is_initialized = False
        logger.info("多智能体系统已停止")


# 便利函数
def create_multi_agent_system(
    config: Dict = None,
    risk_controller = None
) -> MultiAgentSystem:
    """
    快速创建并初始化多智能体系统
    
    Args:
        config: 配置字典
        risk_controller: 风控控制器
    
    Returns:
        MultiAgentSystem 实例
    """
    system = MultiAgentSystem(config)
    system.initialize(risk_controller)
    return system
