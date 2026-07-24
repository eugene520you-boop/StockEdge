#!/usr/bin/env python3
"""
StockEdge 系統健康檢查
檢查項目：配置、數據、Telegram、排程、環境變數
"""
import os
import sys
import json
from datetime import datetime
from pathlib import Path

IS_CI = os.getenv('CI') == 'true'
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / 'data'
REPORTS_DIR = ROOT / 'reports'
LOGS_DIR = ROOT / 'logs'
ENV_FILE = ROOT / '.env'

NON_CRITICAL_KEYWORDS = ['後備源', '備用', 'third_party', '待處理']


class HealthChecker:
    def __init__(self):
        self.checks_passed = 0
        self.checks_total = 0
        self.issues = []
        self.warnings = []

    def check(self, name, condition, error_msg='', warn_msg=''):
        self.checks_total += 1
        if condition:
            self.checks_passed += 1
            print(f'  ✅ {name}')
        elif warn_msg:
            if any(k in warn_msg for k in NON_CRITICAL_KEYWORDS):
                print(f'  ℹ️  {name}: {warn_msg}')
            else:
                self.warnings.append(warn_msg)
                print(f'  ⚠️  {name}: {warn_msg}')
        else:
            self.issues.append(error_msg or f'{name} 失敗')
            print(f'  ❌ {name}: {error_msg}')

    def ci_skip(self, msg):
        print(f'  ℹ️  {msg}')

    def check_env(self):
        print('\n📋 環境變數檢查')
        if IS_CI:
            self.ci_skip('CI 環境：跳過 .env 檢查')
            return
        self.check('.env 檔案', ENV_FILE.exists(), '.env 檔案不存在')
        if ENV_FILE.exists():
            content = ENV_FILE.read_text()
            self.check('TELEGRAM_BOT_TOKEN', 'TELEGRAM_BOT_TOKEN=' in content, '缺少 TELEGRAM_BOT_TOKEN')
            self.check('TELEGRAM_CHAT_ID', 'TELEGRAM_CHAT_ID=' in content, '缺少 TELEGRAM_CHAT_ID')

    def check_config(self):
        print('\n📦 配置檔案檢查')
        if IS_CI:
            self.ci_skip('CI 環境：跳過配置檢查')
            return
        config_path = ROOT / 'config' / 'vcp_params.py'
        self.check('VCP 參數配置', config_path.exists(), 'vcp_params.py 不存在')

    def check_data(self):
        print('\n📊 數據檔案檢查')
        if IS_CI:
            self.ci_skip('CI 環境：跳過數據檢查')
            return
        self.check('data/ 目錄', DATA_DIR.exists(), 'data/ 目錄不存在')
        stock_list = DATA_DIR / 'sp500_list.csv'
        self.check('sp500_list.csv', stock_list.exists(), 'sp500_list.csv 不存在')

    def check_telegram(self):
        print('\n📱 Telegram 配置檢查')
        if IS_CI:
            token = os.getenv('TELEGRAM_BOT_TOKEN', '')
            chat_id = os.getenv('TELEGRAM_CHAT_ID', '')
            if token and chat_id:
                self.check('CI Telegram 配置', True, '')
            else:
                self.ci_skip('CI 環境：無 Telegram secrets')
            return
        if not ENV_FILE.exists():
            self.check('Telegram 配置', False, '.env 不存在')
            return
        content = ENV_FILE.read_text()
        token = chat_id = ''
        for line in content.splitlines():
            if line.startswith('TELEGRAM_BOT_TOKEN='):
                token = line.split('=', 1)[1].strip()
            if line.startswith('TELEGRAM_CHAT_ID='):
                chat_id = line.split('=', 1)[1].strip()
        self.check('Bot Token 格式', len(token) > 30 and ':' in token, 'Bot Token 格式異常')
        self.check('Chat ID 格式', chat_id.isdigit() and len(chat_id) > 5, 'Chat ID 格式異常')

    def check_syntax(self):
        print('\n🔍 Python 語法檢查')
        scripts_dir = ROOT / 'scripts'
        if scripts_dir.exists():
            py_files = list(scripts_dir.glob('*.py'))
            errors = 0
            for f in py_files:
                try:
                    compile(f.read_text(), str(f), 'exec')
                except SyntaxError:
                    errors += 1
            self.check(f'腳本語法 ({len(py_files)} 個)', errors == 0, f'{errors} 個腳本有語法錯誤')

    def run(self):
        print('=' * 50)
        print('StockEdge 系統健康檢查')
        print(f'時間: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
        print(f'模式: {"CI" if IS_CI else "本地"}')
        print('=' * 50)
        self.check_env()
        self.check_config()
        self.check_data()
        self.check_telegram()
        self.check_syntax()
        print('\n' + '=' * 50)
        print(f'  通過: {self.checks_passed}/{self.checks_total}')
        print(f'  問題: {len(self.issues)} 個')
        print(f'  警告: {len(self.warnings)} 個')
        if self.issues:
            print(f'  ❌ 狀態: 需要修復')
        elif self.warnings:
            print(f'  ⚠️  狀態: 基本健康')
        else:
            print('  ✅ 狀態: 完全健康')
        print('=' * 50)
        return {
            'timestamp': datetime.now().isoformat(),
            'mode': 'CI' if IS_CI else 'local',
            'passed': self.checks_passed,
            'total': self.checks_total,
            'issues': self.issues,
            'warnings': self.warnings,
            'status': 'healthy' if not self.issues and not self.warnings else
                      ('warning' if not self.issues else 'unhealthy'),
        }


def main():
    checker = HealthChecker()
    result = checker.run()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_DIR / 'stockedge_health_report.json'
    with open(report_path, 'w') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f'\n📄 報告: {report_path}')
    sys.exit(1 if result['status'] == 'unhealthy' else 0)


if __name__ == '__main__':
    main()
