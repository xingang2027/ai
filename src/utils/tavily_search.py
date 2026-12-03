"""
Tavily 搜索工具类

提供网络搜索能力，用于增强交易系统的情报收集
"""

import os
import time
from typing import Dict, List, Optional
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = PROJECT_ROOT / "data" / "tavily_cache"


class TavilySearchTool:
    """Tavily 网络搜索工具"""
    
    def __init__(self, api_key: Optional[str] = None, max_results: int = 5):
        """
        初始化搜索工具
        
        Args:
            api_key: Tavily API Key，如果不提供则从环境变量读取
            max_results: 最大返回结果数
        """
        self.api_key = api_key or os.getenv('TAVILY_API_KEY')
        self.max_results = max_results
        self.client = None
        
        if not self.api_key:
            logger.warning("⚠️  Tavily API Key 未配置，搜索功能将不可用")
            logger.warning("   请设置环境变量 TAVILY_API_KEY 或在初始化时传入")
            return
        
        try:
            from tavily import TavilyClient
            self.client = TavilyClient(api_key=self.api_key)
            logger.info(f"✅ Tavily 搜索工具初始化成功 (max_results={max_results})")
        except ImportError:
            logger.error("❌ tavily-python 未安装，请运行: pip install tavily-python")
        except Exception as e:
            logger.error(f"❌ Tavily 客户端初始化失败: {e}")
    
    def search(self, 
               query: str, 
               max_results: Optional[int] = None,
               search_depth: str = "advanced",
               include_domains: List[str] = None,
               exclude_domains: List[str] = None) -> Dict:
        """
        执行通用搜索
        
        Args:
            query: 搜索查询
            max_results: 最大结果数（覆盖默认值）
            search_depth: 搜索深度 ("basic" 或 "advanced")
            include_domains: 只包含的域名列表
            exclude_domains: 排除的域名列表
            
        Returns:
            搜索结果字典
        """
        if not self.client:
            return {
                'success': False,
                'error': 'Tavily 客户端未初始化'
            }
        
        try:
            params = {
                'query': query,
                'max_results': max_results or self.max_results,
                'search_depth': search_depth,
                'include_answer': True,
                'include_raw_content': False
            }
            
            if include_domains:
                params['include_domains'] = include_domains
            
            if exclude_domains:
                params['exclude_domains'] = exclude_domains
            
            response = self.client.search(**params)
            
            return {
                'success': True,
                'query': query,
                'results': response.get('results', []),
                'answer': response.get('answer', ''),
                'response_time': response.get('response_time', 0),
                'total_results': len(response.get('results', []))
            }
            
        except Exception as e:
            logger.error(f"❌ Tavily 搜索失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'query': query
            }
    
    def search_news(self, 
                    topic: str, 
                    symbol: Optional[str] = None,
                    days_back: int = 7) -> Dict:
        """
        搜索新闻和市场动态
        
        Args:
            topic: 新闻主题
            symbol: 交易品种（可选）
            days_back: 搜索最近几天的新闻
            
        Returns:
            新闻搜索结果
        """
        query_parts = [topic]
        
        if symbol:
            query_parts.insert(0, symbol)
        
        query_parts.append("news")
        query_parts.append(f"last {days_back} days")
        
        query = " ".join(query_parts)
        
        # 优先搜索权威财经媒体
        include_domains = [
            'reuters.com',
            'bloomberg.com',
            'cnbc.com',
            'marketwatch.com',
            'investing.com',
            'forexfactory.com',
            'dailyfx.com'
        ]
        
        return self.search(
            query=query,
            include_domains=include_domains,
            search_depth="advanced"
        )
    
    def search_research(self, 
                       strategy_name: str,
                       market_condition: Optional[str] = None) -> Dict:
        """
        搜索交易策略研究
        
        Args:
            strategy_name: 策略名称
            market_condition: 市场条件（可选）
            
        Returns:
            研究结果
        """
        query_parts = [
            strategy_name,
            "trading strategy",
            "optimization",
            "best practices",
            "2024..2026"  # 最近的研究
        ]
        
        if market_condition:
            query_parts.append(market_condition)
        
        query = " ".join(query_parts)
        
        return self.search(
            query=query,
            search_depth="advanced",
            max_results=10  # 研究需要更多结果
        )
    
    def get_market_sentiment(self, symbol: str) -> Dict:
        """
        获取市场情绪分析
        
        Args:
            symbol: 交易品种
            
        Returns:
            情绪分析结果
        """
        query = f"{symbol} market sentiment analysis outlook forecast"
        
        result = self.search(
            query=query,
            max_results=7,
            search_depth="advanced"
        )
        
        if result['success']:
            # 简单的情绪判断（可以进一步优化）
            answer = result.get('answer', '').lower()
            
            bullish_keywords = ['bullish', 'upward', 'gain', 'rise', 'positive', 'buy']
            bearish_keywords = ['bearish', 'downward', 'loss', 'fall', 'negative', 'sell']
            
            bullish_count = sum(1 for kw in bullish_keywords if kw in answer)
            bearish_count = sum(1 for kw in bearish_keywords if kw in answer)
            
            if bullish_count > bearish_count:
                sentiment = 'bullish'
            elif bearish_count > bullish_count:
                sentiment = 'bearish'
            else:
                sentiment = 'neutral'
            
            result['sentiment'] = sentiment
            result['sentiment_score'] = {
                'bullish': bullish_count,
                'bearish': bearish_count
            }
        
        return result
    
    def search_economic_events(self, 
                               symbol: str,
                               days_ahead: int = 7) -> Dict:
        """
        搜索即将到来的经济事件
        
        Args:
            symbol: 交易品种
            days_ahead: 未来几天的事件
            
        Returns:
            经济事件列表
        """
        # 根据品种确定相关货币/国家
        currency_map = {
            'XAUUSD': 'USD gold federal reserve',
            'EURUSD': 'EUR USD ECB federal reserve',
            'GBPUSD': 'GBP USD BOE federal reserve',
            'USDJPY': 'USD JPY federal reserve BOJ'
        }
        
        related = currency_map.get(symbol.upper(), symbol)
        
        query = f"{related} economic calendar events next {days_ahead} days"
        
        return self.search(
            query=query,
            include_domains=['forexfactory.com', 'investing.com', 'dailyfx.com'],
            max_results=10
        )
    
    @staticmethod
    def _clean_expired_cache(max_age_hours=24):
        """清理过期缓存"""
        cache_dir = CACHE_DIR
        if not cache_dir.exists():
            return
        now = time.time()
        expired = 0
        for f in cache_dir.glob('*.json'):
            if now - f.stat().st_mtime > max_age_hours * 3600:
                f.unlink()
                expired += 1
        if expired > 0:
            logger.debug(f"清理了 {expired} 个过期缓存文件")

    def cache_search(self, 
                     query: str, 
                     cache_duration_hours: int = 24) -> Dict:
        """
        带缓存的搜索（避免重复搜索相同内容）
        
        Args:
            query: 搜索查询
            cache_duration_hours: 缓存时长（小时）
            
        Returns:
            搜索结果
        """
        import hashlib
        import json
        from datetime import datetime, timedelta
        
        # 清理过期缓存
        self._clean_expired_cache()
        
        # 生成缓存键
        cache_key = hashlib.md5(query.encode()).hexdigest()
        cache_file = str(CACHE_DIR / f"{cache_key}.json")
        
        # 检查缓存
        if os.path.exists(cache_file):
            with open(cache_file, 'r', encoding='utf-8') as f:
                cached_data = json.load(f)
            
            cache_time = datetime.fromisoformat(cached_data['cached_at'])
            if datetime.now() - cache_time < timedelta(hours=cache_duration_hours):
                logger.debug(f"✅ 使用缓存结果: {query[:50]}...")
                cached_data['from_cache'] = True
                return cached_data
        
        # 执行搜索
        result = self.search(query)
        
        if result['success']:
            # 保存缓存
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            result['cached_at'] = datetime.now().isoformat()
            result['from_cache'] = False
            
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"💾 缓存搜索结果: {query[:50]}...")
        
        return result
    
    def clear_cache(self) -> int:
        """
        清除所有缓存
        
        Returns:
            清除的文件数
        """
        if not CACHE_DIR.exists():
            return 0
        
        files = list(CACHE_DIR.iterdir())
        for f in files:
            f.unlink()
        
        logger.info(f"🗑️  已清除 {len(files)} 个缓存文件")
        return len(files)


# ============================================
# 使用示例
# ============================================

if __name__ == '__main__':
    # 测试搜索工具
    print("="*80)
    print("🧪 Tavily 搜索工具测试")
    print("="*80)
    
    # 注意：需要设置 TAVILY_API_KEY 环境变量
    tool = TavilySearchTool()
    
    if not tool.client:
        print("\n⚠️  请先设置 TAVILY_API_KEY 环境变量")
        print("   或者在代码中直接传入 API Key")
        exit(1)
    
    # 测试1: 搜索黄金新闻
    print("\n📰 测试1: 搜索黄金最新新闻")
    result = tool.search_news(topic="gold price", symbol="XAUUSD", days_back=3)
    
    if result['success']:
        print(f"✅ 找到 {result['total_results']} 条结果")
        print(f"💡 AI摘要: {result['answer'][:200]}...")
        
        for i, item in enumerate(result['results'][:3], 1):
            print(f"\n   {i}. {item.get('title', 'N/A')}")
            print(f"      {item.get('url', 'N/A')}")
    else:
        print(f"❌ 搜索失败: {result['error']}")
    
    # 测试2: 市场情绪
    print("\n\n📊 测试2: XAUUSD 市场情绪")
    sentiment_result = tool.get_market_sentiment("XAUUSD")
    
    if sentiment_result['success']:
        print(f"✅ 情绪: {sentiment_result.get('sentiment', 'unknown').upper()}")
        print(f"   看多指标: {sentiment_result['sentiment_score']['bullish']}")
        print(f"   看空指标: {sentiment_result['sentiment_score']['bearish']}")
    
    # 测试3: 策略研究
    print("\n\n🔬 测试3: 趋势跟踪策略研究")
    research = tool.search_research("trend following", "volatile market")
    
    if research['success']:
        print(f"✅ 找到 {research['total_results']} 篇研究")
        print(f"💡 摘要: {research['answer'][:200]}...")
    
    print("\n" + "="*80)
    print("✅ 测试完成")
    print("="*80)
