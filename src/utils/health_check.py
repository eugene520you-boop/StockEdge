"""
StockEdge 健康檢查模組
五重防護機制 — 第一重：系統健康檢查
"""
import os
import sys
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

# 專案根目錄
PROJECT_ROOT = Path(__file__).parent.parent.parent


class HealthChecker:
    """系統健康檢查器"""
    
    def __init__(self):
        self.results = {}
        self.project_root = PROJECT_ROOT
    
    def check_all(self):
        """執行所有健康檢查"""
        logger.info("=== 開始系統健康檢查 ===")
        
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'checks': {}
        }
        
        # 1. 數據源健康檢查
        self.results['checks']['data_source'] = self.check_data_source()
        
        # 2. 程式碼健康檢查
        self.results['checks']['imports'] = self.check_imports()
        
        # 3. 運行狀態檢查
        self.results['checks']['last_scan'] = self.check_last_scan()
        
        # 4. 推送狀態檢查
        self.results['checks']['telegram'] = self.check_telegram()
        
        # 5. 磁碟空間檢查
        self.results['checks']['disk_space'] = self.check_disk_space()
        
        # 整體狀態
        all_passed = all(
            c.get('status') == 'ok' 
            for c in self.results['checks'].values()
        )
        self.results['overall_status'] = 'healthy' if all_passed else 'degraded'
        
        logger.info(f"健康檢查完成: {self.results['overall_status']}")
        return self.results
    
    def check_data_source(self):
        """檢查數據源（yfinance 連線）"""
        try:
            import yfinance as yf
            # 測試下載 AAPL 數據
            df = yf.download('AAPL', period='5d', progress=False)
            if df is not None and len(df) > 0:
                return {
                    'status': 'ok',
                    'message': 'yfinance 連線正常',
                    'last_data_date': str(df.index[-1].date())
                }
            else:
                return {
                    'status': 'error',
                    'message': 'yfinance 返回空數據'
                }
        except Exception as e:
            return {
                'status': 'error',
                'message': f'yfinance 連線失敗: {str(e)}'
            }
    
    def check_imports(self):
        """檢查關鍵模組是否可正常 import"""
        critical_modules = [
            'pandas', 'numpy', 'yfinance',
            'src.scanner.vcp_pattern',
            
            'src.notify.telegram',
            'config.vcp_params'
        ]
        
        failed = []
        for module in critical_modules:
            try:
                __import__(module)
            except Exception as e:
                failed.append(f'{module}: {str(e)}')
        
        if failed:
            return {
                'status': 'error',
                'message': f'模組載入失敗: {", ".join(failed)}'
            }
        return {
            'status': 'ok',
            'message': f'所有 {len(critical_modules)} 個關鍵模組正常'
        }
    
    def check_last_scan(self):
        """檢查上次掃描記錄"""
        log_dir = self.project_root / 'logs'
        if not log_dir.exists():
            return {
                'status': 'warning',
                'message': 'logs 目錄不存在'
            }
        
        # 檢查今日是否有掃描日誌
        today = datetime.now().strftime('%Y%m%d')
        today_log = log_dir / f'{today}.log'
        
        if today_log.exists():
            return {
                'status': 'ok',
                'message': f'今日掃描日誌存在: {today_log.name}',
                'log_size': today_log.stat().st_size
            }
        
        # 檢查最近的日誌
        logs = sorted(log_dir.glob('*.log'), reverse=True)
        if logs:
            latest = logs[0]
            return {
                'status': 'warning',
                'message': f'今日未掃描，最近日誌: {latest.name}'
            }
        
        return {
            'status': 'error',
            'message': '無任何掃描日誌'
        }
    
    def check_telegram(self):
        """檢查 Telegram Bot 是否可用"""
        try:
            from src.notify.telegram import send_message
            # 發送測試訊息（靜音）
            result = send_message('[Health Check] 系統健康檢查通過')
            if result:
                return {
                    'status': 'ok',
                    'message': 'Telegram Bot 正常'
                }
            else:
                return {
                    'status': 'warning',
                    'message': 'Telegram 發送失敗（可能 Token 無效）'
                }
        except Exception as e:
            return {
                'status': 'warning',
                'message': f'Telegram 檢查跳過: {str(e)}'
            }
    
    def check_disk_space(self):
        """檢查磁碟空間"""
        try:
            import shutil
            total, used, free = shutil.disk_usage(str(self.project_root))
            free_gb = free / (1024**3)
            
            if free_gb < 1:
                return {
                    'status': 'error',
                    'message': f'磁碟空間不足: {free_gb:.1f} GB'
                }
            elif free_gb < 5:
                return {
                    'status': 'warning',
                    'message': f'磁碟空間偏低: {free_gb:.1f} GB'
                }
            return {
                'status': 'ok',
                'message': f'磁碟空間充足: {free_gb:.1f} GB'
            }
        except Exception as e:
            return {
                'status': 'warning',
                'message': f'磁碟檢查失敗: {str(e)}'
            }
    
    def save_report(self):
        """保存健康檢查報告"""
        report_dir = self.project_root / 'reports'
        report_dir.mkdir(exist_ok=True)
        
        today = datetime.now().strftime('%Y%m%d')
        report_path = report_dir / f'health_check_{today}.json'
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)
        
        logger.info(f"健康檢查報告已保存: {report_path}")
        return report_path


def run_health_check():
    """執行健康檢查並返回結果"""
    checker = HealthChecker()
    results = checker.check_all()
    checker.save_report()
    return results


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    results = run_health_check()
    
    print("\n=== 健康檢查結果 ===")
    for name, check in results['checks'].items():
        status_icon = '✅' if check['status'] == 'ok' else '⚠️' if check['status'] == 'warning' else '❌'
        print(f"  {status_icon} {name}: {check['message']}")
    
    print(f"\n整體狀態: {results['overall_status']}")
