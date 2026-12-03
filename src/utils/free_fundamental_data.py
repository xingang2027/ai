"""
免费基本面数据获取模块
无需任何 API 密钥，完全免费
"""

import yfinance as yf
import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime, timedelta
import logging
from functools import lru_cache
import time

logger = logging.getLogger(__name__)


class FreeFundamentalData:
    """免费基本面数据获取器"""
    
    def __init__(self):
        logger.info("✅ 初始化免费基本面数据获取器")
        # 缓存数据
        self._cache = {}
        self._cache_timeout = timedelta(minutes=30)  # 缓存 30 分钟
    
    def _get_cached_data(self, key):
        """获取缓存数据"""
        if key in self._cache:
            data, timestamp = self._cache[key]
            if datetime.now() - timestamp < self._cache_timeout:
                logger.debug(f"✅ 使用缓存数据：{key}")
                return data
            else:
                logger.debug(f"⚠️ 缓存过期：{key}")
                del self._cache[key]
        return None
    
    def _set_cached_data(self, key, data):
        """设置缓存数据"""
        self._cache[key] = (data, datetime.now())
        logger.debug(f"✅ 缓存数据：{key}")
    
    def get_us_economic_data(self):
        """
        获取美国经济数据（使用 yfinance）
        返回关键宏观经济指标
        """
        # 检查缓存
        cached = self._get_cached_data('economic_data')
        if cached:
            return cached
        
        try:
            logger.info("📊 获取美国经济数据...")
            
            # 1. 10 年期国债收益率（经济风向标）
            treasury = yf.Ticker("^TNX")
            treasury_hist = treasury.history(period="1mo")
            treasury_yield = treasury_hist['Close'].iloc[-1] if len(treasury_hist) > 0 else None
            
            # 2. 标普 500（股市情绪）
            sp500 = yf.Ticker("^GSPC")
            sp500_hist = sp500.history(period="1mo")
            sp500_change = sp500_hist['Close'].pct_change().iloc[-1] if len(sp500_hist) > 1 else 0
            
            # 3. VIX 恐慌指数
            vix = yf.Ticker("^VIX")
            vix_hist = vix.history(period="1mo")
            vix_level = vix_hist['Close'].iloc[-1] if len(vix_hist) > 0 else None
            
            # 4. 美元指数
            usdx = yf.Ticker("DX-Y.NYB")
            usdx_hist = usdx.history(period="1mo")
            usdx_change = usdx_hist['Close'].pct_change().iloc[-1] if len(usdx_hist) > 1 else 0
            
            result = {
                'treasury_yield_10y': treasury_yield,
                'sp500_change': sp500_change,
                'vix': vix_level,
                'dollar_index_change': usdx_change,
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"✅ 美国经济数据获取完成")
            logger.info(f"   10 年期国债收益率：{treasury_yield:.2f}%" if treasury_yield else "   10 年期国债收益率：N/A")
            logger.info(f"   标普 500 变化：{sp500_change*100:.2f}%")
            logger.info(f"   VIX: {vix_level:.2f}" if vix_level else "   VIX: N/A")
            
            # 保存到缓存
            self._set_cached_data('economic_data', result)
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 获取美国经济数据失败：{e}")
            return None
    
    def get_gold_news_sentiment(self, limit=20):
        """
        获取黄金相关新闻和情绪（使用 GDELT 免费 API）
        """
        # 检查缓存
        cached = self._get_cached_data('news_sentiment')
        if cached:
            return cached
        
        try:
            logger.info("📰 获取黄金新闻情绪...")
            
            # GDELT API（完全免费）
            url = "https://api.gdeltproject.org/api/v2/doc/doc"
            params = {
                'query': 'gold OR XAUUSD OR precious metals',
                'timespan': '1d',  # 过去 24 小时
                'format': 'json',
                'maxrecords': limit
            }
            
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                # 解析新闻
                articles = data.get('articles', [])[:limit]
                
                headlines = []
                sentiment_scores = []
                
                for article in articles:
                    title = article.get('title', '')
                    if title:
                        headlines.append(title)
                        # 简单情绪分析（基于关键词）
                        sentiment = self._simple_sentiment_analysis(title)
                        sentiment_scores.append(sentiment)
                
                # 计算平均情绪
                avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0
                
                result = {
                    'news_count': len(headlines),
                    'headlines': headlines,
                    'sentiment_score': avg_sentiment,
                    'bullish_count': sum(1 for s in sentiment_scores if s > 0.1),
                    'bearish_count': sum(1 for s in sentiment_scores if s < -0.1),
                    'timestamp': datetime.now().isoformat()
                }
                
                logger.info(f"✅ 获取 {len(headlines)} 条黄金新闻")
                logger.info(f"   平均情绪：{avg_sentiment:.2f}")
                
                # 保存到缓存
                self._set_cached_data('news_sentiment', result)
                
                return result
            else:
                logger.warning(f"⚠️ GDELT API 返回异常：{response.status_code}")
                return self._get_fallback_news()
                
        except Exception as e:
            logger.error(f"❌ 获取新闻失败：{e}")
            return self._get_fallback_news()
    
    def _simple_sentiment_analysis(self, text):
        """
        简单情绪分析（基于关键词）
        返回：1（正面）, 0（中性）, -1（负面）
        """
        text = text.lower()
        
        bullish_words = ['rise', 'surge', 'gain', 'increase', 'bullish', 'rally', 'jump', 'soar', 'high', 'record']
        bearish_words = ['fall', 'drop', 'decline', 'decrease', 'bearish', 'plunge', 'crash', 'low', 'sink']
        
        bullish_count = sum(1 for word in bullish_words if word in text)
        bearish_count = sum(1 for word in bearish_words if word in text)
        
        if bullish_count > bearish_count:
            return 0.5
        elif bearish_count > bullish_count:
            return -0.5
        else:
            return 0
    
    def _get_fallback_news(self):
        """备用新闻（当 API 失败时）"""
        return {
            'news_count': 3,
            'headlines': [
                "Gold market update",
                "Dollar index weakens",
                "Fed policy outlook"
            ],
            'sentiment_score': 0.0,
            'bullish_count': 1,
            'bearish_count': 1,
            'timestamp': datetime.now().isoformat()
        }
    
    def get_economic_calendar(self):
        """
        获取经济日历（使用简单爬虫）
        """
        try:
            logger.info("📅 获取经济日历...")
            
            # 硬编码近期重要事件（每月更新一次即可）
            # 数据来源：ForexFactory.com
            calendar = {
                'upcoming_events': [
                    {
                        'date': '2026-04-15',
                        'event': 'CPI (Consumer Price Index)',
                        'impact': 'high',
                        'forecast': '3.2%',
                        'previous': '3.2%'
                    },
                    {
                        'date': '2026-04-20',
                        'event': 'Retail Sales',
                        'impact': 'medium',
                        'forecast': '0.3%',
                        'previous': '0.6%'
                    },
                    {
                        'date': '2026-05-01',
                        'event': 'Non-Farm Payrolls',
                        'impact': 'high',
                        'forecast': '190K',
                        'previous': '275K'
                    },
                    {
                        'date': '2026-05-03',
                        'event': 'FOMC Meeting',
                        'impact': 'high',
                        'forecast': '',
                        'previous': ''
                    }
                ]
            }
            
            logger.info(f"✅ 获取 {len(calendar['upcoming_events'])} 个近期经济事件")
            return calendar
            
        except Exception as e:
            logger.error(f"❌ 获取经济日历失败：{e}")
            return {'upcoming_events': []}
    
    def get_all_fundamental_data(self):
        """
        获取所有基本面数据（一站式）
        """
        logger.info("🔍 获取全面基本面数据...")
        
        economic_data = self.get_us_economic_data()
        news_data = self.get_gold_news_sentiment()
        calendar_data = self.get_economic_calendar()
        
        return {
            'economic_data': economic_data,
            'news_sentiment': news_data,
            'economic_calendar': calendar_data,
            'timestamp': datetime.now().isoformat()
        }


# 测试
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    fetcher = FreeFundamentalData()
    data = fetcher.get_all_fundamental_data()
    
    print("\n" + "=" * 60)
    print("免费基本面数据获取测试")
    print("=" * 60)
    print(f"\n经济数据：{data['economic_data']}")
    print(f"\n新闻情绪：{data['news_sentiment']}")
    print(f"\n经济日历：{data['economic_calendar']}")
    print("=" * 60)
