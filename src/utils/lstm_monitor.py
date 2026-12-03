"""
LSTM 模型实时监控模块
从 MT5 获取真实数据进行实时预测和监控

功能:
- 从 MT5 获取最新 K 线数据
- 使用 LSTM 模型进行实时预测
- 监控模型性能指标
- 异常情况通知
"""

import sys
import io
from pathlib import Path
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

# 设置 UTF-8 编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 添加项目根目录
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class LSTMMonitor:
    """
    LSTM 模型实时监控器
    """
    
    def __init__(self):
        self.model_path = project_root / 'models' / 'lstm_v2_45features.pth'
        self.feature_info_path = project_root / 'models' / 'lstm_feature_info.json'
        
        # 模型缓存 — 避免每次预测都重新加载
        self._model_wrapper = None
        
        # 加载模型信息
        self.model_info = self._load_model_info()
        
        logger.info("✅ LSTM 监控器初始化完成")
        logger.info(f"   模型路径: {self.model_path}")
        logger.info(f"   特征维度: {self.model_info.get('input_size', 44)}")
    
    @property
    def model_wrapper(self):
        """缓存模型包装器，避免重复加载"""
        if self._model_wrapper is None:
            from ai_models.lstm_trend_predictor import LSTMPredictorWrapper
            self._model_wrapper = LSTMPredictorWrapper.load(str(self.model_path))
        return self._model_wrapper
    
    def _load_model_info(self) -> dict:
        """加载模型信息"""
        import json
        
        if self.feature_info_path.exists():
            with open(self.feature_info_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        # 默认信息
        return {
            'input_size': 44,
            'sequence_length': 20,
            'test_accuracy': 0.5138,
            'last_trained': '2026-04-12'
        }
    
    def get_realtime_prediction(self, symbol: str = 'EURUSD', timeframe: int = 15) -> dict:
        """
        获取实时预测
        
        Args:
            symbol: 交易品种
            timeframe: 时间周期（分钟）
        
        Returns:
            预测结果字典
        """
        try:
            # 1. 从 MT5 获取最新数据
            logger.info(f"📊 正在获取 {symbol} M{timeframe} 最新数据...")
            df = self._fetch_mt5_data(symbol, timeframe, bars=100)
            
            if df is None or len(df) < 30:
                logger.warning("⚠️  数据不足，无法进行预测")
                return {
                    'status': 'error',
                    'message': '数据不足',
                    'timestamp': datetime.now().isoformat()
                }
            
            # 2. 提取特征
            logger.info("🔧 正在提取特征...")
            features = self._extract_features(df)
            
            if features is None or len(features) < self.model_info.get('sequence_length', 20):
                logger.warning("⚠️  特征提取失败或数据不足")
                return {
                    'status': 'error',
                    'message': '特征提取失败',
                    'timestamp': datetime.now().isoformat()
                }
            
            # 3. 使用模型预测
            logger.info("🤖 正在进行 LSTM 预测...")
            prediction = self._predict(features)
            
            # 4. 构建结果
            result = {
                'status': 'success',
                'timestamp': datetime.now().isoformat(),
                'symbol': symbol,
                'timeframe': timeframe,
                'prediction': prediction,
                'data_points': len(df),
                'feature_dim': features.shape[1] if hasattr(features, 'shape') else 0
            }
            
            logger.info(f"✅ 预测完成: {prediction}")
            return result
            
        except Exception as e:
            logger.error(f"❌ 预测失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            
            return {
                'status': 'error',
                'message': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def _fetch_mt5_data(self, symbol: str, timeframe: int, bars: int = 100) -> pd.DataFrame:
        """
        从 MT5 获取历史数据
        
        Args:
            symbol: 交易品种
            timeframe: 时间周期（分钟）
            bars: K 线数量
        
        Returns:
            DataFrame with OHLCV data
        """
        try:
            import MetaTrader5 as mt5
            
            # 初始化 MT5
            if not mt5.initialize():
                logger.error("❌ MT5 初始化失败")
                return None
            
            # 转换时间周期
            tf_map = {
                1: mt5.TIMEFRAME_M1,
                5: mt5.TIMEFRAME_M5,
                15: mt5.TIMEFRAME_M15,
                30: mt5.TIMEFRAME_M30,
                60: mt5.TIMEFRAME_H1,
                240: mt5.TIMEFRAME_H4,
                1440: mt5.TIMEFRAME_D1
            }
            
            tf = tf_map.get(timeframe, mt5.TIMEFRAME_M15)
            
            # 获取数据
            rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
            
            if rates is None or len(rates) == 0:
                logger.warning(f"⚠️  未获取到 {symbol} 的数据")
                return None
            
            # 转换为 DataFrame
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df.set_index('time', inplace=True)
            
            # 重命名列
            df.rename(columns={
                'open': 'Open',
                'high': 'High',
                'low': 'Low',
                'close': 'Close',
                'tick_volume': 'Volume'
            }, inplace=True)
            
            logger.info(f"✅ 获取到 {len(df)} 条 {symbol} M{timeframe} 数据")
            return df
            
        except ImportError:
            logger.warning("⚠️  MetaTrader5 未安装，使用模拟数据")
            return self._generate_mock_data(bars)
        except Exception as e:
            logger.error(f"❌ 获取 MT5 数据失败: {e}")
            return self._generate_mock_data(bars)
    
    def _generate_mock_data(self, bars: int = 100) -> pd.DataFrame:
        """生成模拟数据（用于测试）"""
        dates = pd.date_range(end=datetime.now(), periods=bars, freq='15min')
        
        # 生成随机价格数据
        base_price = 1.1000
        prices = np.cumsum(np.random.randn(bars) * 0.001) + base_price
        
        df = pd.DataFrame({
            'Open': prices,
            'High': prices + np.abs(np.random.randn(bars) * 0.0005),
            'Low': prices - np.abs(np.random.randn(bars) * 0.0005),
            'Close': prices + np.random.randn(bars) * 0.0002,
            'Volume': np.random.randint(100, 1000, bars)
        }, index=dates)
        
        logger.info(f"✅ 生成 {bars} 条模拟数据")
        return df
    
    def _extract_features(self, df: pd.DataFrame) -> np.ndarray:
        """
        提取技术指标特征
        
        Args:
            df: OHLCV 数据
        
        Returns:
            特征数组 (n_samples, n_features)
        """
        try:
            import ta
            
            # 复制数据避免修改原数据
            data = df.copy()
            
            features_list = []
            
            # 1. 趋势指标
            # MACD
            macd = ta.trend.MACD(data['Close'])
            features_list.append(macd.macd())
            features_list.append(macd.macd_signal())
            features_list.append(macd.macd_diff())
            
            # EMA
            features_list.append(ta.trend.ema_indicator(data['Close'], window=12))
            features_list.append(ta.trend.ema_indicator(data['Close'], window=26))
            
            # 2. 动量指标
            # RSI
            features_list.append(ta.momentum.rsi(data['Close'], window=14))
            
            # Stochastic
            stoch = ta.momentum.StochasticOscillator(data['High'], data['Low'], data['Close'])
            features_list.append(stoch.stoch())
            features_list.append(stoch.stoch_signal())
            
            # 3. 波动率指标
            # Bollinger Bands
            bollinger = ta.volatility.BollingerBands(data['Close'])
            features_list.append(bollinger.bollinger_hband())
            features_list.append(bollinger.bollinger_lband())
            features_list.append(bollinger.bollinger_wband())
            
            # ATR
            features_list.append(ta.volatility.average_true_range(data['High'], data['Low'], data['Close']))
            
            # 4. 成交量指标
            # Volume SMA
            features_list.append(ta.volume.volume_weighted_average_price(
                data['High'], data['Low'], data['Close'], data['Volume'], window=20
            ))
            
            # OBV
            features_list.append(ta.volume.on_balance_volume(data['Close'], data['Volume']))
            
            # 5. 价格特征
            features_list.append(data['Close'])
            features_list.append(data['Open'])
            features_list.append(data['High'])
            features_list.append(data['Low'])
            features_list.append(data['Volume'])
            
            # 合并所有特征
            features_df = pd.concat(features_list, axis=1)
            
            # 删除 NaN 值
            features_df.dropna(inplace=True)
            
            # 转换为 numpy 数组
            features = features_df.values
            
            logger.info(f"✅ 提取特征: {features.shape}")
            return features
            
        except ImportError:
            logger.warning("⚠️  ta 库未安装，使用简单特征")
            return self._simple_features(df)
        except Exception as e:
            logger.error(f"❌ 特征提取失败: {e}")
            return None
    
    def _simple_features(self, df: pd.DataFrame) -> np.ndarray:
        """简单特征提取（备用方案）"""
        features = np.column_stack([
            df['Close'].values,
            df['Open'].values,
            df['High'].values,
            df['Low'].values,
            df['Volume'].values
        ])
        return features
    
    def _predict(self, features: np.ndarray) -> dict:
        """
        使用 LSTM 模型进行预测
        
        Args:
            features: 特征数组
        
        Returns:
            预测结果
        """
        try:
            import torch
            
            # 使用缓存的模型包装器
            wrapper = self.model_wrapper
            
            # 准备输入数据（取最近的 sequence_length 个时间点）
            seq_len = self.model_info.get('sequence_length', 20)
            recent_features = features[-seq_len:]
            
            # 标准化
            mean = np.mean(recent_features, axis=0)
            std = np.std(recent_features, axis=0) + 1e-8
            normalized = (recent_features - mean) / std
            
            # 转换为 tensor
            input_tensor = torch.FloatTensor(normalized).unsqueeze(0)  # (1, seq_len, n_features)
            
            # 预测
            with torch.no_grad():
                prediction = wrapper.model(input_tensor)
                predicted_class = torch.argmax(prediction, dim=1).item()
                probabilities = torch.softmax(prediction, dim=1)[0].numpy()
            
            # 解释预测结果
            direction_map = {
                0: 'DOWN',
                1: 'SIDEWAYS',
                2: 'UP'
            }
            
            result = {
                'direction': direction_map.get(predicted_class, 'UNKNOWN'),
                'confidence': float(max(probabilities)),
                'probabilities': {
                    'down': float(probabilities[0]),
                    'sideways': float(probabilities[1]),
                    'up': float(probabilities[2])
                },
                'raw_output': prediction.numpy().tolist()
            }
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 模型预测失败: {e}")
            
            # 返回基于简单规则的预测
            return self._rule_based_prediction(features)
    
    def _rule_based_prediction(self, features: np.ndarray) -> dict:
        """基于规则的预测（备用方案）"""
        # 简单的移动平均交叉策略
        close_prices = features[:, 0]  # 假设第一列是收盘价
        
        if len(close_prices) >= 20:
            sma_short = np.mean(close_prices[-5:])
            sma_long = np.mean(close_prices[-20:])
            
            if sma_short > sma_long * 1.001:
                direction = 'UP'
                confidence = 0.6
            elif sma_short < sma_long * 0.999:
                direction = 'DOWN'
                confidence = 0.6
            else:
                direction = 'SIDEWAYS'
                confidence = 0.5
        else:
            direction = 'SIDEWAYS'
            confidence = 0.5
        
        return {
            'direction': direction,
            'confidence': confidence,
            'probabilities': {
                'down': 0.2 if direction != 'DOWN' else 0.6,
                'sideways': 0.5 if direction == 'SIDEWAYS' else 0.2,
                'up': 0.2 if direction != 'UP' else 0.6
            },
            'note': 'Rule-based prediction (fallback)'
        }
    
    def check_model_health(self) -> dict:
        """
        检查模型健康状态
        
        Returns:
            健康检查结果
        """
        health = {
            'timestamp': datetime.now().isoformat(),
            'model_exists': self.model_path.exists(),
            'model_size_mb': round(self.model_path.stat().st_size / (1024**2), 2) if self.model_path.exists() else 0,
            'info_loaded': bool(self.model_info),
            'input_size': self.model_info.get('input_size', 0),
            'accuracy': self.model_info.get('test_accuracy', 0),
            'last_trained': self.model_info.get('last_trained', 'Unknown'),
            'status': 'healthy'
        }
        
        # 检查是否需要重新训练
        if health['accuracy'] < 0.5:
            health['status'] = 'warning'
            health['recommendation'] = '建议重新训练模型以提高准确率'
        
        if not health['model_exists']:
            health['status'] = 'critical'
            health['recommendation'] = '模型文件缺失，需要重新训练'
        
        return health


def get_lstm_prediction_report() -> dict:
    """
    生成 LSTM 预测报告的便捷函数
    
    Returns:
        包含预测和健康检查的报告
    """
    monitor = LSTMMonitor()
    
    # 获取实时预测
    prediction = monitor.get_realtime_prediction('EURUSD', 15)
    
    # 检查模型健康
    health = monitor.check_model_health()
    
    report = {
        'timestamp': datetime.now().isoformat(),
        'prediction': prediction,
        'model_health': health
    }
    
    return report


if __name__ == "__main__":
    # 测试
    report = get_lstm_prediction_report()
    
    print("\n" + "="*80)
    print("🤖 LSTM 实时预测报告")
    print("="*80)
    print(f"\n预测时间: {report['timestamp']}")
    
    pred = report['prediction']
    if pred['status'] == 'success':
        print(f"\n✅ 预测成功:")
        print(f"   品种: {pred['symbol']} M{pred['timeframe']}")
        print(f"   方向: {pred['prediction']['direction']}")
        print(f"   置信度: {pred['prediction']['confidence']:.2%}")
        print(f"   概率分布:")
        probs = pred['prediction']['probabilities']
        print(f"     • 下跌: {probs['down']:.2%}")
        print(f"     • 震荡: {probs['sideways']:.2%}")
        print(f"     • 上涨: {probs['up']:.2%}")
    else:
        print(f"\n❌ 预测失败: {pred.get('message', 'Unknown error')}")
    
    health = report['model_health']
    print(f"\n🏥 模型健康状态: {health['status'].upper()}")
    print(f"   模型存在: {'✅' if health['model_exists'] else '❌'}")
    print(f"   准确率: {health['accuracy']:.2%}")
    print(f"   最后训练: {health['last_trained']}")
    
    if health.get('recommendation'):
        print(f"   建议: {health['recommendation']}")
    
    print("="*80)
