"""
DeepSeek 历史对比分析器

功能：
- 追踪新闻情感趋势
- 关联价格变化
- 识别转折点
- 验证分析准确性
"""

import json
import os
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from pathlib import Path
from loguru import logger


class HistoricalAnalyzer:
    """
    历史对比分析器
    
    记录每次分析结果和后续价格走势
    用于验证分析质量并优化模型
    """
    
    def __init__(self, storage_dir: str = "data/deepseek_history"):
        """
        初始化历史分析器
        
        Args:
            storage_dir: 数据存储目录
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        # 内存缓存（最近的数据）
        self.recent_analyses: List[Dict] = []
        self.max_cache_size = 100
        
        # 加载历史数据
        self._load_history()
        
        logger.info(f"✅ 历史分析器已初始化 (存储目录: {storage_dir})")
    
    def record_analysis(self, 
                       symbol: str,
                       analysis_result: Dict,
                       price_at_analysis: float,
                       timestamp: Optional[datetime] = None):
        """
        记录一次分析结果
        
        Args:
            symbol: 交易品种
            analysis_result: 分析结果
            price_at_analysis: 分析时的价格
            timestamp: 时间戳（默认当前时间）
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        record = {
            'timestamp': timestamp.isoformat(),
            'symbol': symbol,
            'analysis': analysis_result,
            'price_at_analysis': price_at_analysis,
            'sentiment': analysis_result.get('sentiment', 'neutral'),
            'confidence': analysis_result.get('confidence', 0.5),
            'verified': False,  # 是否已验证
            'actual_outcome': None  # 实际结果
        }
        
        # 保存到文件
        self._save_record(record)
        
        # 更新内存缓存
        self.recent_analyses.append(record)
        if len(self.recent_analyses) > self.max_cache_size:
            self.recent_analyses = self.recent_analyses[-self.max_cache_size:]
        
        logger.debug(f"📝 记录分析: {symbol} @ {timestamp.strftime('%Y-%m-%d %H:%M')}")
    
    def verify_outcome(self,
                      record_id: str,
                      price_after_24h: float,
                      price_after_7d: Optional[float] = None):
        """
        验证分析结果的准确性
        
        Args:
            record_id: 记录 ID
            price_after_24h: 24小时后的价格
            price_after_7d: 7天后的价格（可选）
        """
        record = self._find_record(record_id)
        if not record:
            logger.warning(f"⚠️  未找到记录: {record_id}")
            return False
        
        price_at_analysis = record['price_at_analysis']
        
        # 计算实际涨跌幅
        change_24h = (price_after_24h - price_at_analysis) / price_at_analysis * 100
        
        # 判断预测是否正确
        predicted_sentiment = record['sentiment']
        actual_direction = 'bullish' if change_24h > 0 else 'bearish' if change_24h < 0 else 'neutral'
        
        # 简单匹配：预测方向与实际方向一致即为正确
        is_correct = (
            (predicted_sentiment == 'bullish' and change_24h > 0.5) or
            (predicted_sentiment == 'bearish' and change_24h < -0.5) or
            (predicted_sentiment == 'neutral' and abs(change_24h) <= 0.5)
        )
        
        # 更新记录
        record['verified'] = True
        record['actual_outcome'] = {
            'price_after_24h': price_after_24h,
            'change_24h_percent': round(change_24h, 2),
            'actual_direction': actual_direction,
            'prediction_correct': is_correct,
            'verified_at': datetime.now().isoformat()
        }
        
        if price_after_7d:
            change_7d = (price_after_7d - price_at_analysis) / price_at_analysis * 100
            record['actual_outcome']['price_after_7d'] = price_after_7d
            record['actual_outcome']['change_7d_percent'] = round(change_7d, 2)
        
        # 保存更新
        self._update_record(record_id, record)
        
        logger.info(f"✅ 验证完成: {record_id} - {'✓ 正确' if is_correct else '✗ 错误'}")
        logger.info(f"   预测: {predicted_sentiment}, 实际: {actual_direction} ({change_24h:+.2f}%)")
        
        return is_correct
    
    def track_sentiment_trend(self, 
                             symbol: str, 
                             days: int = 30) -> Dict:
        """
        追踪某品种的情感趋势
        
        Args:
            symbol: 交易品种
            days: 天数
            
        Returns:
            趋势分析结果
        """
        records = self._get_records_by_symbol(symbol, days)
        
        if not records:
            return {
                'symbol': symbol,
                'period_days': days,
                'total_analyses': 0,
                'message': '无历史数据'
            }
        
        # 统计情感分布
        sentiment_counts = {'bullish': 0, 'bearish': 0, 'neutral': 0}
        confidence_sum = 0
        daily_sentiments = {}
        
        for record in records:
            sentiment = record['sentiment']
            sentiment_counts[sentiment] = sentiment_counts.get(sentiment, 0) + 1
            confidence_sum += record['confidence']
            
            # 按日期分组
            date_key = record['timestamp'][:10]  # YYYY-MM-DD
            if date_key not in daily_sentiments:
                daily_sentiments[date_key] = []
            daily_sentiments[date_key].append(sentiment)
        
        total = len(records)
        avg_confidence = confidence_sum / total if total > 0 else 0
        
        # 计算每日主导情感
        trend_data = []
        for date, sentiments in sorted(daily_sentiments.items()):
            dominant = max(set(sentiments), key=sentiments.count)
            trend_data.append({
                'date': date,
                'dominant_sentiment': dominant,
                'bullish_count': sentiments.count('bullish'),
                'bearish_count': sentiments.count('bearish'),
                'neutral_count': sentiments.count('neutral')
            })
        
        return {
            'symbol': symbol,
            'period_days': days,
            'total_analyses': total,
            'sentiment_distribution': sentiment_counts,
            'average_confidence': round(avg_confidence, 3),
            'trend_data': trend_data,
            'overall_trend': self._determine_overall_trend(trend_data)
        }
    
    def correlate_with_price(self, 
                            symbol: str,
                            days: int = 30) -> Dict:
        """
        分析情感与价格的相关性
        
        Args:
            symbol: 交易品种
            days: 天数
            
        Returns:
            相关性分析结果
        """
        verified_records = [
            r for r in self._get_records_by_symbol(symbol, days)
            if r.get('verified') and r.get('actual_outcome')
        ]
        
        if not verified_records:
            return {
                'symbol': symbol,
                'message': '无已验证的数据'
            }
        
        # 统计预测准确率
        correct_predictions = sum(
            1 for r in verified_records
            if r['actual_outcome'].get('prediction_correct', False)
        )
        
        total_verified = len(verified_records)
        accuracy = correct_predictions / total_verified * 100 if total_verified > 0 else 0
        
        # 按情感分类统计
        sentiment_accuracy = {}
        for sentiment in ['bullish', 'bearish', 'neutral']:
            sentiment_records = [
                r for r in verified_records
                if r['sentiment'] == sentiment
            ]
            if sentiment_records:
                correct = sum(
                    1 for r in sentiment_records
                    if r['actual_outcome'].get('prediction_correct', False)
                )
                sentiment_accuracy[sentiment] = {
                    'count': len(sentiment_records),
                    'correct': correct,
                    'accuracy_percent': round(correct / len(sentiment_records) * 100, 2)
                }
        
        # 平均置信度 vs 准确率
        high_confidence_records = [
            r for r in verified_records
            if r['confidence'] >= 0.8
        ]
        low_confidence_records = [
            r for r in verified_records
            if r['confidence'] < 0.6
        ]
        
        high_conf_accuracy = (
            sum(1 for r in high_confidence_records 
                if r['actual_outcome'].get('prediction_correct', False)) 
            / len(high_confidence_records) * 100
            if high_confidence_records else 0
        )
        
        low_conf_accuracy = (
            sum(1 for r in low_confidence_records 
                if r['actual_outcome'].get('prediction_correct', False))
            / len(low_confidence_records) * 100
            if low_confidence_records else 0
        )
        
        return {
            'symbol': symbol,
            'period_days': days,
            'total_verified': total_verified,
            'overall_accuracy_percent': round(accuracy, 2),
            'sentiment_accuracy': sentiment_accuracy,
            'confidence_correlation': {
                'high_confidence_accuracy': round(high_conf_accuracy, 2),
                'low_confidence_accuracy': round(low_conf_accuracy, 2),
                'insight': '高置信度预测更准确' if high_conf_accuracy > low_conf_accuracy else '置信度与准确率无关'
            }
        }
    
    def get_accuracy_report(self, days: int = 30) -> str:
        """
        生成准确率报告
        
        Args:
            days: 统计天数
            
        Returns:
            报告文本
        """
        symbols = self._get_all_symbols()
        
        report = f"""
╔═══════════════════════════════════════════════════════════╗
║          DeepSeek 分析准确率报告                         ║
║          过去 {days} 天
╚═══════════════════════════════════════════════════════════╝
"""
        
        for symbol in symbols:
            correlation = self.correlate_with_price(symbol, days)
            
            if 'message' in correlation:
                continue
            
            report += f"\n📊 {symbol}\n"
            report += f"├─ 已验证分析: {correlation['total_verified']} 次\n"
            report += f"├─ 整体准确率: {correlation['overall_accuracy_percent']}%\n"
            
            if 'sentiment_accuracy' in correlation:
                for sentiment, stats in correlation['sentiment_accuracy'].items():
                    report += f"├─ {sentiment}: {stats['accuracy_percent']}% ({stats['correct']}/{stats['count']})\n"
            
            if 'confidence_correlation' in correlation:
                cc = correlation['confidence_correlation']
                report += f"├─ 高置信度准确率: {cc['high_confidence_accuracy']}%\n"
                report += f"├─ 低置信度准确率: {cc['low_confidence_accuracy']}%\n"
                report += f"└─ 洞察: {cc['insight']}\n"
        
        return report
    
    def _save_record(self, record: Dict):
        """保存记录到文件"""
        symbol = record['symbol']
        date = record['timestamp'][:10]  # YYYY-MM-DD
        
        filename = self.storage_dir / f"{symbol}_{date}.json"
        
        # 加载现有记录
        records = []
        if filename.exists():
            with open(filename, 'r', encoding='utf-8') as f:
                try:
                    records = json.load(f)
                except:
                    records = []
        
        # 添加新记录
        record_id = f"{symbol}_{record['timestamp']}_{id(record)}"
        record['id'] = record_id
        records.append(record)
        
        # 保存
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
    
    def _update_record(self, record_id: str, updated_record: Dict):
        """更新记录"""
        symbol = updated_record['symbol']
        date = updated_record['timestamp'][:10]
        
        filename = self.storage_dir / f"{symbol}_{date}.json"
        
        if not filename.exists():
            return
        
        with open(filename, 'r', encoding='utf-8') as f:
            records = json.load(f)
        
        # 查找并更新
        for i, record in enumerate(records):
            if record.get('id') == record_id:
                records[i] = updated_record
                break
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
    
    def _find_record(self, record_id: str) -> Optional[Dict]:
        """查找记录"""
        # 先在内存中查找
        for record in self.recent_analyses:
            if record.get('id') == record_id:
                return record
        
        # 然后在文件中查找
        for filepath in self.storage_dir.glob("*.json"):
            with open(filepath, 'r', encoding='utf-8') as f:
                try:
                    records = json.load(f)
                    for record in records:
                        if record.get('id') == record_id:
                            return record
                except:
                    continue
        
        return None
    
    def _get_records_by_symbol(self, symbol: str, days: int) -> List[Dict]:
        """获取某品种的历史记录"""
        records = []
        cutoff_date = datetime.now() - timedelta(days=days)
        
        for filepath in self.storage_dir.glob(f"{symbol}_*.json"):
            with open(filepath, 'r', encoding='utf-8') as f:
                try:
                    file_records = json.load(f)
                    for record in file_records:
                        record_time = datetime.fromisoformat(record['timestamp'])
                        if record_time >= cutoff_date:
                            records.append(record)
                except:
                    continue
        
        # 按时间排序
        records.sort(key=lambda x: x['timestamp'])
        return records
    
    def _get_all_symbols(self) -> List[str]:
        """获取所有有记录的品种"""
        symbols = set()
        for filepath in self.storage_dir.glob("*.json"):
            # 文件名格式: SYMBOL_YYYY-MM-DD.json
            parts = filepath.stem.split('_')
            if parts:
                symbols.add(parts[0])
        return sorted(symbols)
    
    def _load_history(self):
        """加载历史数据到内存"""
        # 只加载最近的文件
        recent_files = sorted(
            self.storage_dir.glob("*.json"),
            key=lambda x: x.stat().st_mtime,
            reverse=True
        )[:10]  # 最近10个文件
        
        for filepath in recent_files:
            with open(filepath, 'r', encoding='utf-8') as f:
                try:
                    records = json.load(f)
                    self.recent_analyses.extend(records)
                except:
                    continue
        
        logger.info(f"   加载了 {len(self.recent_analyses)} 条历史记录")
    
    def _determine_overall_trend(self, trend_data: List[Dict]) -> str:
        """确定整体趋势"""
        if not trend_data:
            return 'unknown'
        
        # 统计最近7天的主导情感
        recent = trend_data[-7:]
        bullish_days = sum(1 for d in recent if d['dominant_sentiment'] == 'bullish')
        bearish_days = sum(1 for d in recent if d['dominant_sentiment'] == 'bearish')
        
        if bullish_days > bearish_days + 2:
            return 'bullish'
        elif bearish_days > bullish_days + 2:
            return 'bearish'
        else:
            return 'mixed'


# 全局实例
_global_historical_analyzer = None


def get_historical_analyzer(storage_dir: str = "data/deepseek_history") -> HistoricalAnalyzer:
    """获取全局历史分析器实例"""
    global _global_historical_analyzer
    if _global_historical_analyzer is None:
        _global_historical_analyzer = HistoricalAnalyzer(storage_dir)
    return _global_historical_analyzer
