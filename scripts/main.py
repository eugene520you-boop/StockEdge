#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import yfinance as yf
from datetime import datetime
from src.scanner.vcp_detector import detect_vcp
from src.notify.telegram import send_message

def get_sp500_tickers():
    """獲取 S&P 500 成分股"""
    url = 'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies'
    tables = pd.read_html(url)
    return tables[0]['Symbol'].tolist()[:50]  # 限 50 隻測試

def main():
    print('📊 StockEdge 每日掃描 —', datetime.now().strftime('%Y-%m-%d'))
    tickers = get_sp500_tickers()
    signals = []
    
    for ticker in tickers[:20]:  # 限 20 隻快速測試
        try:
            df = yf.download(ticker, period='6mo', progress=False)
            if len(df) > 50:
                signal = detect_vcp(df, ticker)
                if signal:
                    signals.append(signal)
        except Exception as e:
            print(f'❌ {ticker}: {e}')
    
    if signals:
        msg = '📊 StockEdge 每日掃描 — ' + datetime.now().strftime('%Y-%m-%d') + '\n\n'
        msg += '🚀 準備突破：\n'
        for s in signals[:5]:
            msg += f"• {s['ticker']} ｜ Pivot ${s['pivot']} ｜ 現價 ${s['current']} ｜ 距離 {s['distance']}%\n"
        send_message(msg)
    else:
        send_message('📊 StockEdge 每日掃描 — ' + datetime.now().strftime('%Y-%m-%d') + '\n\n今日無接近突破嘅股票')

if __name__ == '__main__':
    main()
