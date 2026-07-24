#!/usr/bin/env python3
"""StockEdge 每日掃描 — VCP 形態檢測"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime
from src.scanner.vcp_detector import is_early_stage2
from src.scanner.vcp_pattern import detect_vcp_breakout
from src.notify.telegram import send_message
from config.vcp_params import VCP_PATTERN, FUNDAMENTAL

# 板塊中英文對照
SECTOR_ZH = {
    'Technology': '科技',
    'Healthcare': '醫療保健',
    'Financials': '金融',
    'Consumer Cyclical': '非必需消費',
    'Consumer Defensive': '必需消費',
    'Industrials': '工業',
    'Energy': '能源',
    'Utilities': '公用事業',
    'Real Estate': '房地產',
    'Communication Services': '通訊服務',
    'Materials': '原材料',
    'Basic Materials': '原材料',
}

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')


def get_sp500_tickers():
    csv_path = os.path.join(DATA_DIR, 'sp500_list.csv')
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
        return df.iloc[:, 0].tolist()
    return ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA']


def compute_rs_scores(tickers):
    """計算全市場 RS 分數（12 個月總回報 → 1-99 百分位）"""
    print('📈 計算 RS 分數...')
    returns = {}
    for ticker in tickers:
        try:
            df = yf.download(ticker, period='1y', progress=False)
            if df is not None and len(df) > 200:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                ret = (df['Close'].iloc[-1] / df['Close'].iloc[0]) - 1
                returns[ticker] = float(ret)
        except Exception:
            pass
    
    if not returns:
        return {}
    
    ret_series = pd.Series(returns)
    rs_scores = ret_series.rank(pct=True).mul(98).add(1).round(0).astype(int)
    return rs_scores.to_dict()


def get_sector_cached(ticker):
    """從緩存獲取板塊"""
    cache_path = os.path.join(DATA_DIR, 'sector_cache.json')
    cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, 'r') as f:
                cache = json.load(f)
        except Exception:
            pass
    
    if ticker in cache:
        return cache[ticker]
    
    try:
        info = yf.Ticker(ticker).info
        sector = info.get('sector', 'N/A')
    except Exception:
        sector = 'N/A'
    
    cache[ticker] = sector
    try:
        with open(cache_path, 'w') as f:
            json.dump(cache, f, ensure_ascii=False)
    except Exception:
        pass
    return sector


def get_sector_zh(sector_en):
    return SECTOR_ZH.get(sector_en, '其他')


def get_fundamental_data(ticker):
    """獲取基本面數據（簡化版）"""
    return {'status': 'unknown', 'eps_growth': None, 'revenue_growth': None, 'roe': None}


def compute_top_sectors(stocks, min_count=2, top_n=3):
    """計算強勢板塊"""
    sector_stats = {}
    for s in stocks:
        sector = s.get('sector_en', 'Other')
        if sector not in sector_stats:
            sector_stats[sector] = {'count': 0, 'total_rs': 0}
        sector_stats[sector]['count'] += 1
        sector_stats[sector]['total_rs'] += s.get('rs_rank', 50)
    
    # 過濾並排序
    qualified = []
    for sector, stats in sector_stats.items():
        if stats['count'] >= min_count:
            avg_rs = stats['total_rs'] / stats['count']
            qualified.append({
                'sector': get_sector_zh(sector),
                'count': stats['count'],
                'avg_rs': round(avg_rs)
            })
    
    qualified.sort(key=lambda x: -x['count'])
    return qualified[:top_n]


def main():
    """主程式"""
    today = datetime.now().strftime('%Y-%m-%d')
    print(f'{"="*50}')
    print(f'StockEdge 每日掃描 — {today}')
    print(f'{"="*50}')
    
    # === Step 1: 獲取股票池 ===
    tickers = get_sp500_tickers()
    print(f'股票池: {len(tickers)} 隻')
    
    # === Step 2: 計算 RS 分數 ===
    rs_scores = compute_rs_scores(tickers)
    print(f'  RS 計算完成: {len(rs_scores)} 隻')
    
    # === Step 3: VCP 形態檢測 ===
    print('\n🔍 VCP 形態檢測...')
    vcp_list = []      # VCP 形態確認（正式突破買點）
    scanned = 0
    errors = 0
    
    for i, ticker in enumerate(tickers):
        try:
            df = yf.download(ticker, period='1y', progress=False)
            if df is not None and len(df) >= 240:
                scanned += 1
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                
                rs = rs_scores.get(ticker, 50)
                
                # === VCP 形態檢測（正式突破買點）===
                vcp_result = detect_vcp_breakout(df, ticker, rs_rank=rs)
                if vcp_result is not None:
                    vcp_result['rs_rank'] = rs
                    vcp_result['sector_en'] = get_sector_cached(ticker)
                    vcp_result['sector_zh'] = get_sector_zh(vcp_result['sector_en'])
                    vcp_result['fundamental'] = get_fundamental_data(ticker)
                    vcp_list.append(vcp_result)
                    print(f'  {ticker} VCP — [{vcp_result["sector_zh"]}] RS={rs} 距pivot {vcp_result["distance_to_pivot"]}%')
                print(f'  進度: {i+1}/{len(tickers)} (VCP={len(vcp_list)})')
        except Exception:
            errors += 1
    
    # === Step 4: 排序 ===
    vcp_list.sort(key=lambda x: (-x['rs_rank'], x['distance_to_pivot']))
    
    print(f'\n{"="*50}')
    print(f'掃描完成: {scanned} 隻 | VCP={len(vcp_list)} | Error={errors}')
    print(f'{"="*50}')
    
    # === Step 5: 生成報告 ===
    msg = format_telegram(vcp_list, today)
    print(f'\n{msg}')
    send_message(msg)


def format_telegram(vcp_list, today):
    """生成 Telegram 報告（VCP 形態）"""
    lines = [f'<b>StockEdge 每日掃描 — {today}</b>', '']
    
    # === 強勢板塊頭三位 ===
    top_sectors = compute_top_sectors(vcp_list, min_count=2, top_n=3)
    if top_sectors:
        lines.append('<b>強勢板塊頭三位</b>')
        for i, sec in enumerate(top_sectors):
            num = ['1.','2.','3.'][i]
            lines.append(f"{num} {sec['sector']}（{sec['count']} 隻入圍｜平均 RS {sec['avg_rs']}）")
        lines.append('')
    
    # === VCP 形態確認（正式突破買點）===
    lines.append(f'<b>VCP 形態確認（正式突破買點）— {len(vcp_list)} 隻</b>')
    lines.append('')
    
    if vcp_list:
        for i, s in enumerate(vcp_list[:10]):
            num = ['1.','2.','3.','4.','5.','6.','7.','8.','9.','10.'][i]
            fund = s.get('fundamental', {})
            fund_status = '[PASS]' if fund.get('status') == 'pass' else '[FAIL]'
            
            # 計算止損位和止賺位
            pivot = s['pivot']
            stop_loss = round(pivot * 0.92, 2)   # Pivot 下方 8%
            take_profit = round(pivot * 1.20, 2)  # Pivot 上方 20%
            
            lines.append(
                f"{num} <b>{s['ticker']}</b> ｜ {s['sector_zh']} ｜ RS {s['rs_rank']} {fund_status}\n"
                f"   Pivot ${s['pivot']} ｜ 現價 ${s['current']} ｜ 距離 {s['distance_to_pivot']}%\n"
                f"   止損 ${stop_loss} ｜ 止賺 ${take_profit}\n"
                f"   收縮 {s['contraction_count']} 次 ｜ 量比 {s['volume_ratio']}x"
            )
    else:
        lines.append('  （今日無 VCP 形態確認）')
    
    # === 底部總結 ===
    lines.append('')
    lines.append(f'<b>今日行動：</b>')
    lines.append(f'VCP 形態確認：{len(vcp_list)} 隻')
    
    if vcp_list:
        top_picks = [s['ticker'] for s in vcp_list if s['distance_to_pivot'] <= 1.0]
        if top_picks:
            lines.append(f'優先關注：{"、".join(top_picks[:5])}（VCP 突破信號）')
    
    lines.append('')
    lines.append(f'<i>StockEdge — 自動生成，僅供參考</i>')
    
    msg = '\n'.join(lines)
    if len(msg) > 4000:
        msg = msg[:3950] + '\n\n... (訊息過長已截斷)'
    return msg


if __name__ == '__main__':
    main()
