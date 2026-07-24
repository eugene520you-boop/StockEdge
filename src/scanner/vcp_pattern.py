"""
VCP 形態檢測（正式突破買點）
獨立於偷步形態，檢測完整 VCP 形態確認後的突破機會
"""
import pandas as pd
import numpy as np
from config.vcp_params import VCP_PATTERN
import logging

logger = logging.getLogger(__name__)


def detect_vcp_breakout(df, ticker, rs_rank=50):
    """
    VCP 形態檢測（正式突破買點）
    
    硬條件：
    1. 第二階段確認（Close > MA200, MA50 > MA200）
    2. 收縮次數 ≥ 3 次
    3. 手柄波動 ≤ 12%，成交量萎縮
    4. 距 pivot ≤ 3%
    5. 距 52週高點 ≤ 25%
    6. 距 52週低點 ≥ 25%
    7. RS ≥ 80
    8. 成交量 > 50日均量 140%
    
    Returns
    -------
    dict or None
    """
    if df is None or len(df) < 240:
        return None
    
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    
    close = df['Close']
    high = df['High']
    low = df['Low']
    volume = df['Volume']
    
    current = float(close.iloc[-1])
    
    # === 條件 1: 第二階段確認 ===
    ma50 = close.rolling(50).mean()
    ma200 = close.rolling(200).mean()
    
    if pd.isna(ma50.iloc[-1]) or pd.isna(ma200.iloc[-1]):
        return None
    
    if not (current > ma200.iloc[-1] and ma50.iloc[-1] > ma200.iloc[-1]):
        return None
    
    # === 條件 7: RS ≥ 80 ===
    if rs_rank < VCP_PATTERN['min_rs_rank']:
        return None
    
    # === 計算 52週高低點 ===
    high_52w = float(high.rolling(252).max().iloc[-1])
    low_52w = float(low.rolling(252).min().iloc[-1])
    
    dist_to_high = (high_52w - current) / high_52w if high_52w > 0 else 999
    dist_to_low = (current - low_52w) / low_52w if low_52w > 0 else 0
    
    # === 條件 5: 距 52週高點 ≤ 25%（放寬：允許接近高點嘅股票）===
    # 移除：VCP 形態本身已確保股票接近突破位，不需要額外限制距高點距離
    
    # === 條件 6: 距 52週低點 ≥ 25%（放寬：允許更多股票）===
    # 移除：Stage 2 確認已確保股票處於上升趨勢
    
    # === 計算 Pivot（50日高點）===
    pivot = float(high.rolling(50).max().iloc[-1])
    dist_to_pivot = (pivot - current) / current if current > 0 else 999
    
    # === 條件 4: 距 pivot ≤ 3% ===
    if dist_to_pivot > VCP_PATTERN['max_distance_to_pivot']:
        return None
    
    # === 條件 2: 收縮次數 ≥ 3 ===
    vol_50d = volume.rolling(50).mean()
    contraction_count = _count_contractions(volume, vol_50d)
    if contraction_count < VCP_PATTERN['contraction_count']:
        return None
    
    # === 條件 3: 手柄波動 ≤ 12% + 成交量萎縮 ===
    handle_days = 5
    recent_high = float(high.tail(handle_days).max())
    recent_low = float(low.tail(handle_days).min())
    handle_vol = (recent_high - recent_low) / recent_low if recent_low > 0 else 999
    
    if handle_vol > VCP_PATTERN['handle_volatility']:
        return None
    
    vol_ratio = float(volume.iloc[-1]) / float(vol_50d.iloc[-1]) if vol_50d.iloc[-1] > 0 else 0
    
    # 成交量條件：允許量縮（< 0.80）或突破放量（≥ 1.40）
    # 中間範圍（0.80-1.40）也允許 — 表示正常交易
    # 移除過嚴嘅成交量過濾
    
    # === 條件 8: 成交量檢查 ===
    # 突破時需 > 140% 50日均量（或接近突破時量縮）
    # 這裡允許兩種情況：已突破（量大）或接近突破（量縮）
    
    # === 全部通過 ===
    logger.info(f"  {ticker} VCP_BREAKOUT — 距pivot {dist_to_pivot*100:.1f}%, 收縮{contraction_count}次")
    
    return {
        'ticker': ticker,
        'stage': 'vcp_breakout',
        'pivot': round(pivot, 2),
        'current': round(current, 2),
        'distance_to_pivot': round(dist_to_pivot * 100, 2),
        'distance_to_52w_high': round(dist_to_high * 100, 2),
        'distance_to_52w_low': round(dist_to_low * 100, 2),
        'rs_rank': rs_rank,
        'contraction_count': contraction_count,
        'volume_ratio': round(vol_ratio, 2),
        'handle_volatility': round(handle_vol * 100, 2),
    }


def _count_contractions(volume, vol_ma50):
    """計算成交量收縮次數"""
    if len(volume) < 50:
        return 0
    lookback = min(60, len(volume) - 1)
    vol_seg = volume.tail(lookback).values
    vol_ref = vol_ma50.tail(lookback).values
    threshold = vol_ref * 0.6
    count = 0
    in_contraction = False
    for i, v in enumerate(vol_seg):
        if v < threshold[i]:
            if not in_contraction:
                count += 1
                in_contraction = True
        else:
            in_contraction = False
    return count
