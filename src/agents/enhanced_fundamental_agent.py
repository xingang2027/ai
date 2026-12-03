"""
FundamentalAgent 增强模块 - Tavily + DeepSeek 双引擎集成

为基本面分析智能体添加：
- 实时新闻监控（Tavily）
- 深度语义分析（DeepSeek）
- 智能降级机制
- 自动选择最佳分析方式
"""

from agents.base_agent import BaseAgent
from agents.signal_types import TradingSignal, SignalType
from utils.tavily_search import TavilySearchTool
from ai_models.deepseek_analyzer import DeepSeekAnalyzer
from loguru import logger
from datetime import datetime, timedelta
from typing import Optional, Dict
import os


class EnhancedFundamentalAgent(BaseAgent):
    """
    增强的基本面分析智能体
    
    在传统基本面分析基础上，添加：
    - 实时新闻监控
    - 央行政策追踪
    - 经济事件预警
    - 市场情绪分析
    """
    
    def __init__(self):
        super().__init__("EnhancedFundamentalAgent")
        
        # 初始化 Tavily 搜索工具
        self.search_tool = None
        self._initialize_search_tool()
        
        # ✅ 新增：初始化 DeepSeek 分析器
        self.deepseek_analyzer = None
        self._initialize_deepseek_analyzer()
        
        # 缓存最近的分析结果
        self.analysis_cache = {}
        self.cache_duration_hours = 6
        
        # 分析策略配置
        self.analysis_strategy = "auto"  # auto/deepseek/tavily/hybrid
        
        logger.info("✅ EnhancedFundamentalAgent 初始化完成")
        logger.info(f"   Tavily: {'✅ 已配置' if self.search_tool else '❌ 未配置'}")
        logger.info(f"   DeepSeek: {'✅ 已配置' if self.deepseek_analyzer and self.deepseek_analyzer.enabled else '❌ 未配置'}")
    
    def _initialize_search_tool(self):
        """初始化 Tavily 搜索工具"""
        try:
            # 尝试从配置文件读取
            config_file = 'config/trading_config.yaml'
            if os.path.exists(config_file):
                import yaml
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                
                if 'tavily' in config and 'api_key' in config['tavily']:
                    api_key = config['tavily']['api_key']
                    max_results = config['tavily'].get('max_results', 5)
                    self.search_tool = TavilySearchTool(
                        api_key=api_key,
                        max_results=max_results
                    )
                    logger.info("✅ Tavily 搜索工具已配置（从配置文件）")
                    return
            
            # 尝试从环境变量读取
            api_key = os.getenv('TAVILY_API_KEY')
            if api_key:
                self.search_tool = TavilySearchTool(api_key=api_key)
                logger.info("✅ Tavily 搜索工具已配置（从环境变量）")
                return
            
            logger.warning("⚠️  Tavily API Key 未配置，搜索功能将不可用")
            
        except Exception as e:
            logger.error(f"❌ 初始化 Tavily 搜索工具失败: {e}")
    
    def _initialize_deepseek_analyzer(self):
        """初始化 DeepSeek 分析器"""
        try:
            # 从环境变量读取 API Key
            api_key = os.getenv('DEEPSEEK_API_KEY')
            
            if api_key:
                self.deepseek_analyzer = DeepSeekAnalyzer(api_key=api_key)
                logger.info("✅ DeepSeek 分析器已配置")
            else:
                logger.warning("⚠️  DeepSeek API Key 未配置")
                
        except Exception as e:
            logger.error(f"❌ 初始化 DeepSeek 分析器失败: {e}")
    
    def analyze(self, market_data: dict) -> Optional['TradingSignal']:
        """
        分析市场数据（覆盖基类抽象方法）
        
        Args:
            market_data: 市场数据字典，需包含 'symbol' 键
            
        Returns:
            TradingSignal 或 None
        """
        try:
            # 从 market_data 中提取 symbol
            symbol = None
            if isinstance(market_data, dict):
                symbol = market_data.get('symbol') or market_data.get('instrument')
            
            if not symbol:
                logger.warning("market_data 中未找到 symbol")
                return None
            
            # 调用增强分析
            result = self.analyze_with_news(symbol)
            if result and result.get('overall_assessment', {}).get('recommendation') in ('buy', 'sell'):
                assessment = result['overall_assessment']
                recommendation = assessment['recommendation']
                signal_type = SignalType.BUY if recommendation == 'buy' else SignalType.SELL
                
                return TradingSignal(
                    agent_name=self.name,
                    signal_type=signal_type,
                    confidence=assessment.get('confidence', 0.5),
                    reasoning=f"Enhanced fundamental analysis: {assessment.get('reasoning', [])}",
                    metadata={
                        'source': 'enhanced_fundamental',
                        'symbol': symbol,
                        'traditional_analysis': result.get('traditional_analysis'),
                        'news_analysis': result.get('news_analysis'),
                        'market_sentiment': result.get('market_sentiment'),
                        'overall_assessment': assessment
                    }
                )
            return None
        except Exception as e:
            logger.error(f"EnhancedFundamentalAgent.analyze 失败: {e}")
            return None
    
    def analyze_with_news(self, symbol: str) -> dict:
        """
        结合新闻的基本面分析
        
        Args:
            symbol: 交易品种
            
        Returns:
            增强版基本面分析结果
        """
        logger.info(f"📊 开始增强基本面分析: {symbol}")
        
        result = {
            'symbol': symbol,
            'timestamp': datetime.now().isoformat(),
            'traditional_analysis': {},
            'news_analysis': {},
            'economic_events': {},
            'market_sentiment': {},
            'overall_assessment': {},
            'confidence': 0.0
        }
        
        # 1. 传统基本面分析（保留原有逻辑）
        result['traditional_analysis'] = self._traditional_analysis(symbol)
        
        # 2. 新闻分析（新增）
        if self.search_tool:
            news_result = self._analyze_news(symbol)
            result['news_analysis'] = news_result
            
            # 3. 经济事件（新增）
            events_result = self._check_economic_events(symbol)
            result['economic_events'] = events_result
            
            # 4. 市场情绪（新增）
            sentiment_result = self._analyze_market_sentiment(symbol)
            result['market_sentiment'] = sentiment_result
            
            # 5. 综合评估
            result['overall_assessment'] = self._combine_all_analysis(
                result['traditional_analysis'],
                news_result,
                events_result,
                sentiment_result
            )
            
            # 6. 计算置信度
            result['confidence'] = self._calculate_confidence(result)
        else:
            logger.warning("⚠️  搜索工具未配置，仅返回传统分析")
            result['overall_assessment'] = result['traditional_analysis']
            result['confidence'] = 0.5
        
        # 缓存结果
        self._cache_result(symbol, result)
        
        logger.info(f"✅ 增强基本面分析完成 (置信度: {result['confidence']:.2f})")
        
        return result
    
    def _traditional_analysis(self, symbol: str) -> dict:
        """
        传统基本面分析（简化版，实际应该调用原有的分析逻辑）
        
        Args:
            symbol: 交易品种
            
        Returns:
            传统分析结果
        """
        # TODO: 这里应该调用原有的基本面分析逻辑
        # 目前返回占位数据
        
        return {
            'method': 'traditional',
            'note': '这是传统分析方法，应替换为实际的基本面分析逻辑',
            'factors': {
                'interest_rate_differential': 'neutral',
                'economic_indicators': 'neutral',
                'political_stability': 'stable'
            },
            'recommendation': 'hold',
            'strength': 0.5
        }
    
    def _analyze_news(self, symbol: str) -> dict:
        """
        分析相关新闻（智能选择最佳分析方式）
        
        Args:
            symbol: 交易品种
            
        Returns:
            新闻分析结果
        """
        logger.info(f"🔍 搜索 {symbol} 相关新闻...")
        
        # 1. 使用 Tavily 搜索新闻
        if not self.search_tool:
            logger.warning("⚠️  Tavily 未配置，跳过新闻搜索")
            return {'error': 'Tavily 未配置', 'status': 'failed'}
        
        news_result = self.search_tool.search_news(
            topic="central bank policy economic data",
            symbol=symbol,
            days_back=3
        )
        
        if not news_result['success']:
            logger.warning(f"⚠️  新闻搜索失败: {news_result.get('error')}")
            return {'error': news_result.get('error'), 'status': 'failed'}
        
        # 2. ✅ 智能选择分析方式
        analysis_method = self._select_analysis_method()
        logger.info(f"🎯 选择分析方式: {analysis_method}")
        
        if analysis_method == "deepseek" and self.deepseek_analyzer and self.deepseek_analyzer.enabled:
            # 使用 DeepSeek 深度分析
            return self._analyze_news_with_deepseek(news_result, symbol)
        elif analysis_method == "hybrid":
            # 混合模式：Tavily + DeepSeek
            return self._analyze_news_hybrid(news_result, symbol)
        else:
            # 传统关键词分析（回退方案）
            return self._analyze_news_traditional(news_result)
    
    def _select_analysis_method(self) -> str:
        """
        智能选择分析方式
        
        Returns:
            'deepseek' / 'tavily' / 'hybrid' / 'traditional'
        """
        # 如果配置了强制策略，直接使用
        if self.analysis_strategy != "auto":
            return self.analysis_strategy
        
        # 自动选择逻辑
        has_deepseek = self.deepseek_analyzer and self.deepseek_analyzer.enabled
        has_tavily = self.search_tool is not None
        
        if has_deepseek and has_tavily:
            # 两者都有，使用混合模式
            return "hybrid"
        elif has_deepseek:
            # 只有 DeepSeek
            return "deepseek"
        elif has_tavily:
            # 只有 Tavily，使用传统方法
            return "tavily"
        else:
            # 都没有
            return "traditional"
    
    def _analyze_news_with_deepseek(self, news_result: dict, symbol: str) -> dict:
        """
        使用 DeepSeek 深度分析新闻
        
        Args:
            news_result: Tavily 搜索结果
            symbol: 交易品种
            
        Returns:
            DeepSeek 增强版分析结果
        """
        logger.info(f"🤖 使用 DeepSeek 深度分析 ({len(news_result.get('results', []))} 条新闻)")
        
        # 取前 3 条最重要的新闻进行深度分析
        top_news = news_result.get('results', [])[:3]
        deepseek_analyses = []
        
        for i, article in enumerate(top_news, 1):
            news_text = f"标题: {article.get('title', '')}\n内容: {article.get('content', '')}"
            
            try:
                analysis = self.deepseek_analyzer.analyze_news(
                    news_text=news_text,
                    symbol=symbol,
                    max_tokens=512
                )
                deepseek_analyses.append(analysis)
                logger.info(f"   [{i}/{len(top_news)}] ✅ 分析完成")
            except Exception as e:
                logger.warning(f"   [{i}/{len(top_news)}] ❌ 分析失败: {e}")
        
        # 综合所有 DeepSeek 分析结果
        overall_sentiment = self._aggregate_sentiment(deepseek_analyses)
        key_insights = self._extract_key_insights(deepseek_analyses)
        
        result = {
            'status': 'success',
            'method': 'deepseek',
            'total_articles': news_result['total_results'],
            'analyzed_articles': len(deepseek_analyses),
            'ai_summary': news_result.get('answer', ''),
            'overall_sentiment': overall_sentiment,
            'key_insights': key_insights,
            'deepseek_analyses': deepseek_analyses,
            'articles': [
                {
                    'title': article.get('title', ''),
                    'url': article.get('url', ''),
                    'published_date': article.get('published_date', ''),
                    'snippet': article.get('content', '')[:200]
                }
                for article in top_news
            ],
            'metadata': {
                'analyzer': 'deepseek',
                'model': self.deepseek_analyzer.model if self.deepseek_analyzer else 'unknown',
                'statistics': self.deepseek_analyzer.get_statistics() if self.deepseek_analyzer else {}
            }
        }
        
        logger.info(f"✅ DeepSeek 分析完成 - 情感: {overall_sentiment}, 洞察数: {len(key_insights)}")
        
        return result
    
    def _analyze_news_hybrid(self, news_result: dict, symbol: str) -> dict:
        """
        混合分析模式：Tavily 搜索 + DeepSeek 深度分析
        
        Args:
            news_result: Tavily 搜索结果
            symbol: 交易品种
            
        Returns:
            混合分析结果
        """
        logger.info(f"🔄 使用混合分析模式 (Tavily + DeepSeek)")
        
        # 1. Tavily 提供的基础信息
        tavily_analysis = self._analyze_news_traditional(news_result)
        
        # 2. DeepSeek 深度分析最重要的 1-2 条新闻
        top_news = news_result.get('results', [])[:2]
        deepseek_analyses = []
        
        for article in top_news:
            news_text = f"标题: {article.get('title', '')}\n内容: {article.get('content', '')}"
            
            try:
                analysis = self.deepseek_analyzer.analyze_news(
                    news_text=news_text,
                    symbol=symbol,
                    max_tokens=400
                )
                deepseek_analyses.append(analysis)
            except Exception as e:
                logger.warning(f"DeepSeek 分析失败: {e}")
        
        # 3. 合并结果
        hybrid_result = {
            'status': 'success',
            'method': 'hybrid',
            'total_articles': news_result['total_results'],
            'ai_summary': news_result.get('answer', ''),
            'tavily_analysis': tavily_analysis,
            'deepseek_analyses': deepseek_analyses,
            'overall_sentiment': self._aggregate_sentiment(deepseek_analyses) or tavily_analysis.get('sentiment', 'neutral'),
            'key_insights': self._extract_key_insights(deepseek_analyses),
            'articles': tavily_analysis.get('articles', []),
            'metadata': {
                'analyzer': 'hybrid',
                'tavily_articles': tavily_analysis.get('total_articles', 0),
                'deepseek_analyzed': len(deepseek_analyses)
            }
        }
        
        logger.info(f"✅ 混合分析完成")
        
        return hybrid_result
    
    def _analyze_news_traditional(self, news_result: dict) -> dict:
        """
        传统关键词分析方法（回退方案）
        
        Args:
            news_result: Tavily 搜索结果
            
        Returns:
            传统分析结果
        """
        # 分析新闻内容
        analysis = {
            'status': 'success',
            'method': 'traditional',
            'total_articles': news_result['total_results'],
            'ai_summary': news_result.get('answer', ''),
            'key_points': [],
            'sentiment': 'neutral',
            'impact_level': 'low',
            'articles': []
        }
        
        # 提取关键点
        for article in news_result.get('results', [])[:5]:
            analysis['articles'].append({
                'title': article.get('title', ''),
                'url': article.get('url', ''),
                'published_date': article.get('published_date', ''),
                'snippet': article.get('content', '')[:200]
            })
            
            # 简单的情感分析
            content = article.get('content', '').lower()
            if any(kw in content for kw in ['bullish', 'rise', 'gain', 'positive']):
                analysis['key_points'].append({'point': article.get('title', ''), 'sentiment': 'positive'})
            elif any(kw in content for kw in ['bearish', 'fall', 'loss', 'negative']):
                analysis['key_points'].append({'point': article.get('title', ''), 'sentiment': 'negative'})
            else:
                analysis['key_points'].append({'point': article.get('title', ''), 'sentiment': 'neutral'})
        
        # 计算整体情感
        sentiments = [kp['sentiment'] for kp in analysis['key_points']]
        if sentiments.count('positive') > sentiments.count('negative'):
            analysis['sentiment'] = 'bullish'
        elif sentiments.count('negative') > sentiments.count('positive'):
            analysis['sentiment'] = 'bearish'
        else:
            analysis['sentiment'] = 'neutral'
        
        return analysis
    
    def _aggregate_sentiment(self, analyses: list) -> str:
        """
        聚合多个分析结果的情感倾向
        
        Args:
            analyses: 分析结果列表
            
        Returns:
            综合情感 (bullish/bearish/neutral)
        """
        if not analyses:
            return 'neutral'
        
        sentiment_scores = {
            'bullish': 0,
            'bearish': 0,
            'neutral': 0
        }
        
        total_confidence = 0
        
        for analysis in analyses:
            sentiment = analysis.get('sentiment', 'neutral')
            confidence = analysis.get('confidence', 0.5)
            
            sentiment_scores[sentiment] += confidence
            total_confidence += confidence
        
        if total_confidence == 0:
            return 'neutral'
        
        # 返回得分最高的情感
        return max(sentiment_scores, key=sentiment_scores.get)
    
    def _extract_key_insights(self, analyses: list) -> list:
        """
        提取关键洞察
        
        Args:
            analyses: 分析结果列表
            
        Returns:
            关键洞察列表
        """
        insights = []
        
        for analysis in analyses:
            # 提取关键数据点
            key_points = analysis.get('key_data_points', [])
            for point in key_points:
                insight = f"{point.get('metric', '')}: {point.get('value', '')}"
                if insight and insight not in insights:
                    insights.append(insight)
            
            # 提取风险因素
            risks = analysis.get('risk_factors', [])
            for risk in risks[:2]:  # 最多取2个
                if risk and risk not in insights:
                    insights.append(risk)
        
        return insights[:5]  # 去重并限制数量
    
    def _check_economic_events(self, symbol: str) -> dict:
        """
        检查即将到来的经济事件
        
        Args:
            symbol: 交易品种
            
        Returns:
            经济事件信息
        """
        logger.info(f"📅 检查 {symbol} 相关经济事件...")
        
        events_result = self.search_tool.search_economic_events(
            symbol=symbol,
            days_ahead=7
        )
        
        if not events_result['success']:
            return {'error': events_result.get('error'), 'status': 'failed'}
        
        analysis = {
            'status': 'success',
            'upcoming_events': [],
            'high_impact_count': 0,
            'summary': events_result.get('answer', '')
        }
        
        # 提取事件
        for event in events_result.get('results', [])[:5]:
            content = event.get('content', '').lower()
            
            # 简单判断影响程度
            impact = 'low'
            if any(kw in content for kw in ['high impact', 'major', 'critical', 'important']):
                impact = 'high'
                analysis['high_impact_count'] += 1
            elif any(kw in content for kw in ['medium impact', 'moderate']):
                impact = 'medium'
            
            analysis['upcoming_events'].append({
                'title': event.get('title', ''),
                'url': event.get('url', ''),
                'impact': impact,
                'snippet': event.get('content', '')[:200]
            })
        
        logger.info(f"✅ 发现 {len(analysis['upcoming_events'])} 个事件, 其中 {analysis['high_impact_count']} 个高影响")
        
        return analysis
    
    def _analyze_market_sentiment(self, symbol: str) -> dict:
        """
        分析市场情绪
        
        Args:
            symbol: 交易品种
            
        Returns:
            情绪分析结果
        """
        logger.info(f"💭 分析 {symbol} 市场情绪...")
        
        sentiment_result = self.search_tool.get_market_sentiment(symbol)
        
        if not sentiment_result['success']:
            return {'error': sentiment_result.get('error'), 'status': 'failed'}
        
        analysis = {
            'status': 'success',
            'sentiment': sentiment_result.get('sentiment', 'neutral'),
            'sentiment_score': sentiment_result.get('sentiment_score', {}),
            'summary': sentiment_result.get('answer', ''),
            'sources': []
        }
        
        for source in sentiment_result.get('results', [])[:3]:
            analysis['sources'].append({
                'title': source.get('title', ''),
                'url': source.get('url', '')
            })
        
        logger.info(f"✅ 市场情绪: {analysis['sentiment']}")
        
        return analysis
    
    def _combine_all_analysis(self, traditional: dict, news: dict, 
                             events: dict, sentiment: dict) -> dict:
        """
        综合分析所有信息
        
        Args:
            traditional: 传统分析结果
            news: 新闻分析结果
            events: 经济事件信息
            sentiment: 市场情绪
            
        Returns:
            综合评估结果
        """
        assessment = {
            'recommendation': 'hold',
            'confidence': 0.5,
            'reasoning': [],
            'risk_factors': [],
            'opportunities': []
        }
        
        # 基于各部分分析给出建议
        signals = []
        
        # 新闻信号
        if news.get('status') == 'success':
            # ✅ 支持新的分析结构（DeepSeek/混合模式）
            news_sentiment = news.get('overall_sentiment') or news.get('sentiment', 'neutral')
            
            if news_sentiment == 'bullish':
                signals.append(('news', 'bullish', 0.3))
                assessment['opportunities'].append('新闻面偏向积极')
            elif news_sentiment == 'bearish':
                signals.append(('news', 'bearish', 0.3))
                assessment['risk_factors'].append('新闻面偏向消极')
        
        # 事件信号
        if events.get('status') == 'success':
            if events['high_impact_count'] > 0:
                assessment['risk_factors'].append(
                    f"未来7天有 {events['high_impact_count']} 个高影响事件"
                )
        
        # 情绪信号
        if sentiment.get('status') == 'success':
            if sentiment['sentiment'] == 'bullish':
                signals.append(('sentiment', 'bullish', 0.2))
            elif sentiment['sentiment'] == 'bearish':
                signals.append(('sentiment', 'bearish', 0.2))
        
        # 综合判断
        bullish_score = sum(score for _, direction, score in signals if direction == 'bullish')
        bearish_score = sum(score for _, direction, score in signals if direction == 'bearish')
        
        if bullish_score > bearish_score + 0.2:
            assessment['recommendation'] = 'buy'
            assessment['confidence'] = min(0.9, 0.5 + bullish_score)
        elif bearish_score > bullish_score + 0.2:
            assessment['recommendation'] = 'sell'
            assessment['confidence'] = min(0.9, 0.5 + bearish_score)
        else:
            assessment['recommendation'] = 'hold'
            assessment['confidence'] = 0.5
        
        assessment['reasoning'] = [
            f"新闻情感: {news.get('overall_sentiment') or news.get('sentiment', 'unknown')}",
            f"市场情绪: {sentiment.get('sentiment', 'unknown')}",
            f"高影响事件: {events.get('high_impact_count', 0)}个"
        ]
        
        return assessment
    
    def _calculate_confidence(self, result: dict) -> float:
        """
        计算整体置信度
        
        Args:
            result: 完整分析结果
            
        Returns:
            置信度 (0-1)
        """
        confidence = 0.5  # 基础置信度
        
        # 新闻分析增加置信度
        if result['news_analysis'].get('status') == 'success':
            confidence += 0.1
        
        # 事件信息增加置信度
        if result['economic_events'].get('status') == 'success':
            confidence += 0.1
        
        # 情绪分析增加置信度
        if result['market_sentiment'].get('status') == 'success':
            confidence += 0.1
        
        # 数据越多，置信度越高
        total_sources = (
            result['news_analysis'].get('total_articles', 0) +
            len(result['economic_events'].get('upcoming_events', [])) +
            len(result['market_sentiment'].get('sources', []))
        )
        
        if total_sources > 10:
            confidence += 0.1
        
        return min(1.0, confidence)
    
    def _cache_result(self, symbol: str, result: dict):
        """缓存分析结果"""
        self.analysis_cache[symbol] = {
            'result': result,
            'timestamp': datetime.now()
        }
    
    def get_cached_result(self, symbol: str) -> dict:
        """
        获取缓存的分析结果
        
        Args:
            symbol: 交易品种
            
        Returns:
            缓存的结果，如果不存在或过期则返回 None
        """
        if symbol not in self.analysis_cache:
            return None
        
        cached = self.analysis_cache[symbol]
        age = datetime.now() - cached['timestamp']
        
        if age < timedelta(hours=self.cache_duration_hours):
            logger.debug(f"✅ 使用缓存结果: {symbol}")
            return cached['result']
        else:
            logger.debug(f"⚠️  缓存已过期: {symbol}")
            return None
    
    def clear_cache(self):
        """清除所有缓存"""
        self.analysis_cache.clear()
        logger.info("🗑️  已清除分析缓存")
    
    def get_status(self) -> dict:
        """获取智能体状态"""
        deepseek_stats = self.deepseek_analyzer.get_statistics() if self.deepseek_analyzer else {}
        
        return {
            'name': self.name,
            'status': 'active',
            'tavily_configured': self.search_tool is not None,
            'deepseek_configured': self.deepseek_analyzer is not None and self.deepseek_analyzer.enabled,
            'analysis_strategy': self.analysis_strategy,
            'cache_size': len(self.analysis_cache),
            'deepseek_statistics': deepseek_stats,
            'capabilities': [
                'traditional_analysis',
                'news_monitoring',
                'economic_events_tracking',
                'market_sentiment_analysis',
                'comprehensive_assessment',
                'deepseek_deep_analysis' if self.deepseek_analyzer and self.deepseek_analyzer.enabled else None
            ]
        }
    
    def set_analysis_strategy(self, strategy: str):
        """
        设置分析策略
        
        Args:
            strategy: 'auto' / 'deepseek' / 'tavily' / 'hybrid'
        """
        valid_strategies = ['auto', 'deepseek', 'tavily', 'hybrid']
        
        if strategy not in valid_strategies:
            logger.warning(f"⚠️  无效的分析策略: {strategy}，使用默认 'auto'")
            strategy = 'auto'
        
        self.analysis_strategy = strategy
        logger.info(f"🎯 分析策略已设置为: {strategy}")


# ============================================
# 测试代码
# ============================================

if __name__ == '__main__':
    import sys
    import os
    # 添加项目根目录到路径
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, project_root)
    
    print("="*80)
    print("🧪 EnhancedFundamentalAgent 测试 (Tavily + DeepSeek 双引擎)")
    print("="*80)
    
    agent = EnhancedFundamentalAgent()
    
    # 显示配置状态
    print(f"\n📊 配置状态:")
    print(f"   Tavily: {'✅ 已配置' if agent.search_tool else '❌ 未配置'}")
    print(f"   DeepSeek: {'✅ 已配置' if agent.deepseek_analyzer and agent.deepseek_analyzer.enabled else '❌ 未配置'}")
    print(f"   分析策略: {agent.analysis_strategy}")
    
    if not agent.search_tool and not (agent.deepseek_analyzer and agent.deepseek_analyzer.enabled):
        print("\n⚠️  Tavily 和 DeepSeek 都未配置，跳过测试")
        print("   请设置 TAVILY_API_KEY 或 DEEPSEEK_API_KEY 环境变量")
        exit(0)
    
    # 测试分析
    print("\n📊 测试 XAUUSD 增强基本面分析...")
    result = agent.analyze_with_news("XAUUSD")
    
    print(f"\n✅ 分析完成")
    print(f"   置信度: {result['confidence']:.2f}")
    print(f"   建议: {result['overall_assessment']['recommendation']}")
    
    # 显示新闻分析详情
    news_analysis = result.get('news_analysis', {})
    if news_analysis:
        method = news_analysis.get('method', 'unknown')
        print(f"\n📰 新闻分析:")
        print(f"   分析方法: {method}")
        print(f"   文章总数: {news_analysis.get('total_articles', 0)}")
        print(f"   整体情感: {news_analysis.get('overall_sentiment', 'N/A')}")
        
        if method == 'deepseek' or method == 'hybrid':
            insights = news_analysis.get('key_insights', [])
            print(f"   关键洞察: {len(insights)} 条")
            for i, insight in enumerate(insights[:3], 1):
                print(f"      {i}. {insight}")
            
            # 显示 DeepSeek 统计
            metadata = news_analysis.get('metadata', {})
            stats = metadata.get('statistics', {})
            if stats:
                print(f"\n🤖 DeepSeek 统计:")
                print(f"   总请求数: {stats.get('total_requests', 0)}")
                print(f"   总 Tokens: {stats.get('total_tokens', 0)}")
                print(f"   总成本: ¥{stats.get('total_cost_yuan', 0):.4f}")
    
    print(f"\n   upcoming 事件数: {len(result['economic_events'].get('upcoming_events', []))}")
    print(f"   市场情绪: {result['market_sentiment'].get('sentiment', 'unknown')}")
    
    print("\n" + "="*80)
