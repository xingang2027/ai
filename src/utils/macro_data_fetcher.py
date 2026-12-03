"""
宏观因子数据获取与对齐工具

功能:
1. 从 FRED/yfinance 获取宏观数据
2. 与黄金 K 线时间对齐
3. 前向填充缺失值
4. 输出合并后的 DataFrame

核心宏观因子:
- TIPS 收益率 (实际利率代理)
- 美元指数 (DXY)
- VIX 恐慌指数
- 10年期美债收益率
- 美联储资产负债表
- GLD 持仓量
"""
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
import logging
from pathlib import Path

try:
    from fredapi import Fred
except ImportError:
    logging.warning("fredapi not installed. Install with: pip install fredapi")
    Fred = None

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    logger.addHandler(handler)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class MacroDataFetcher:
    """宏观数据获取器"""
    
    def __init__(self, fred_api_key: str = None):
        """
        Args:
            fred_api_key: FRED API Key (免费注册: https://fred.stlouisfed.org/docs/api/api_key.html)
        """
        self.fred_api_key = fred_api_key
        if Fred and fred_api_key:
            self.fred = Fred(api_key=fred_api_key)
            logger.info("✅ FRED API initialized")
        else:
            self.fred = None
            logger.warning("⚠️ FRED API not available. Using yfinance only.")
    
    def fetch_all_macro_data(self, start_date: str = '2025-01-01', end_date: str = None) -> pd.DataFrame:
        """
        获取所有宏观因子数据
        
        Args:
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (默认今天)
        
        Returns:
            DataFrame with macro factors, indexed by date
        """
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        logger.info(f"📊 Fetching macro data from {start_date} to {end_date}...")
        
        # 1. 从 yfinance 获取市场数据
        market_data = self._fetch_market_data(start_date, end_date)
        
        # 2. 从 FRED 获取经济数据
        fred_data = self._fetch_fred_data(start_date, end_date)
        
        # 3. 合并数据
        if fred_data is not None:
            macro_df = pd.concat([market_data, fred_data], axis=1)
        else:
            macro_df = market_data
        
        # 4. 前向填充缺失值
        macro_df = macro_df.ffill().bfill()
        
        logger.info(f"✅ Macro data fetched: {len(macro_df)} rows, {len(macro_df.columns)} columns")
        
        return macro_df
    
    def _fetch_market_data(self, start_date: str, end_date: str) -> pd.DataFrame:
        """从 yfinance 获取市场数据（带重试机制）"""
        
        tickers = {
            'DXY': '^DX-Y.NYB',      # 美元指数
            'VIX': '^VIX',            # 恐慌指数
            'TNX': '^TNX',            # 10年期美债收益率
            'GLD': 'GLD',             # SPDR Gold Trust (ETF持仓代理)
            'TLT': 'TLT',             # 20年期以上国债ETF (利率敏感性)
        }
        
        logger.info("   Fetching market data from yfinance...")
        
        all_data = {}
        
        for name, ticker in tickers.items():
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # ✅ 添加延迟避免速率限制
                    if attempt > 0:
                        import time
                        wait_time = 5 * (attempt + 1)  # 5s, 10s, 15s
                        logger.info(f"      Retrying {name} in {wait_time}s...")
                        time.sleep(wait_time)
                    
                    df = yf.download(ticker, start=start_date, end=end_date, progress=False)
                    
                    if len(df) > 0:
                        # 提取收盘价
                        if name == 'TNX':
                            # TNX 已经是收益率 (%)
                            all_data[f'{name}_yield'] = df['Close']
                        else:
                            all_data[f'{name}_close'] = df['Close']
                            all_data[f'{name}_volume'] = df['Volume']
                        
                        logger.info(f"      ✅ {name}: {len(df)} rows")
                        break  # 成功则跳出重试循环
                    else:
                        logger.warning(f"      ⚠️ {name}: No data")
                        break
                        
                except Exception as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"      ⚠️ {name} attempt {attempt+1} failed: {e}")
                    else:
                        logger.error(f"      ❌ {name}: {e} (max retries reached)")
        
        market_df = pd.DataFrame(all_data)
        
        return market_df
    
    def _fetch_fred_data(self, start_date: str, end_date: str) -> pd.DataFrame:
        """从 FRED 获取经济数据"""
        
        if self.fred is None:
            logger.warning("   ⚠️ Skipping FRED data (no API key)")
            return None
        
        logger.info("   Fetching economic data from FRED...")
        
        # FRED 系列 ID
        fred_series = {
            'TIPS_10y': 'DFII10',           # 10年期 TIPS 收益率 (实际利率)
            'Treasury_10y': 'DGS10',        # 10年期国债收益率 (名义利率)
            'Fed_Balance_Sheet': 'WALCL',   # 美联储资产负债表 (十亿美元)
            'CPI': 'CPIAUCSL',              # 消费者价格指数
            'Unemployment': 'UNRATE',       # 失业率
        }
        
        all_data = {}
        
        for name, series_id in fred_series.items():
            try:
                data = self.fred.get_series(series_id, observation_start=start_date, observation_end=end_date)
                
                if len(data) > 0:
                    all_data[f'FRED_{name}'] = data
                    logger.info(f"      ✅ {name}: {len(data)} rows")
                else:
                    logger.warning(f"      ⚠️ {name}: No data")
                    
            except Exception as e:
                logger.error(f"      ❌ {name}: {e}")
        
        if all_data:
            fred_df = pd.DataFrame(all_data)
            return fred_df
        else:
            return None
    
    def align_with_gold_data(self, gold_df: pd.DataFrame, macro_df: pd.DataFrame) -> pd.DataFrame:
        """
        将宏观数据与黄金 K 线对齐
        
        Args:
            gold_df: 黄金 OHLCV 数据 (index: timestamp)
            macro_df: 宏观因子数据 (index: date)
        
        Returns:
            Merged DataFrame
        """
        logger.info("🔗 Aligning macro data with gold prices...")
        
        # 确保索引是 DatetimeIndex
        if not isinstance(gold_df.index, pd.DatetimeIndex):
            gold_df.index = pd.to_datetime(gold_df.index)
        
        if not isinstance(macro_df.index, pd.DatetimeIndex):
            macro_df.index = pd.to_datetime(macro_df.index)
        
        # 重采样宏观数据到小时级别 (与黄金 H1 数据对齐)
        # 使用前向填充
        macro_resampled = macro_df.resample('h').ffill()
        
        # 合并
        merged_df = pd.concat([gold_df, macro_resampled], axis=1)
        
        # 删除完全为空的行
        merged_df = merged_df.dropna(subset=['close'])  # 至少要有黄金价格
        
        # 前向填充宏观数据的缺失值
        macro_cols = [col for col in merged_df.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
        merged_df[macro_cols] = merged_df[macro_cols].ffill().bfill()
        
        logger.info(f"✅ Merged dataset: {len(merged_df)} rows, {len(merged_df.columns)} columns")
        logger.info(f"   Gold data range: {merged_df.index[0]} to {merged_df.index[-1]}")
        logger.info(f"   Macro columns: {macro_cols}")
        
        return merged_df
    
    def calculate_derived_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算衍生宏观因子
        
        Args:
            df: Merged DataFrame with raw macro data
        
        Returns:
            DataFrame with derived factors
        """
        logger.info("🧮 Calculating derived macro factors...")
        
        df = df.copy()
        
        # 1. 盈亏平衡通胀率 (Breakeven Inflation)
        # Breakeven = 名义利率 - 实际利率 (TIPS)
        if 'FRED_Treasury_10y' in df.columns and 'FRED_TIPS_10y' in df.columns:
            df['Breakeven_Inflation'] = df['FRED_Treasury_10y'] - df['FRED_TIPS_10y']
            logger.info("   ✅ Calculated Breakeven Inflation")
        
        # 2. 实际利率变化率
        if 'FRED_TIPS_10y' in df.columns:
            df['TIPS_Change_1d'] = df['FRED_TIPS_10y'].diff(1)
            df['TIPS_Change_5d'] = df['FRED_TIPS_10y'].diff(5)
            logger.info("   ✅ Calculated TIPS changes")
        
        # 3. 美元指数变化率
        if 'DXY_close' in df.columns:
            df['DXY_Change_1d'] = df['DXY_close'].pct_change(1)
            df['DXY_Change_5d'] = df['DXY_close'].pct_change(5)
            logger.info("   ✅ Calculated DXY changes")
        
        # 4. VIX 期限结构代理 (VIX / TLT 比率)
        if 'VIX_close' in df.columns and 'TLT_close' in df.columns:
            df['VIX_TLT_Ratio'] = df['VIX_close'] / df['TLT_close']
            logger.info("   ✅ Calculated VIX/TLT ratio")
        
        # 5. 美联储资产负债表变化
        if 'FRED_Fed_Balance_Sheet' in df.columns:
            df['Fed_BS_Change_WoW'] = df['FRED_Fed_Balance_Sheet'].diff(5*24)  # 周度变化 (H1 数据)
            logger.info("   ✅ Calculated Fed Balance Sheet changes")
        
        logger.info(f"✅ Derived factors added. Total columns: {len(df.columns)}")
        
        return df


def main():
    """主函数 - 测试数据获取"""
    
    print("=" * 80)
    print("🌍 Macro Data Fetcher Test")
    print("=" * 80)
    
    # 初始化获取器 (如果没有 FRED API Key，只使用 yfinance)
    fetcher = MacroDataFetcher(fred_api_key=None)  # TODO: 填入你的 FRED API Key
    
    # 获取宏观数据
    start_date = '2025-11-01'
    end_date = '2026-04-14'
    
    macro_df = fetcher.fetch_all_macro_data(start_date, end_date)
    
    print(f"\n📊 Macro Data Summary:")
    print(f"   Date range: {macro_df.index[0]} to {macro_df.index[-1]}")
    print(f"   Rows: {len(macro_df)}")
    print(f"   Columns: {list(macro_df.columns)}")
    
    # 加载黄金数据
    print(f"\n📈 Loading gold data...")
    gold_path = PROJECT_ROOT / "data" / "XAUUSD_H1_kalman_filtered.csv"
    gold_df = pd.read_csv(str(gold_path))
    gold_df['timestamp'] = pd.to_datetime(gold_df['timestamp'])
    gold_df.set_index('timestamp', inplace=True)
    
    # 对齐数据
    merged_df = fetcher.align_with_gold_data(gold_df, macro_df)
    
    print(f"\n🔗 Merged Data Summary:")
    print(f"   Rows: {len(merged_df)}")
    print(f"   Columns: {len(merged_df.columns)}")
    print(f"   Sample macro columns: {[c for c in merged_df.columns if c not in ['open', 'high', 'low', 'close', 'volume']][:10]}")
    
    # 计算衍生因子
    enhanced_df = fetcher.calculate_derived_factors(merged_df)
    
    print(f"\n✨ Enhanced Data Summary:")
    print(f"   Total columns: {len(enhanced_df.columns)}")
    
    # 保存结果
    output_file = str(PROJECT_ROOT / "data" / "XAUUSD_H1_with_macro_factors.csv")
    enhanced_df.to_csv(output_file)
    print(f"\n💾 Saved to: {output_file}")
    
    print("\n✅ Macro data fetching completed!")
    print("=" * 80)


if __name__ == "__main__":
    main()
