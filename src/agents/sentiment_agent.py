"""
情绪分析 Agent（简化版）
基于财经新闻关键词判断市场情绪

职责:
- 分析新闻标题
- 提取情绪分数
- 判断市场倾向
"""

from typing import Dict, List, Optional
from datetime import datetime
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

from .base_agent import DataAgent
from .signal_types import TradingSignal, SignalType, create_signal


class SentimentAgent(DataAgent):
    """
    情绪分析智能体（简化版）
    
    初期实现:
    - 基于关键词规则
    - 简单的情绪打分
    - 无需 ML 模型
    """
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__("SentimentAgent", config)
        
        # 黄金利好词汇
        self.gold_bullish_words = [
            'safe haven',           # 避险
            'inflation hedge',      # 通胀对冲
            'dollar weakness',      # 美元疲软
            'geopolitical tension', # 地缘紧张
            'market uncertainty',   # 市场不确定性
            'fed dovish',          # 美联储鸽派
            'rate cut',            # 降息
            'stimulus',            # 刺激计划
            'crisis',              # 危机
            'fear',                # 恐惧
            'recession',           # 衰退
            'bond yields fall',    # 收益率下跌
        ]
        
        # 黄金利空词汇
        self.gold_bearish_words = [
            'dollar strength',     # 美元走强
            'rising yields',       # 收益率上升
            'risk-on',            # 风险偏好
            'economic recovery',   # 经济复苏
            'fed hawkish',        # 美联储鹰派
            'rate hike',          # 加息
            'strong economy',     # 强劲经济
            'bull market',        # 牛市
            'optimism',           # 乐观
            'growth',             # 增长
        ]
        
        # 权重配置
        self.word_weights = {
            'safe haven': 1.5,
            'crisis': 1.3,
            'rate cut': 1.4,
            'rate hike': 1.4,
        }
        
        logger.info("📊 SentimentAgent 初始化完成（基于规则）")
    
    def analyze(self, market_data: Optional[Dict] = None) -> Optional[TradingSignal]:
        """
        分析市场情绪
        
        Args:
            market_data: 包含新闻标题等数据
        
        Returns:
            TradingSignal
        """
        try:
            # 1. 获取新闻标题
            headlines = self._get_headlines(market_data)
            
            if not headlines:
                logger.debug("🤔 无新闻数据，返回中性观点")
                return create_signal(
                    agent_name=self.name,
                    signal='hold',
                    confidence=0.2,
                    reasoning="无可用新闻"
                )
            
            # 2. 分析每条新闻
            sentiment_scores = []
            
            for headline in headlines:
                score = self._analyze_single_headline(headline)
                sentiment_scores.append(score)
            
            # 3. 综合情绪分数
            avg_score = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0.0
            
            # 4. 转换为信号
            if avg_score > 0.3:
                signal = SignalType.BUY
                confidence = min(1.0, abs(avg_score))
                reasoning = f"正面情绪主导 (score={avg_score:.2f})"
            elif avg_score < -0.3:
                signal = SignalType.SELL
                confidence = min(1.0, abs(avg_score))
                reasoning = f"负面情绪主导 (score={avg_score:.2f})"
            else:
                signal = SignalType.HOLD
                confidence = 1.0 - abs(avg_score)
                reasoning = f"情绪中性 (score={avg_score:.2f})"
            
            # 5. 创建信号
            final_signal = create_signal(
                agent_name=self.name,
                signal=signal.name.lower(),
                confidence=confidence * 0.8,  # 降低置信度（规则方法不太可靠）
                reasoning=reasoning,
                metadata={
                    'sentiment_score': avg_score,
                    'news_count': len(headlines),
                    'bullish_count': sum(1 for s in sentiment_scores if s > 0),
                    'bearish_count': sum(1 for s in sentiment_scores if s < 0),
                    'sample_headlines': headlines[:3]  # 仅保留前 3 条示例
                }
            )
            
            self.last_signal = final_signal
            self.last_analysis_time = datetime.now()
            
            logger.info(f"📊 {final_signal}")
            return final_signal
            
        except Exception as e:
            logger.error(f"SentimentAgent 分析失败：{e}")
            return None
    
    def _analyze_single_headline(self, headline: str) -> float:
        """
        分析单条新闻标题
        
        Args:
            headline: 新闻标题
        
        Returns:
            float: 情绪分数 (-1 到 +1)
        """
        headline_lower = headline.lower()
        
        bullish_score = 0.0
        bearish_score = 0.0
        
        # 计算利好得分
        for word in self.gold_bullish_words:
            if word in headline_lower:
                weight = self.word_weights.get(word, 1.0)
                bullish_score += weight
        
        # 计算利空得分
        for word in self.gold_bearish_words:
            if word in headline_lower:
                weight = self.word_weights.get(word, 1.0)
                bearish_score += weight
        
        # 归一化
        total = bullish_score + bearish_score
        
        if total == 0:
            return 0.0  # 中性
        
        # 最终分数：+1 (极度利好) 到 -1 (极度利空)
        final_score = (bullish_score - bearish_score) / max(total, 1.0)
        
        return final_score
    
    def _get_headlines(self, market_data: Optional[Dict]) -> List[str]:
        """
        获取新闻标题列表
        
        Args:
            market_data: 包含新闻数据的字典
        
        Returns:
            List[str]: 标题列表
        """
        if not market_data:
            return []
        
        # 从缓存获取
        cached = self._get_cached_data('headlines')
        if cached:
            return cached
        
        # 从 market_data 提取
        headlines = market_data.get('headlines', [])
        
        if isinstance(headlines, str):
            # 如果是单个字符串，按行分割
            headlines = [h.strip() for h in headlines.split('\n') if h.strip()]
        
        # 缓存（5 分钟）
        if headlines:
            self._set_cached_data('headlines', headlines)
        
        return headlines
    
    def add_custom_words(self, words: List[str], sentiment: str, weight: float = 1.0):
        """
        添加自定义词汇
        
        Args:
            words: 词汇列表
            sentiment: 'bullish' 或 'bearish'
            weight: 权重
        """
        if sentiment.lower() == 'bullish':
            self.gold_bullish_words.extend(words)
            logger.info(f"添加看涨词汇：{words}")
        elif sentiment.lower() == 'bearish':
            self.gold_bearish_words.extend(words)
            logger.info(f"添加看跌词汇：{words}")
        
        for word in words:
            self.word_weights[word] = weight
    
    def get_sentiment_report(self, headlines: List[str] = None) -> str:
        """
        生成情绪报告
        
        Args:
            headlines: 新闻标题列表
        
        Returns:
            str: 报告文本
        """
        if not headlines:
            headlines = self._get_cached_data('headlines') or []
        
        if not headlines:
            return "无可用新闻数据"
        
        bullish_count = 0
        bearish_count = 0
        neutral_count = 0
        
        for headline in headlines:
            score = self._analyze_single_headline(headline)
            
            if score > 0.2:
                bullish_count += 1
            elif score < -0.2:
                bearish_count += 1
            else:
                neutral_count += 1
        
        total = len(headlines)
        
        report = "📊 市场情绪分析:\n\n"
        report += f"总新闻数：{total}\n"
        report += f"🟢 利好：{bullish_count} ({bullish_count/total*100:.1f}%)\n"
        report += f"🔴 利空：{bearish_count} ({bearish_count/total*100:.1f}%)\n"
        report += f"⚪ 中性：{neutral_count} ({neutral_count/total*100:.1f}%)\n\n"
        
        if bullish_count > bearish_count:
            report += "总体情绪：偏向利好黄金 📈\n"
        elif bearish_count > bullish_count:
            report += "总体情绪：偏向利空黄金 📉\n"
        else:
            report += "总体情绪：中性 ⚖️\n"
        
        return report
