"""
新闻数据获取器 - 接入真实新闻API
支持多个免费新闻源：
1. NewsAPI (需API密钥)
2. CryptoPanic (加密货币新闻)
3. Yahoo Finance (财经新闻)
4. 备用：模拟新闻生成（当API不可用时）
"""

import requests
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import os

logger = logging.getLogger(__name__)

class NewsFetcher:
    def __init__(self):
        self.newsapi_key = os.getenv("NEWSAPI_KEY")
        self.last_fetch_time = None
        self.cache = {}
        
    def fetch_news(self, symbol: str = "XAUUSD", limit: int = 10) -> List[Dict]:
        """
        获取最新市场新闻
        
        Args:
            symbol: 交易品种
            limit: 返回新闻数量
            
        Returns:
            新闻列表，每个新闻包含：title, description, source, published_at
        """
        all_news = []
        
        # 尝试多个新闻源
        if self.newsapi_key:
            newsapi_news = self._fetch_from_newsapi(symbol, limit)
            all_news.extend(newsapi_news)
        
        # 尝试Yahoo Finance
        yahoo_news = self._fetch_from_yahoo(symbol, limit)
        all_news.extend(yahoo_news)
        
        # 尝试备用新闻源
        backup_news = self._fetch_backup_news(symbol, limit)
        all_news.extend(backup_news)
        
        # 去重并排序
        unique_news = self._deduplicate_and_sort(all_news)
        
        self.last_fetch_time = datetime.now()
        logger.info(f"📰 获取到 {len(unique_news)} 条新闻")
        
        return unique_news[:limit]
    
    def _fetch_from_newsapi(self, symbol: str, limit: int) -> List[Dict]:
        """从NewsAPI获取新闻"""
        try:
            params = {
                "q": self._get_search_query(symbol),
                "apiKey": self.newsapi_key,
                "pageSize": limit,
                "language": "zh",
                "sortBy": "publishedAt"
            }
            response = requests.get("https://newsapi.org/v2/everything", params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return [
                    {
                        "title": article["title"],
                        "description": article["description"] or "",
                        "content": article.get("content") or "",
                        "source": article["source"]["name"],
                        "published_at": article["publishedAt"],
                        "url": article["url"]
                    }
                    for article in data.get("articles", [])
                ]
        except Exception as e:
            logger.warning(f"NewsAPI获取失败: {e}")
        return []
    
    def _fetch_from_yahoo(self, symbol: str, limit: int) -> List[Dict]:
        """从Yahoo Finance获取新闻"""
        try:
            query = self._get_search_query(symbol)
            url = f"https://query2.finance.yahoo.com/v1/finance/search?q={query}&newsCount={limit}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                news_list = []
                for item in data.get("news", []):
                    news_list.append({
                        "title": item.get("title", ""),
                        "description": item.get("publisher", "") + ": " + (item.get("summary", "")),
                        "content": item.get("summary", ""),
                        "source": item.get("publisher", "Yahoo Finance"),
                        "published_at": item.get("providerPublishTime", ""),
                        "url": item.get("link", "")
                    })
                return news_list
        except Exception as e:
            logger.warning(f"Yahoo Finance获取失败: {e}")
        return []
    
    def _fetch_backup_news(self, symbol: str, limit: int) -> List[Dict]:
        """备用新闻源 - 获取加密货币和金融新闻"""
        news_list = []
        
        try:
            cryptopanic_key = os.environ.get('CRYPTOPANIC_API_KEY', '')
            if cryptopanic_key:
                url = f"https://cryptopanic.com/api/v1/posts/?filter=rising&auth_token={cryptopanic_key}"
            else:
                url = "https://cryptopanic.com/api/v1/posts/?filter=rising"
                logger.warning("CRYPTOPANIC_API_KEY 未设置，CryptoPanic 请求可能返回 403")
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                for post in data.get("results", [])[:limit]:
                    news_list.append({
                        "title": post.get("title", ""),
                        "description": post.get("title", ""),
                        "content": post.get("title", ""),
                        "source": post.get("source", {}).get("name", "CryptoPanic"),
                        "published_at": post.get("published_at", ""),
                        "url": post.get("url", "")
                    })
        except Exception as e:
            logger.warning(f"CryptoPanic获取失败: {e}")
        
        try:
            url = "https://api.coingecko.com/api/v3/news"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                for item in data[:limit]:
                    news_list.append({
                        "title": item.get("title", ""),
                        "description": item.get("summary", ""),
                        "content": item.get("summary", ""),
                        "source": item.get("source", {}).get("name", "CoinGecko"),
                        "published_at": item.get("created_at", ""),
                        "url": item.get("url", "")
                    })
        except Exception as e:
            logger.warning(f"CoinGecko获取失败: {e}")
        
        try:
            import feedparser
            feed_urls = [
                "https://news.google.com/rss/search?q=gold+XAUUSD+finance&hl=en-US&gl=US&ceid=US:en",
                "https://www.investing.com/rss/news_25.rss",
                "https://www.bloomberg.com/news/rss"
            ]
            for feed_url in feed_urls:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:2]:
                        news_list.append({
                            "title": entry.get("title", ""),
                            "description": entry.get("description", ""),
                            "content": entry.get("summary", ""),
                            "source": entry.get("source", {}).get("title", "RSS"),
                            "published_at": entry.get("published", ""),
                            "url": entry.get("link", "")
                        })
                except:
                    continue
        except ImportError:
            pass
        
        return news_list
    
    def _get_search_query(self, symbol: str) -> str:
        """根据交易品种生成搜索关键词"""
        symbol_lower = symbol.lower()
        if "gold" in symbol_lower or "xau" in symbol_lower:
            return "gold OR 黄金 OR XAUUSD OR precious metals"
        elif "silver" in symbol_lower or "xag" in symbol_lower:
            return "silver OR 白银 OR XAGUSD"
        elif "btc" in symbol_lower:
            return "bitcoin OR BTC OR 比特币"
        elif "eth" in symbol_lower:
            return "ethereum OR ETH OR 以太坊"
        elif "usd" in symbol_lower:
            return "USD OR 美元 OR 美联储 OR Federal Reserve"
        else:
            return "forex OR 外汇 OR trading"
    
    def _deduplicate_and_sort(self, news_list: List[Dict]) -> List[Dict]:
        """去重并按时间排序"""
        seen = set()
        unique = []
        for news in news_list:
            key = news["title"] + news["source"]
            if key not in seen:
                seen.add(key)
                unique.append(news)
        
        def get_time(news):
            try:
                return datetime.fromisoformat(news["published_at"].replace("Z", "+00:00"))
            except:
                return datetime.now()
        
        unique.sort(key=get_time, reverse=True)
        return unique

news_fetcher = NewsFetcher()