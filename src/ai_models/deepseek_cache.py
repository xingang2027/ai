"""
DeepSeek API 缓存层

功能：
- 减少重复 API 调用
- 降低响应延迟
- 节省 API 成本
"""

import hashlib
import json
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from loguru import logger


class DeepSeekCache:
    """
    DeepSeek API 缓存管理器
    
    使用内存缓存（LRU）存储分析结果
    相同内容的新闻不会重复调用 API
    """
    
    def __init__(self, max_size: int = 100, ttl_seconds: int = 3600):
        """
        初始化缓存
        
        Args:
            max_size: 最大缓存条目数
            ttl_seconds: 缓存有效期（秒），默认1小时
        """
        self.max_size = max_size
        self.ttl = timedelta(seconds=ttl_seconds)
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.access_order: list = []  # 记录访问顺序用于 LRU
        
        # 统计信息
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        
        logger.info(f"✅ DeepSeek 缓存已初始化 (max_size={max_size}, TTL={ttl_seconds}s)")
    
    def _generate_key(self, text: str, symbol: str = "") -> str:
        """
        生成缓存键
        
        Args:
            text: 新闻文本
            symbol: 交易品种
            
        Returns:
            MD5 哈希键
        """
        content = f"{symbol}:{text}"
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def get(self, text: str, symbol: str = "") -> Optional[Dict]:
        """
        从缓存获取结果
        
        Args:
            text: 新闻文本
            symbol: 交易品种
            
        Returns:
            缓存的分析结果，如果不存在或过期则返回 None
        """
        key = self._generate_key(text, symbol)
        
        if key not in self.cache:
            self.misses += 1
            return None
        
        cached_item = self.cache[key]
        
        # 检查是否过期
        if datetime.now() - cached_item['timestamp'] > self.ttl:
            # 过期，删除
            del self.cache[key]
            if key in self.access_order:
                self.access_order.remove(key)
            self.misses += 1
            logger.debug(f"🗑️  缓存过期: {key[:8]}...")
            return None
        
        # 命中，更新访问顺序
        self.hits += 1
        if key in self.access_order:
            self.access_order.remove(key)
        self.access_order.append(key)
        
        logger.debug(f"✅ 缓存命中: {key[:8]}... (剩余TTL: {(cached_item['timestamp'] + self.ttl - datetime.now()).seconds}s)")
        
        return cached_item['data']
    
    def set(self, text: str, symbol: str, data: Dict):
        """
        存入缓存
        
        Args:
            text: 新闻文本
            symbol: 交易品种
            data: 分析结果
        """
        key = self._generate_key(text, symbol)
        
        # 如果缓存已满，移除最久未使用的
        if len(self.cache) >= self.max_size and key not in self.cache:
            self._evict_lru()
        
        # 存入新数据
        self.cache[key] = {
            'data': data,
            'timestamp': datetime.now(),
            'size': len(json.dumps(data))
        }
        
        # 更新访问顺序
        if key in self.access_order:
            self.access_order.remove(key)
        self.access_order.append(key)
        
        logger.debug(f"💾 缓存存入: {key[:8]}... (当前大小: {len(self.cache)}/{self.max_size})")
    
    def _evict_lru(self):
        """移除最久未使用的缓存项"""
        if self.access_order:
            oldest_key = self.access_order.pop(0)
            if oldest_key in self.cache:
                del self.cache[oldest_key]
                self.evictions += 1
                logger.debug(f"🗑️  LRU 淘汰: {oldest_key[:8]}...")
    
    def clear(self):
        """清空缓存"""
        self.cache.clear()
        self.access_order.clear()
        logger.info("🗑️  缓存已清空")
    
    def get_stats(self) -> Dict:
        """
        获取缓存统计信息
        
        Returns:
            统计字典
        """
        total_requests = self.hits + self.misses
        hit_rate = (self.hits / total_requests * 100) if total_requests > 0 else 0
        
        # 计算缓存总大小
        total_size = sum(item['size'] for item in self.cache.values())
        
        return {
            'enabled': True,
            'max_size': self.max_size,
            'current_size': len(self.cache),
            'ttl_seconds': self.ttl.total_seconds(),
            'hits': self.hits,
            'misses': self.misses,
            'total_requests': total_requests,  # 新增
            'evictions': self.evictions,
            'hit_rate_percent': round(hit_rate, 2),
            'total_cache_size_bytes': total_size,
            'total_cache_size_kb': round(total_size / 1024, 2)
        }
    
    def cleanup_expired(self):
        """清理所有过期的缓存项"""
        now = datetime.now()
        expired_keys = [
            key for key, item in self.cache.items()
            if now - item['timestamp'] > self.ttl
        ]
        
        for key in expired_keys:
            del self.cache[key]
            if key in self.access_order:
                self.access_order.remove(key)
        
        if expired_keys:
            logger.info(f"🧹 清理了 {len(expired_keys)} 个过期缓存项")


# 全局缓存实例（单例）
_global_cache = None


def get_cache(max_size: int = 100, ttl_seconds: int = 3600) -> DeepSeekCache:
    """
    获取全局缓存实例（单例模式）
    
    Args:
        max_size: 最大缓存条目数
        ttl_seconds: 缓存有效期
        
    Returns:
        DeepSeekCache 实例
    """
    global _global_cache
    if _global_cache is None:
        _global_cache = DeepSeekCache(max_size=max_size, ttl_seconds=ttl_seconds)
    return _global_cache


def reset_cache():
    """重置全局缓存（用于测试）"""
    global _global_cache
    if _global_cache:
        _global_cache.clear()
    _global_cache = None
