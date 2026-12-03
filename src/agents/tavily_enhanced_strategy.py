"""
Tavily 增强模块 - 策略优化

将 Tavily 的实时新闻和市场情报数据融合到交易策略中，
提升决策质量和风险控制能力。

功能:
- 动态权重调整（基于 Tavily 数据与技术信号的一致性）
- 仓位优化（利用 Tavily 置信度和市场情绪）
- 入场条件增强（结合新闻情感过滤低质量信号）
- 风险事件预警（重大新闻事件期间降低仓位）
"""

from typing import Dict, Optional
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class TavilyEnhancedStrategy:
    """
    Tavily 增强策略模块
    
    将 Tavily 实时数据融入现有交易策略
    """
    
    def __init__(self):
        """初始化 Tavily 增强策略"""
        
        # Tavily 数据权重配置
        self.config = {
            # 新闻情感权重（影响仓位计算）
            'news_sentiment_weight': 0.15,
            
            # 市场情绪权重（影响仓位计算）
            'market_sentiment_weight': 0.10,
            
            # Tavily 置信度阈值
            'tavily_confidence_threshold': 0.70,
            
            # 高影响新闻事件的仓位缩减比例
            'high_impact_news_reduction': 0.30,
            
            # 重大经济事件的仓位缩减比例
            'major_event_reduction': 0.50,
            
            # 情感一致性奖励（Tavily 与技术信号一致时）
            'consistency_bonus': 0.10,
            
            # 情感冲突惩罚（Tavily 与技术信号冲突时）
            'conflict_penalty': 0.15,
        }
        
        logger.info("✅ TavilyEnhancedStrategy 初始化完成")
    
    def adjust_agent_weights(
        self,
        base_weights: Dict[str, float],
        tavily_data: Dict,
        technical_signal: Optional[Dict] = None
    ) -> Dict[str, float]:
        """
        根据 Tavily 数据动态调整 Agent 权重
        
        Args:
            base_weights: 原始 Agent 权重配置
            tavily_data: Tavily 增强分析数据
            technical_signal: 技术指标信号（可选）
            
        Returns:
            调整后的权重配置
        """
        adjusted_weights = base_weights.copy()
        
        if not tavily_data or 'enhanced_analysis' not in tavily_data:
            logger.debug("⏭️  无 Tavily 数据，使用原始权重")
            return adjusted_weights
        
        try:
            enhanced = tavily_data['enhanced_analysis']
            tavily_confidence = enhanced.get('confidence', 0.5)
            
            # 获取 Tavily 推荐（支持多种字段路径）
            tavily_recommendation = enhanced.get('recommendation', 'neutral')
            if tavily_recommendation == 'neutral':
                # 尝试从 overall_assessment 中获取
                tavily_recommendation = enhanced.get('overall_assessment', {}).get('recommendation', 'neutral')
            
            logger.debug(f"📊 Tavily 推荐: {tavily_recommendation}, 置信度: {tavily_confidence}")
            
            # 检查情感一致性
            if technical_signal:
                consistency_bonus = self._check_sentiment_consistency(
                    tavily_recommendation,
                    technical_signal,
                    tavily_confidence
                )
                
                # 应用一致性奖励/惩罚
                if consistency_bonus > 0:
                    # 增加 TechnicalAgent 权重（信号一致，增强信心）
                    adjusted_weights['TechnicalAgent'] = min(
                        0.50,  # 上限 50%
                        adjusted_weights.get('TechnicalAgent', 0.35) + consistency_bonus
                    )
                    logger.info(f"✅ Tavily 与技术信号一致，TechnicalAgent 权重提升至 {adjusted_weights['TechnicalAgent']:.2f}")
                
                elif consistency_bonus < 0:
                    # 降低 TechnicalAgent 权重（信号冲突，降低信心）
                    adjusted_weights['TechnicalAgent'] = max(
                        0.20,  # 下限 20%
                        adjusted_weights.get('TechnicalAgent', 0.35) + consistency_bonus
                    )
                    logger.warning(f"⚠️  Tavily 与技术信号冲突，TechnicalAgent 权重降低至 {adjusted_weights['TechnicalAgent']:.2f}")
            
            # 根据 Tavily 置信度调整 FundamentalAgent 权重
            if tavily_confidence >= self.config['tavily_confidence_threshold']:
                # 高置信度，增加 FundamentalAgent 权重
                adjusted_weights['FundamentalAgent'] = min(
                    0.40,  # 上限 40%
                    adjusted_weights.get('FundamentalAgent', 0.25) + 0.10
                )
                logger.info(f"📈 Tavily 置信度高 ({tavily_confidence:.2f})，FundamentalAgent 权重提升")
            
            # 归一化权重
            total_weight = sum(adjusted_weights.values())
            if total_weight > 0:
                adjusted_weights = {k: v / total_weight for k, v in adjusted_weights.items()}
            
            logger.debug(f"📊 调整后权重: {adjusted_weights}")
            
        except Exception as e:
            logger.error(f"❌ 调整 Agent 权重失败: {e}")
        
        return adjusted_weights
    
    def optimize_position_size(
        self,
        base_position_size: float,
        tavily_data: Dict,
        technical_signal: Optional[Dict] = None
    ) -> float:
        """
        基于 Tavily 数据优化仓位大小
        
        Args:
            base_position_size: 基础仓位大小
            tavily_data: Tavily 增强分析数据
            technical_signal: 技术指标信号（可选）
            
        Returns:
            优化后的仓位大小
        """
        optimized_size = base_position_size
        
        if not tavily_data or 'enhanced_analysis' not in tavily_data:
            logger.debug("⏭️  无 Tavily 数据，使用基础仓位")
            return optimized_size
        
        try:
            enhanced = tavily_data['enhanced_analysis']
            
            # 1. 基于 Tavily 置信度调整
            tavily_confidence = enhanced.get('confidence', 0.5)
            confidence_factor = self._calculate_confidence_factor(tavily_confidence)
            
            # 2. 基于市场情绪调整
            market_sentiment = enhanced.get('market_sentiment', {}).get('sentiment', 'neutral')
            sentiment_factor = self._calculate_sentiment_factor(market_sentiment)
            
            # 3. 基于新闻情感调整
            news_sentiment = enhanced.get('news_analysis', {}).get('sentiment', 'neutral')
            news_factor = self._calculate_news_factor(news_sentiment)
            
            # 4. 检查是否有重大经济事件
            economic_events_raw = enhanced.get('economic_events', {})
            
            # 处理 economic_events 可能是列表或字典的情况
            if isinstance(economic_events_raw, list):
                economic_events = economic_events_raw
            elif isinstance(economic_events_raw, dict):
                economic_events = economic_events_raw.get('upcoming_events', [])
            else:
                economic_events = []
            
            event_factor = self._calculate_event_factor(economic_events)
            
            # 5. 综合调整
            combined_factor = (
                confidence_factor * (1 + self.config['news_sentiment_weight']) +
                sentiment_factor * (1 + self.config['market_sentiment_weight']) +
                news_factor * 0.5 +
                event_factor * 0.8
            ) / 4  # 平均化
            
            optimized_size = base_position_size * combined_factor
            
            # 确保仓位在合理范围内
            optimized_size = max(0.01, min(1.0, optimized_size))
            
            logger.info(f"📊 仓位优化: 基础={base_position_size:.2f}, 优化后={optimized_size:.2f}, 调整因子={combined_factor:.2f}")
            logger.info(f"   置信度因子: {confidence_factor:.2f}")
            logger.info(f"   市场情绪因子: {sentiment_factor:.2f}")
            logger.info(f"   新闻情感因子: {news_factor:.2f}")
            logger.info(f"   事件因子: {event_factor:.2f}")
            
        except Exception as e:
            logger.error(f"❌ 优化仓位失败: {e}")
        
        return optimized_size
    
    def should_enter_trade(
        self,
        technical_signal: Dict,
        tavily_data: Dict
    ) -> Dict:
        """
        判断是否应该入场（结合 Tavily 数据增强入场条件）
        
        Args:
            technical_signal: 技术指标信号
            tavily_data: Tavily 增强分析数据
            
        Returns:
            {
                'should_enter': bool,
                'reason': str,
                'confidence_adjustment': float
            }
        """
        result = {
            'should_enter': True,
            'reason': '技术信号有效',
            'confidence_adjustment': 0.0
        }
        
        if not tavily_data or 'enhanced_analysis' not in tavily_data:
            return result
        
        try:
            enhanced = tavily_data['enhanced_analysis']
            
            # 获取 Tavily 推荐（支持多种字段路径）
            tavily_recommendation = enhanced.get('recommendation', 'neutral')
            if tavily_recommendation == 'neutral':
                # 尝试从 overall_assessment 中获取
                tavily_recommendation = enhanced.get('overall_assessment', {}).get('recommendation', 'neutral')
            
            tavily_confidence = enhanced.get('confidence', 0.5)
            
            # 获取技术信号方向（支持多种字段名）
            technical_direction = technical_signal.get('direction', 0)  # 1=buy, -1=sell, 0=hold
            
            # 如果没有 direction 字段，尝试从 signal_type 推断
            if technical_direction == 0 and 'signal_type' in technical_signal:
                signal_type_str = str(technical_signal['signal_type']).upper()
                if 'BUY' in signal_type_str or 'LONG' in signal_type_str:
                    technical_direction = 1
                elif 'SELL' in signal_type_str or 'SHORT' in signal_type_str:
                    technical_direction = -1
            
            logger.debug(f"🔍 入场检查: Tavily={tavily_recommendation}, Tech direction={technical_direction}")
            
            # 检查 Tavily 与技术信号的一致性
            is_consistent = self._check_direction_consistency(
                tavily_recommendation,
                technical_direction
            )
            
            if not is_consistent:
                # 信号冲突
                if tavily_confidence >= self.config['tavily_confidence_threshold']:
                    # Tavily 置信度高，拒绝入场
                    result['should_enter'] = False
                    result['reason'] = f"Tavily 与技术信号冲突（Tavily: {tavily_recommendation}, 置信度: {tavily_confidence:.2f}）"
                    result['confidence_adjustment'] = -self.config['conflict_penalty']
                    logger.warning(f"⚠️  拒绝入场: {result['reason']}")
                else:
                    # Tavily 置信度低，允许入场但降低置信度
                    result['reason'] = f"信号冲突但 Tavily 置信度低 ({tavily_confidence:.2f})，允许入场但降低权重"
                    result['confidence_adjustment'] = -self.config['conflict_penalty'] * 0.5
                    logger.info(f"⚠️  {result['reason']}")
            else:
                # 信号一致，增强信心
                if tavily_confidence >= self.config['tavily_confidence_threshold']:
                    result['confidence_adjustment'] = self.config['consistency_bonus']
                    result['reason'] = f"Tavily 与技术信号一致，增强信心（Tavily: {tavily_recommendation}）"
                    logger.info(f"✅ {result['reason']}")
            
        except Exception as e:
            logger.error(f"❌ 判断入场条件失败: {e}")
        
        return result
    
    def get_risk_warning(self, tavily_data: Dict) -> Optional[str]:
        """
        根据 Tavily 数据生成风险预警
        
        Args:
            tavily_data: Tavily 增强分析数据
            
        Returns:
            风险预警信息（如果有）
        """
        if not tavily_data or 'enhanced_analysis' not in tavily_data:
            return None
        
        try:
            enhanced = tavily_data['enhanced_analysis']
            warnings = []
            
            # 检查经济事件
            economic_events_raw = enhanced.get('economic_events', {})
            
            # 处理 economic_events 可能是列表或字典的情况
            if isinstance(economic_events_raw, list):
                economic_events = economic_events_raw
            elif isinstance(economic_events_raw, dict):
                economic_events = economic_events_raw.get('upcoming_events', [])
            else:
                economic_events = []
            
            high_impact_events = [e for e in economic_events if e.get('impact') == 'high']
            
            if high_impact_events:
                event_names = [e.get('title', '未知事件') for e in high_impact_events[:3]]
                warnings.append(f"⚠️  近期有高影响经济事件: {', '.join(event_names)}")
            
            # 检查新闻情感极端情况
            news_sentiment = enhanced.get('news_analysis', {}).get('sentiment', 'neutral')
            if news_sentiment in ['very_bullish', 'very_bearish']:
                warnings.append(f"⚠️  新闻情感极端（{news_sentiment}），市场可能过度反应")
            
            # 检查市场情绪极端情况
            market_sentiment = enhanced.get('market_sentiment', {}).get('sentiment', 'neutral')
            if market_sentiment in ['very_bullish', 'very_bearish']:
                warnings.append(f"⚠️  市场情绪极端（{market_sentiment}），注意反转风险")
            
            # 检查 Tavily 置信度过低
            tavily_confidence = enhanced.get('confidence', 0.5)
            if tavily_confidence < 0.60:
                warnings.append(f"⚠️  Tavily 分析置信度较低 ({tavily_confidence:.2f})，建议谨慎")
            
            if warnings:
                return " | ".join(warnings)
            
            return None
            
        except Exception as e:
            logger.error(f"❌ 生成风险预警失败: {e}")
            return None
    
    # ==================== 辅助方法 ====================
    
    def _check_sentiment_consistency(
        self,
        tavily_recommendation: str,
        technical_signal: Dict,
        tavily_confidence: float
    ) -> float:
        """
        检查 Tavily 推荐与技术信号的一致性
        
        Returns:
            一致性奖励（正数）或惩罚（负数）
        """
        # 获取技术信号方向（支持多种字段名）
        tech_direction = technical_signal.get('direction', 0)  # 1=buy, -1=sell, 0=hold
        
        # 如果没有 direction 字段，尝试从 signal_type 推断
        if tech_direction == 0 and 'signal_type' in technical_signal:
            signal_type_str = str(technical_signal['signal_type']).upper()
            if 'BUY' in signal_type_str or 'LONG' in signal_type_str:
                tech_direction = 1
            elif 'SELL' in signal_type_str or 'SHORT' in signal_type_str:
                tech_direction = -1
        
        logger.debug(f"🔍 一致性检查: Tavily={tavily_recommendation}, Tech direction={tech_direction}")
        
        if tavily_recommendation == 'buy' and tech_direction == 1:
            bonus = self.config['consistency_bonus'] * tavily_confidence
            logger.info(f"✅ Tavily BUY 与技术信号一致 (+{bonus:.2f})")
            return bonus
        elif tavily_recommendation == 'sell' and tech_direction == -1:
            bonus = self.config['consistency_bonus'] * tavily_confidence
            logger.info(f"✅ Tavily SELL 与技术信号一致 (+{bonus:.2f})")
            return bonus
        elif tavily_recommendation == 'buy' and tech_direction == -1:
            penalty = -self.config['conflict_penalty'] * tavily_confidence
            logger.warning(f"⚠️  Tavily BUY 与技术信号 SELL 冲突 ({penalty:.2f})")
            return penalty
        elif tavily_recommendation == 'sell' and tech_direction == 1:
            penalty = -self.config['conflict_penalty'] * tavily_confidence
            logger.warning(f"⚠️  Tavily SELL 与技术信号 BUY 冲突 ({penalty:.2f})")
            return penalty
        
        return 0.0
    
    def _check_direction_consistency(
        self,
        tavily_recommendation: str,
        technical_direction: int
    ) -> bool:
        """检查 Tavily 推荐与技术方向是否一致"""
        if tavily_recommendation == 'buy' and technical_direction == 1:
            return True
        elif tavily_recommendation == 'sell' and technical_direction == -1:
            return True
        elif tavily_recommendation in ['hold', 'neutral'] or technical_direction == 0:
            return True
        
        return False
    
    def _calculate_confidence_factor(self, confidence: float) -> float:
        """
        基于 Tavily 置信度计算调整因子
        
        Returns:
            0.5 - 1.5 之间的因子
        """
        if confidence >= 0.90:
            return 1.3  # 高置信度，增加仓位
        elif confidence >= 0.80:
            return 1.2
        elif confidence >= 0.70:
            return 1.1
        elif confidence >= 0.60:
            return 1.0  # 中等置信度，保持原仓位
        elif confidence >= 0.50:
            return 0.9  # 低置信度，减少仓位
        else:
            return 0.8  # 很低置信度，大幅减少仓位
    
    def _calculate_sentiment_factor(self, sentiment: str) -> float:
        """
        基于市场情绪计算调整因子
        
        Returns:
            0.7 - 1.3 之间的因子
        """
        sentiment_map = {
            'very_bullish': 1.3,
            'bullish': 1.15,
            'neutral': 1.0,
            'bearish': 0.85,
            'very_bearish': 0.7
        }
        return sentiment_map.get(sentiment, 1.0)
    
    def _calculate_news_factor(self, sentiment: str) -> float:
        """
        基于新闻情感计算调整因子
        
        Returns:
            0.7 - 1.3 之间的因子
        """
        sentiment_map = {
            'very_bullish': 1.25,
            'bullish': 1.12,
            'neutral': 1.0,
            'bearish': 0.88,
            'very_bearish': 0.75
        }
        return sentiment_map.get(sentiment, 1.0)
    
    def _calculate_event_factor(self, events: list) -> float:
        """
        基于经济事件计算调整因子
        
        Returns:
            0.5 - 1.0 之间的因子（有重大事件时减少仓位）
        """
        if not events:
            return 1.0
        
        # 检查是否有高影响事件
        high_impact_count = sum(1 for e in events if e.get('impact') == 'high')
        
        if high_impact_count > 0:
            # 有高影响事件，大幅减少仓位
            return max(0.5, 1.0 - high_impact_count * self.config['major_event_reduction'])
        
        # 检查是否有中影响事件
        medium_impact_count = sum(1 for e in events if e.get('impact') == 'medium')
        
        if medium_impact_count > 0:
            # 有中影响事件，适度减少仓位
            return max(0.7, 1.0 - medium_impact_count * self.config['high_impact_news_reduction'] * 0.5)
        
        return 1.0
