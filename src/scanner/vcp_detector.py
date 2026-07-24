"""
美股 VCP 形態偵測器
支援兩層掃描：ready（準備突破）+ watch（觀察名單）
"""
import pandas as pd
import numpy as np
from config.vcp_params import VCP, EARLY_STAGE2
import logging

logger = logging.getLogger(__name__)



def is_early_stage2(df):
    """
    檢查股票是否處於第二階段早期（Early Stage 2）
    
    條件：
    1. 距 52週低點 25-40%（剛脫離底部）
    2. 距 52週高點 15-30%（仍有上升空間）
    3. MA50 > MA200（第二階段確認）
    4. MA50 正在上升（動能確認）
    5. MA200 正在上升（長期趨勢確認）
    
    Returns
    -------
    tuple: (bool, dict)
        - bool: 是否符合早期條件
        - dict: 位置詳情（pct_from_low, pct_to_high, ma50_trend, ma200_trend）
    """
    if df is None or len(df) < 252:
        return False, {}
    
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    
    close = df['Close']
    high = df['High']
    low = df['Low']
    
    current = float(close.iloc[-1])
    high_52w = float(high.rolling(252).max().iloc[-1])
    low_52w = float(low.rolling(252).min().iloc[-1])
    
    ma50 = close.rolling(50).mean()
    ma200 = close.rolling(200).mean()
    
    if pd.isna(ma50.iloc[-1]) or pd.isna(ma200.iloc[-1]):
        return False, {}
    
    ma50_val = float(ma50.iloc[-1])
    ma200_val = float(ma200.iloc[-1])
    ma50_30d = float(ma50.iloc[-30]) if len(ma50) >= 30 and not pd.isna(ma50.iloc[-30]) else ma50_val
    ma200_30d = float(ma200.iloc[-30]) if len(ma200) >= 30 and not pd.isna(ma200.iloc[-30]) else ma200_val
    
    # 計算位置
    pct_from_low = (current - low_52w) / low_52w if low_52w > 0 else 999
    pct_to_high = (high_52w - current) / high_52w if high_52w > 0 else 999
    
    # 第二階段早期條件
    is_early = (
        EARLY_STAGE2['pct_from_low_min'] <= pct_from_low <= EARLY_STAGE2['pct_from_low_max'] and
        EARLY_STAGE2['pct_to_high_min'] <= pct_to_high <= EARLY_STAGE2['pct_to_high_max'] and
        ma50_val > ma200_val and
        ma50_val > ma50_30d and
        ma200_val > ma200_30d
    )
    
    detail = {
        'pct_from_low': round(pct_from_low * 100, 1),
        'pct_to_high': round(pct_to_high * 100, 1),
        'ma50_trend': 'up' if ma50_val > ma50_30d else 'flat',
        'ma200_trend': 'up' if ma200_val > ma200_30d else 'flat',
    }
    
    return is_early, detail


def detect_vcp(df, ticker):
    """向後兼容：返回 ready 信號或 None"""
    result = detect_vcp_stage(df, ticker)
    if result['stage'] == 'ready':
        return result
    return None


def detect_vcp_stage(df, ticker):
    """
    兩層 VCP 形態偵測
    
    Returns
    -------
    dict : {
        'ticker': str,
        'stage': 'ready' | 'watch' | 'none',
        'pivot': float,
        'current': float,
        'distance': float,      # 百分比，正數表示低於 pivot
        'volume_ratio': float,
        'stage2': bool,
        'contraction_count': int,
        'stop_loss': float,
        'target': float,
    }
    """
    empty = {
        'ticker': ticker,
        'stage': 'none',
        'pivot': 0, 'current': 0, 'distance': 999,
        'volume_ratio': 0, 'stage2': False,
        'contraction_count': 0, 'stop_loss': 0, 'target': 0,
    }
    
    if df is None or len(df) < 60:
        return empty
    
    # 處理 MultiIndex columns
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    
    # 計算技術指標
    close = df['Close']
    high = df['High']
    volume = df['Volume']
    
    ma50 = close.rolling(VCP['stage2_ma_short']).mean()
    ma200 = close.rolling(VCP['stage2_ma_long']).mean()
    high_50d = high.rolling(50).max()
    vol_50d = volume.rolling(50).mean()
    
    # === Stage 2 條件 ===
    # Close > MA200 且 MA50 > MA200
    if pd.isna(ma200.iloc[-1]) or pd.isna(ma50.iloc[-1]):
        return empty
    
    in_stage2 = bool(close.iloc[-1] > ma200.iloc[-1] and ma50.iloc[-1] > ma200.iloc[-1])
    
    if not in_stage2:
        return empty
    
    # === Early Stage 2 過濾 ===
    if EARLY_STAGE2['enable']:
        is_early, early_detail = is_early_stage2(df)
        if not is_early:
            logger.info(f"  {ticker} REJECTED — 非第二階段早期 (距低點 {early_detail.get('pct_from_low', '?')}%, 距高點 {early_detail.get('pct_to_high', '?')}%)")
            return empty
    
    # 計算核心指標
    current = float(close.iloc[-1])
    pivot = float(high_50d.iloc[-1])
    vol_ratio = float(volume.iloc[-1]) / float(vol_50d.iloc[-1]) if vol_50d.iloc[-1] > 0 else 999
    distance_pct = (pivot - current) / current  # 正數 = 低於 pivot
    
    # 收縮次數
    contraction_count = _count_contractions(volume, vol_50d)
    
    # 止損 / 目標
    stop_loss = current * (1 - VCP['stop_loss_pct'])
    target = current * (1 + VCP['target_pct'])
    
    # === 判斷層級 ===
    ready_max = VCP['ready_distance_max']       # 0.03
    ready_min = VCP['ready_distance_min']        # -0.05
    watch_max = VCP['watchlist_distance_max']    # 0.10
    
    result = {
        'ticker': ticker,
        'pivot': round(pivot, 2),
        'current': round(current, 2),
        'distance': round(distance_pct * 100, 1),
        'volume_ratio': round(vol_ratio, 2),
        'stage2': True,
        'contraction_count': contraction_count,
        'stop_loss': round(stop_loss, 2),
        'target': round(target, 2),
    }
    
    # 量縮條件（兩層都需要）
    vol_contracted = vol_ratio < VCP['volume_contraction']
    
    # 手柄條件：近 3 日高點不超過 pivot 1%
    recent_high = float(high.tail(3).max())
    handle_ok = recent_high <= pivot * 1.01
    
    # --- Ready：距 pivot ≤ 3% + 量縮 + 手柄 ---
    if ready_min <= distance_pct <= ready_max and vol_contracted and handle_ok:
        result['stage'] = 'ready'
        logger.info(f"  {ticker} READY — 距突破 {distance_pct*100:.1f}%, 量比 {vol_ratio:.2f}")
        return result
    
    # --- Watch：距 pivot 3-10% + Stage 2 + 量縮 ---
    if ready_max < distance_pct <= watch_max and vol_contracted:
        result['stage'] = 'watch'
        logger.info(f"  {ticker} WATCH — 距突破 {distance_pct*100:.1f}%, 量比 {vol_ratio:.2f}")
        return result
    
    # --- Watch（寬鬆）：距 pivot 3-10% + Stage 2 + 手柄（量比放寬到 < 1.0）---
    if ready_max < distance_pct <= watch_max and vol_ratio < 1.0 and handle_ok:
        result['stage'] = 'watch'
        logger.info(f"  {ticker} WATCH(寬) — 距突破 {distance_pct*100:.1f}%, 量比 {vol_ratio:.2f}")
        return result
    
    result['stage'] = 'none'
    return result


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


