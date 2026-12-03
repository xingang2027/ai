"""
简单消息总线
用于 Agent 间的通信（内存版本，不使用 Redis）
"""

import queue
import threading
import concurrent.futures
from typing import Dict, List, Callable, Any, Optional
from datetime import datetime
import logging

# 日志兼容处理
try:
    from loguru import logger
except ImportError:
    import logging as base_logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)


class Message:
    """消息类"""
    
    def __init__(self, topic: str, data: Any, sender: str = "system"):
        self.topic = topic
        self.data = data
        self.sender = sender
        self.timestamp = datetime.now()
    
    def __str__(self) -> str:
        return f"Message(topic={self.topic}, sender={self.sender}, time={self.timestamp})"


class MessageBus:
    """
    内存消息总线
    提供发布/订阅模式
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._subscribers: Dict[str, List[Callable]] = {}
        self._queues: Dict[str, queue.Queue] = {}
        self._lock = threading.Lock()
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=10)
        
        logger.info("📬 MessageBus 初始化完成（单例模式）")
        self._initialized = True
    
    def subscribe(self, topic: str, callback: Callable[[Message], None]):
        """
        订阅主题
        
        Args:
            topic: 主题名称
            callback: 回调函数 message -> None
        """
        with self._lock:
            if topic not in self._subscribers:
                self._subscribers[topic] = []
                self._queues[topic] = queue.Queue()
            
            self._subscribers[topic].append(callback)
            logger.debug(f"订阅主题：{topic}")
    
    def unsubscribe(self, topic: str, callback: Callable):
        """取消订阅"""
        with self._lock:
            if topic in self._subscribers and callback in self._subscribers[topic]:
                self._subscribers[topic].remove(callback)
                logger.debug(f"取消订阅：{topic}")
    
    def publish(self, topic: str, data: Any, sender: str = "system"):
        """
        发布消息
        
        Args:
            topic: 主题名称
            data: 消息数据
            sender: 发送者
        """
        message = Message(topic, data, sender)
        
        with self._lock:
            if topic in self._subscribers:
                # 异步通知所有订阅者
                for callback in self._subscribers[topic]:
                    try:
                        self._executor.submit(callback, message)
                    except Exception as e:
                        logger.error(f"消息回调失败：{e}")
                
                # 放入队列
                self._queues[topic].put(message)
        
        logger.debug(f"发布消息：{topic} from {sender}")
    
    def get_message(self, topic: str, timeout: float = 0.1) -> Message:
        """
        从队列获取消息（非阻塞）
        
        Args:
            topic: 主题名称
            timeout: 超时时间
        
        Returns:
            Message 或 None
        """
        try:
            if topic in self._queues:
                return self._queues[topic].get(timeout=timeout)
        except queue.Empty:
            pass
        return None
    
    def broadcast(self, data: Any, sender: str = "system"):
        """广播到所有主题"""
        with self._lock:
            topics = list(self._subscribers.keys())
        
        for topic in topics:
            self.publish(topic, data, sender)
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        with self._lock:
            return {
                'topics': list(self._subscribers.keys()),
                'subscriber_counts': {
                    topic: len(subs) 
                    for topic, subs in self._subscribers.items()
                }
            }
    
    def shutdown(self):
        """关闭消息总线，释放资源"""
        self._executor.shutdown(wait=False)
        logger.info("📬 MessageBus 已关闭")


# 全局消息总线实例
message_bus = MessageBus()


# 便利函数
def subscribe(topic: str, callback: Callable[[Message], None]):
    """订阅主题的快捷函数"""
    message_bus.subscribe(topic, callback)


def publish(topic: str, data: Any, sender: str = "system"):
    """发布消息的快捷函数"""
    message_bus.publish(topic, data, sender)


def get_message(topic: str, timeout: float = 0.1) -> Optional[Message]:
    """获取消息的快捷函数"""
    return message_bus.get_message(topic, timeout)


# 预定义主题
class Topics:
    """预定义的主题常量"""
    
    # 市场数据更新
    MARKET_DATA_UPDATE = "market.data_update"
    NEW_BAR_4H = "market.new_bar_4h"
    NEW_BAR_1H = "market.new_bar_1h"
    NEW_BAR_5M = "market.new_bar_5m"
    
    # Agent 信号
    TECHNICAL_SIGNAL = "agent.technical_signal"
    FUNDAMENTAL_SIGNAL = "agent.fundamental_signal"
    SENTIMENT_SIGNAL = "agent.sentiment_signal"
    RISK_SIGNAL = "agent.risk_signal"
    
    # 系统事件
    SYSTEM_START = "system.start"
    SYSTEM_STOP = "system.stop"
    TRADING_CYCLE = "system.trading_cycle"
    
    # 决策结果
    FINAL_DECISION = "decision.final"
