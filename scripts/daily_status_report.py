#!/usr/bin/env python3
"""
StockEdge 每日狀態報告
五重防護機制 — 第五重：每日驗證報告
"""
import sys
import os
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

# 加入專案根目錄到 path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.health_check import run_health_check
from src.utils.alert import AlertManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent


def generate_status_report():
    """生成每日狀態報告"""
    logger.info("=== 生成每日狀態報告 ===")
    
    report = {
        'timestamp': datetime.now().isoformat(),
        'system': 'StockEdge',
        'status': {},
        'summary': ''
    }
    
    # 1. 健康檢查
    logger.info("執行健康檢查...")
    health = run_health_check()
    report['status']['health'] = health
    
    # 2. 警報狀態
    logger.info("檢查警報狀態...")
    alert_mgr = AlertManager()
    alert_status = alert_mgr.get_status()
    report['status']['alerts'] = alert_status
    
    # 3. 掃描記錄
    logger.info("檢查掃描記錄...")
    scan_status = check_scan_history()
    report['status']['scan_history'] = scan_status
    
    # 4. 生成摘要
    summary = generate_summary(report)
    report['summary'] = summary
    
    # 5. 保存報告
    save_report(report)
    
    # 6. 推送報告
    send_report(summary)
    
    return report


def check_scan_history():
    """檢查最近 7 天掃描記錄"""
    log_dir = PROJECT_ROOT / 'logs'
    history = []
    
    for i in range(7):
        date = datetime.now() - timedelta(days=i)
        date_str = date.strftime('%Y%m%d')
        log_file = log_dir / f'{date_str}.log'
        
        if log_file.exists():
            # 讀取日誌最後幾行
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
                last_line = lines[-1] if lines else ''
            
            history.append({
                'date': date_str,
                'status': 'ok',
                'log_size': log_file.stat().st_size,
                'last_line': last_line.strip()[:100]
            })
        else:
            history.append({
                'date': date_str,
                'status': 'missing'
            })
    
    return history


def generate_summary(report):
    """生成報告摘要"""
    health = report['status']['health']
    alerts = report['status']['alerts']
    scan_history = report['status']['scan_history']
    
    # 計算健康狀態
    health_ok = health.get('overall_status') == 'healthy'
    consecutive_failures = alerts.get('consecutive_failures', 0)
    missing_days = sum(1 for h in scan_history if h['status'] == 'missing')
    
    # 生成摘要文字
    lines = [
        f"[StockEdge 每日狀態報告]",
        f"時間: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        f"系統狀態: {'正常' if health_ok else '異常'}",
        f"連續失敗: {consecutive_failures} 次",
        f"7日缺失: {missing_days} 天",
        "",
        "健康檢查:"
    ]
    
    for name, check in health.get('checks', {}).items():
        status = check.get('status', 'unknown')
        icon = '[OK]' if status == 'ok' else '[WARN]' if status == 'warning' else '[ERR]'
        lines.append(f"  {icon} {name}: {check.get('message', '')[:50]}")
    
    lines.append("")
    lines.append("最近掃描:")
    for h in scan_history[:3]:
        status = 'OK' if h['status'] == 'ok' else 'MISSING'
        lines.append(f"  {h['date']}: {status}")
    
    return '\n'.join(lines)


def save_report(report):
    """保存報告"""
    report_dir = PROJECT_ROOT / 'reports'
    report_dir.mkdir(exist_ok=True)
    
    today = datetime.now().strftime('%Y%m%d')
    report_path = report_dir / f'status_report_{today}.json'
    
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    logger.info(f"狀態報告已保存: {report_path}")


def send_report(summary):
    """發送報告到 Telegram"""
    try:
        from src.notify.telegram import send_message
        result = send_message(summary)
        if result:
            logger.info("狀態報告已發送到 Telegram")
        else:
            logger.warning("Telegram 發送失敗")
    except Exception as e:
        logger.error(f"發送失敗: {e}")


if __name__ == '__main__':
    report = generate_status_report()
    print("\n" + report['summary'])
