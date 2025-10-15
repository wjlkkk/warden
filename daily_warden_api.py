#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日执行的Warden协议API调用脚本
用于调用GAME_PLAY和LOGIN接口
"""

import requests
import json
import logging
from datetime import datetime, timedelta
import time
import os
import sys
import threading
import schedule
import random
from urllib.parse import urlparse

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('warden_api.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

class WardenAPIClient:
    def __init__(self):
        self.base_url = "https://api.app.wardenprotocol.org/api/tokens/activity"
        self.config_file = "warden_config.json"
        self.schedule_file = "warden_schedule.json"
        self.accounts_file = "warden_accounts.json"
        self.proxies_file = "warden_proxies.json"
        self.base_headers = {
            "Origin": "https://app.wardenprotocol.org",
            "Referer": "https://app.wardenprotocol.org/",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Priority": "u=1, i",
            "content-type": "application/json"
        }
        self.scheduler_running = False
        self.scheduler_thread = None
        self.accounts = []
        self.proxies = []
        self.load_config()
        self.load_schedule_config()
        self.load_accounts()
        self.load_proxies()
    
    def load_config(self):
        """加载配置文件"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.base_headers["Authorization"] = config.get("authorization", "")
            else:
                self.base_headers["Authorization"] = ""
        except Exception as e:
            logging.error(f"加载配置文件失败: {str(e)}")
            self.base_headers["Authorization"] = ""
    
    def save_config(self, authorization):
        """保存配置到文件"""
        try:
            config = {"authorization": authorization}
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            self.base_headers["Authorization"] = authorization
            logging.info("配置已保存")
            return True
        except Exception as e:
            logging.error(f"保存配置失败: {str(e)}")
            return False
    
    def check_authorization(self):
        """检查Authorization是否已配置"""
        return bool(self.base_headers.get("Authorization", "").strip())
    
    def load_accounts(self):
        """加载账号配置"""
        try:
            # 优先从txt文件读取
            txt_file = "accounts.txt"
            if os.path.exists(txt_file):
                self.accounts = self.load_accounts_from_txt(txt_file)
                if self.accounts:
                    logging.info(f"从 {txt_file} 加载了 {len(self.accounts)} 个账号")
                    return
            
            # 如果txt文件不存在，从json文件读取
            if os.path.exists(self.accounts_file):
                with open(self.accounts_file, 'r', encoding='utf-8') as f:
                    self.accounts = json.load(f)
            else:
                self.accounts = []
        except Exception as e:
            logging.error(f"加载账号配置失败: {str(e)}")
            self.accounts = []
    
    def load_accounts_from_txt(self, txt_file):
        """从txt文件加载账号"""
        accounts = []
        try:
            with open(txt_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            for i, line in enumerate(lines, 1):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                # 支持多种格式
                if '|' in line:
                    # 格式: name|authorization|user_agent
                    parts = line.split('|')
                    if len(parts) >= 2:
                        name = parts[0].strip()
                        auth = parts[1].strip()
                        ua = parts[2].strip() if len(parts) > 2 else self.base_headers.get('User-Agent', '')
                        
                        if not auth.startswith("Bearer "):
                            auth = "Bearer " + auth
                        
                        accounts.append({
                            "name": name,
                            "authorization": auth,
                            "user_agent": ua
                        })
                elif line.startswith("Bearer ") or "eyJ" in line:
                    # 格式: authorization (使用默认名称)
                    auth = line.strip()
                    if not auth.startswith("Bearer "):
                        auth = "Bearer " + auth
                    
                    accounts.append({
                        "name": f"账号{i}",
                        "authorization": auth,
                        "user_agent": self.base_headers.get('User-Agent', '')
                    })
                else:
                    # 格式: name:authorization
                    if ':' in line:
                        name, auth = line.split(':', 1)
                        auth = auth.strip()
                        if not auth.startswith("Bearer "):
                            auth = "Bearer " + auth
                        
                        accounts.append({
                            "name": name.strip(),
                            "authorization": auth,
                            "user_agent": self.base_headers.get('User-Agent', '')
                        })
            
            return accounts
        except Exception as e:
            logging.error(f"从txt文件加载账号失败: {str(e)}")
            return []
    
    def save_accounts(self):
        """保存账号配置"""
        try:
            with open(self.accounts_file, 'w', encoding='utf-8') as f:
                json.dump(self.accounts, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logging.error(f"保存账号配置失败: {str(e)}")
            return False
    
    def load_proxies(self):
        """加载代理配置"""
        try:
            # 优先从txt文件读取
            txt_file = "proxies.txt"
            if os.path.exists(txt_file):
                self.proxies = self.load_proxies_from_txt(txt_file)
                if self.proxies:
                    logging.info(f"从 {txt_file} 加载了 {len(self.proxies)} 个代理")
                    return
            
            # 如果txt文件不存在，从json文件读取
            if os.path.exists(self.proxies_file):
                with open(self.proxies_file, 'r', encoding='utf-8') as f:
                    self.proxies = json.load(f)
            else:
                self.proxies = []
        except Exception as e:
            logging.error(f"加载代理配置失败: {str(e)}")
            self.proxies = []
    
    def load_proxies_from_txt(self, txt_file):
        """从txt文件加载代理"""
        proxies = []
        try:
            with open(txt_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            for i, line in enumerate(lines, 1):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                # 支持多种格式
                if '|' in line:
                    # 格式: name|url
                    parts = line.split('|')
                    if len(parts) >= 2:
                        name = parts[0].strip()
                        url = parts[1].strip()
                        proxies.append({
                            "name": name,
                            "url": url
                        })
                elif ':' in line and ('http' in line or 'socks' in line):
                    # 格式: url (使用默认名称)
                    url = line.strip()
                    proxies.append({
                        "name": f"代理{i}",
                        "url": url
                    })
                else:
                    # 格式: name:url
                    if ':' in line:
                        name, url = line.split(':', 1)
                        proxies.append({
                            "name": name.strip(),
                            "url": url.strip()
                        })
            
            return proxies
        except Exception as e:
            logging.error(f"从txt文件加载代理失败: {str(e)}")
            return []
    
    def save_proxies(self):
        """保存代理配置"""
        try:
            with open(self.proxies_file, 'w', encoding='utf-8') as f:
                json.dump(self.proxies, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logging.error(f"保存代理配置失败: {str(e)}")
            return False
    
    def get_random_proxy(self):
        """获取随机代理"""
        if not self.proxies:
            return None
        
        proxy = random.choice(self.proxies)
        proxy_url = proxy.get('url', '')
        if not proxy_url:
            return None
        
        try:
            parsed = urlparse(proxy_url)
            if parsed.scheme in ['http', 'https', 'socks5']:
                return {
                    'http': proxy_url,
                    'https': proxy_url
                }
        except Exception as e:
            logging.error(f"解析代理URL失败: {str(e)}")
        
        return None
    
    def get_headers_for_account(self, account):
        """为指定账号获取请求头"""
        headers = self.base_headers.copy()
        if account.get('authorization'):
            headers['Authorization'] = account['authorization']
        if account.get('user_agent'):
            headers['User-Agent'] = account['user_agent']
        return headers
    
    def load_schedule_config(self):
        """加载定时任务配置"""
        try:
            if os.path.exists(self.schedule_file):
                with open(self.schedule_file, 'r', encoding='utf-8') as f:
                    self.schedule_config = json.load(f)
            else:
                self.schedule_config = {
                    "enabled": False,
                    "time": "09:00",
                    "interval_hours": 24,
                    "last_run": None
                }
        except Exception as e:
            logging.error(f"加载定时配置失败: {str(e)}")
            self.schedule_config = {
                "enabled": False,
                "time": "09:00",
                "interval_hours": 24,
                "last_run": None
            }
    
    def save_schedule_config(self):
        """保存定时任务配置"""
        try:
            with open(self.schedule_file, 'w', encoding='utf-8') as f:
                json.dump(self.schedule_config, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logging.error(f"保存定时配置失败: {str(e)}")
            return False
    
    def start_scheduler(self):
        """启动定时任务"""
        if not self.check_authorization():
            print("❌ 请先配置Authorization Token！")
            return False
        
        if self.scheduler_running:
            print("⚠️ 定时任务已在运行中")
            return False
        
        try:
            # 清除之前的任务
            schedule.clear()
            
            # 设置定时任务
            if self.schedule_config["enabled"]:
                time_str = self.schedule_config["time"]
                schedule.every().day.at(time_str).do(self.scheduled_task)
                
                # 启动调度器线程
                self.scheduler_running = True
                self.scheduler_thread = threading.Thread(target=self.run_scheduler, daemon=True)
                self.scheduler_thread.start()
                
                print(f"✅ 定时任务已启动，每日 {time_str} 执行")
                logging.info(f"定时任务已启动，每日 {time_str} 执行")
                return True
            else:
                print("❌ 定时任务未启用")
                return False
                
        except Exception as e:
            print(f"❌ 启动定时任务失败: {str(e)}")
            logging.error(f"启动定时任务失败: {str(e)}")
            return False
    
    def stop_scheduler(self):
        """停止定时任务"""
        if not self.scheduler_running:
            print("⚠️ 定时任务未在运行")
            return False
        
        try:
            self.scheduler_running = False
            schedule.clear()
            print("✅ 定时任务已停止")
            logging.info("定时任务已停止")
            return True
        except Exception as e:
            print(f"❌ 停止定时任务失败: {str(e)}")
            logging.error(f"停止定时任务失败: {str(e)}")
            return False
    
    def run_scheduler(self):
        """运行调度器"""
        while self.scheduler_running:
            try:
                schedule.run_pending()
                time.sleep(60)  # 每分钟检查一次
            except Exception as e:
                logging.error(f"调度器运行错误: {str(e)}")
                time.sleep(60)
    
    def scheduled_task(self):
        """定时执行的任务"""
        try:
            logging.info("=" * 50)
            logging.info("定时任务开始执行")
            logging.info(f"执行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            logging.info("=" * 50)
            
            success = self.run_daily_tasks()
            
            # 更新最后执行时间
            self.schedule_config["last_run"] = datetime.now().isoformat()
            self.save_schedule_config()
            
            if success:
                logging.info("定时任务执行成功")
            else:
                logging.error("定时任务执行失败")
                
        except Exception as e:
            logging.error(f"定时任务执行异常: {str(e)}")
    
    def configure_schedule(self):
        """配置定时任务"""
        print("\n" + "-"*50)
        print("配置定时任务")
        print("-"*50)
        
        # 启用/禁用
        while True:
            enable = input("是否启用定时任务？(y/n): ").strip().lower()
            if enable in ['y', 'yes', 'n', 'no']:
                self.schedule_config["enabled"] = enable in ['y', 'yes']
                break
            print("❌ 请输入 y 或 n")
        
        if not self.schedule_config["enabled"]:
            print("✅ 定时任务已禁用")
            self.save_schedule_config()
            return True
        
        # 设置执行时间
        while True:
            time_input = input("请输入每日执行时间 (格式: HH:MM，如 09:00): ").strip()
            try:
                # 验证时间格式
                datetime.strptime(time_input, "%H:%M")
                self.schedule_config["time"] = time_input
                break
            except ValueError:
                print("❌ 时间格式错误，请使用 HH:MM 格式")
        
        # 保存配置
        if self.save_schedule_config():
            print(f"✅ 定时任务配置成功：每日 {time_input} 执行")
            return True
        else:
            print("❌ 配置保存失败")
            return False
    
    def get_current_timestamp(self):
        """获取当前时间戳（ISO格式）"""
        return datetime.now().isoformat() + "Z"
    
    def call_game_play_api(self, account=None, proxy=None):
        """调用GAME_PLAY接口"""
        try:
            payload = {
                "activityType": "GAME_PLAY",
                "metadata": {
                    "action": "user_game",
                    "timestamp": self.get_current_timestamp()
                }
            }
            
            # 选择请求头和代理
            headers = self.get_headers_for_account(account) if account else self.base_headers
            proxies = proxy if proxy else self.get_random_proxy()
            
            account_name = account.get('name', '默认账号') if account else '默认账号'
            logging.info(f"正在调用GAME_PLAY接口 (账号: {account_name})...")
            
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                proxies=proxies,
                timeout=30
            )
            
            if response.status_code == 200:
                logging.info(f"GAME_PLAY接口调用成功 (账号: {account_name}): {response.status_code}")
                logging.info(f"响应内容: {response.text}")
                return True
            else:
                logging.error(f"GAME_PLAY接口调用失败 (账号: {account_name}): {response.status_code}")
                logging.error(f"错误信息: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            account_name = account.get('name', '默认账号') if account else '默认账号'
            logging.error(f"GAME_PLAY接口请求异常 (账号: {account_name}): {str(e)}")
            return False
        except Exception as e:
            account_name = account.get('name', '默认账号') if account else '默认账号'
            logging.error(f"GAME_PLAY接口调用出现未知错误 (账号: {account_name}): {str(e)}")
            return False
    
    def call_login_api(self, account=None, proxy=None):
        """调用LOGIN接口"""
        try:
            payload = {
                "activityType": "LOGIN",
                "metadata": {
                    "action": "user_login",
                    "timestamp": self.get_current_timestamp(),
                    "source": "privy"
                }
            }
            
            # 选择请求头和代理
            headers = self.get_headers_for_account(account) if account else self.base_headers
            proxies = proxy if proxy else self.get_random_proxy()
            
            account_name = account.get('name', '默认账号') if account else '默认账号'
            logging.info(f"正在调用LOGIN接口 (账号: {account_name})...")
            
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                proxies=proxies,
                timeout=30
            )
            
            if response.status_code == 200:
                logging.info(f"LOGIN接口调用成功 (账号: {account_name}): {response.status_code}")
                logging.info(f"响应内容: {response.text}")
                return True
            else:
                logging.error(f"LOGIN接口调用失败 (账号: {account_name}): {response.status_code}")
                logging.error(f"错误信息: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            account_name = account.get('name', '默认账号') if account else '默认账号'
            logging.error(f"LOGIN接口请求异常 (账号: {account_name}): {str(e)}")
            return False
        except Exception as e:
            account_name = account.get('name', '默认账号') if account else '默认账号'
            logging.error(f"LOGIN接口调用出现未知错误 (账号: {account_name}): {str(e)}")
            return False
    
    def run_daily_tasks(self, use_multi_account=False):
        """执行每日任务"""
        logging.info("=" * 50)
        logging.info("开始执行每日Warden API调用任务")
        logging.info(f"执行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logging.info("=" * 50)
        
        if use_multi_account and self.accounts:
            # 多账号执行
            return self.run_multi_account_tasks()
        else:
            # 单账号执行
            return self.run_single_account_tasks()
    
    def run_single_account_tasks(self):
        """单账号执行任务"""
        # 调用GAME_PLAY接口
        game_play_success = self.call_game_play_api()
        
        # 等待1秒后调用LOGIN接口
        time.sleep(1)
        
        # 调用LOGIN接口
        login_success = self.call_login_api()
        
        # 总结结果
        logging.info("=" * 50)
        logging.info("任务执行完成")
        logging.info(f"GAME_PLAY接口: {'成功' if game_play_success else '失败'}")
        logging.info(f"LOGIN接口: {'成功' if login_success else '失败'}")
        logging.info("=" * 50)
        
        return game_play_success and login_success
    
    def run_multi_account_tasks(self):
        """多账号执行任务"""
        if not self.accounts:
            logging.warning("没有配置账号，使用默认配置执行")
            return self.run_single_account_tasks()
        
        total_accounts = len(self.accounts)
        success_count = 0
        
        logging.info(f"开始执行多账号任务，共 {total_accounts} 个账号")
        
        for i, account in enumerate(self.accounts, 1):
            account_name = account.get('name', f'账号{i}')
            logging.info(f"执行账号 {i}/{total_accounts}: {account_name}")
            
            # 为每个账号获取随机代理
            proxy = self.get_random_proxy()
            proxy_info = f" (代理: {proxy['http'] if proxy else '无'})" if proxy else ""
            logging.info(f"账号 {account_name} 使用代理: {proxy_info}")
            
            # 执行GAME_PLAY接口
            game_play_success = self.call_game_play_api(account, proxy)
            
            # 等待1-3秒
            wait_time = random.uniform(1, 3)
            time.sleep(wait_time)
            
            # 执行LOGIN接口
            login_success = self.call_login_api(account, proxy)
            
            if game_play_success and login_success:
                success_count += 1
                logging.info(f"账号 {account_name} 执行成功")
            else:
                logging.error(f"账号 {account_name} 执行失败")
            
            # 账号间等待2-5秒
            if i < total_accounts:
                wait_time = random.uniform(2, 5)
                logging.info(f"等待 {wait_time:.1f} 秒后执行下一个账号...")
                time.sleep(wait_time)
        
        # 总结结果
        logging.info("=" * 50)
        logging.info("多账号任务执行完成")
        logging.info(f"总账号数: {total_accounts}")
        logging.info(f"成功账号数: {success_count}")
        logging.info(f"成功率: {success_count/total_accounts*100:.1f}%")
        logging.info("=" * 50)
        
        return success_count > 0

def show_menu():
    """显示主菜单"""
    print("\n" + "="*60)
    print("           Warden护肝型脚本-0xWang健林")
    print("="*60)
    print("1. 配置定时任务")
    print("2. 启动定时任务")
    print("3. 停止定时任务")
    print("4. 查看定时任务状态")
    print("5. 立即执行多账号任务")
    print("6. 查看日志文件")
    print("7. 查看文件状态")
    print("8. 创建配置文件模板")
    print("0. 退出程序")
    print("="*60)

def configure_authorization(client):
    """配置Authorization"""
    print("\n" + "-"*50)
    print("配置Authorization Token")
    print("-"*50)
    print("请从浏览器开发者工具中复制完整的Authorization值")
    print("格式示例: Bearer eyJhbGciOiJFUzI1NiIs...")
    print("-"*50)
    
    while True:
        auth_token = input("请输入Authorization Token: ").strip()
        if not auth_token:
            print("❌ Authorization Token不能为空，请重新输入")
            continue
        
        if not auth_token.startswith("Bearer "):
            auth_token = "Bearer " + auth_token
        
        if client.save_config(auth_token):
            print("✅ Authorization配置成功！")
            return True
        else:
            print("❌ 配置保存失败，请重试")
            return False

def show_current_config(client):
    """显示当前配置"""
    print("\n" + "-"*50)
    print("当前配置信息")
    print("-"*50)
    if client.check_authorization():
        auth = client.headers.get("Authorization", "")
        # 只显示前20个字符和后10个字符，中间用...代替
        if len(auth) > 30:
            masked_auth = auth[:20] + "..." + auth[-10:]
        else:
            masked_auth = auth
        print(f"Authorization: {masked_auth}")
        print("✅ 配置完整")
    else:
        print("Authorization: 未配置")
        print("❌ 请先配置Authorization")
    print("-"*50)

def view_logs():
    """查看日志文件"""
    log_file = "warden_api.log"
    if os.path.exists(log_file):
        print(f"\n📄 日志文件内容 ({log_file}):")
        print("-"*50)
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                # 显示最后20行
                for line in lines[-20:]:
                    print(line.rstrip())
        except Exception as e:
            print(f"❌ 读取日志文件失败: {str(e)}")
    else:
        print("❌ 日志文件不存在")

def show_schedule_status(client):
    """显示定时任务状态"""
    print("\n" + "-"*50)
    print("定时任务状态")
    print("-"*50)
    
    status = "运行中" if client.scheduler_running else "已停止"
    print(f"当前状态: {status}")
    print(f"是否启用: {'是' if client.schedule_config.get('enabled', False) else '否'}")
    print(f"执行时间: {client.schedule_config.get('time', '未设置')}")
    
    last_run = client.schedule_config.get('last_run')
    if last_run:
        try:
            last_run_time = datetime.fromisoformat(last_run.replace('Z', '+00:00'))
            print(f"最后执行: {last_run_time.strftime('%Y-%m-%d %H:%M:%S')}")
        except:
            print(f"最后执行: {last_run}")
    else:
        print("最后执行: 从未执行")
    
    print("-"*50)

def manage_accounts(client):
    """管理账号"""
    while True:
        print("\n" + "-"*50)
        print("账号管理")
        print("-"*50)
        print("1. 查看所有账号")
        print("2. 添加账号")
        print("3. 删除账号")
        print("4. 编辑账号")
        print("5. 从txt文件导入账号")
        print("6. 创建账号txt模板")
        print("0. 返回主菜单")
        print("-"*50)
        
        choice = input("请选择操作: ").strip()
        
        if choice == "0":
            break
        elif choice == "1":
            show_accounts(client)
        elif choice == "2":
            add_account(client)
        elif choice == "3":
            delete_account(client)
        elif choice == "4":
            edit_account(client)
        elif choice == "5":
            import_accounts_from_txt(client)
        elif choice == "6":
            create_accounts_template()
        else:
            print("❌ 无效选择")

def show_accounts(client):
    """显示所有账号"""
    print("\n📋 账号列表:")
    print("-"*50)
    if not client.accounts:
        print("暂无账号")
    else:
        for i, account in enumerate(client.accounts, 1):
            name = account.get('name', f'账号{i}')
            auth = account.get('authorization', '')
            ua = account.get('user_agent', '')
            print(f"{i}. {name}")
            print(f"   Authorization: {auth[:20]}..." if len(auth) > 20 else f"   Authorization: {auth}")
            print(f"   User-Agent: {ua[:50]}..." if len(ua) > 50 else f"   User-Agent: {ua}")
            print()

def add_account(client):
    """添加账号"""
    print("\n➕ 添加新账号")
    print("-"*50)
    
    name = input("账号名称: ").strip()
    if not name:
        print("❌ 账号名称不能为空")
        return
    
    authorization = input("Authorization Token: ").strip()
    if not authorization:
        print("❌ Authorization Token不能为空")
        return
    
    if not authorization.startswith("Bearer "):
        authorization = "Bearer " + authorization
    
    user_agent = input("User-Agent (可选，直接回车使用默认): ").strip()
    if not user_agent:
        user_agent = client.base_headers.get('User-Agent', '')
    
    account = {
        "name": name,
        "authorization": authorization,
        "user_agent": user_agent
    }
    
    client.accounts.append(account)
    if client.save_accounts():
        print(f"✅ 账号 {name} 添加成功")
    else:
        print("❌ 保存失败")
        client.accounts.pop()  # 回滚

def delete_account(client):
    """删除账号"""
    if not client.accounts:
        print("❌ 没有账号可删除")
        return
    
    show_accounts(client)
    try:
        index = int(input("请输入要删除的账号编号: ")) - 1
        if 0 <= index < len(client.accounts):
            account = client.accounts[index]
            confirm = input(f"确认删除账号 '{account['name']}'? (y/n): ").strip().lower()
            if confirm in ['y', 'yes']:
                client.accounts.pop(index)
                if client.save_accounts():
                    print(f"✅ 账号 '{account['name']}' 删除成功")
                else:
                    print("❌ 保存失败")
                    client.accounts.insert(index, account)  # 回滚
            else:
                print("取消删除")
        else:
            print("❌ 无效的账号编号")
    except ValueError:
        print("❌ 请输入有效的数字")

def edit_account(client):
    """编辑账号"""
    if not client.accounts:
        print("❌ 没有账号可编辑")
        return
    
    show_accounts(client)
    try:
        index = int(input("请输入要编辑的账号编号: ")) - 1
        if 0 <= index < len(client.accounts):
            account = client.accounts[index]
            print(f"\n编辑账号: {account['name']}")
            
            new_name = input(f"新名称 (当前: {account['name']}): ").strip()
            if new_name:
                account['name'] = new_name
            
            new_auth = input(f"新Authorization (当前: {account['authorization'][:20]}...): ").strip()
            if new_auth:
                if not new_auth.startswith("Bearer "):
                    new_auth = "Bearer " + new_auth
                account['authorization'] = new_auth
            
            new_ua = input(f"新User-Agent (当前: {account['user_agent'][:30]}...): ").strip()
            if new_ua:
                account['user_agent'] = new_ua
            
            if client.save_accounts():
                print(f"✅ 账号编辑成功")
            else:
                print("❌ 保存失败")
        else:
            print("❌ 无效的账号编号")
    except ValueError:
        print("❌ 请输入有效的数字")

def manage_proxies(client):
    """管理代理"""
    while True:
        print("\n" + "-"*50)
        print("代理管理")
        print("-"*50)
        print("1. 查看所有代理")
        print("2. 添加代理")
        print("3. 删除代理")
        print("4. 测试代理")
        print("5. 从txt文件导入代理")
        print("6. 创建代理txt模板")
        print("0. 返回主菜单")
        print("-"*50)
        
        choice = input("请选择操作: ").strip()
        
        if choice == "0":
            break
        elif choice == "1":
            show_proxies(client)
        elif choice == "2":
            add_proxy(client)
        elif choice == "3":
            delete_proxy(client)
        elif choice == "4":
            test_proxy(client)
        elif choice == "5":
            import_proxies_from_txt(client)
        elif choice == "6":
            create_proxies_template()
        else:
            print("❌ 无效选择")

def show_proxies(client):
    """显示所有代理"""
    print("\n🌐 代理列表:")
    print("-"*50)
    if not client.proxies:
        print("暂无代理")
    else:
        for i, proxy in enumerate(client.proxies, 1):
            name = proxy.get('name', f'代理{i}')
            url = proxy.get('url', '')
            print(f"{i}. {name}")
            print(f"   URL: {url}")
            print()

def add_proxy(client):
    """添加代理"""
    print("\n➕ 添加新代理")
    print("-"*50)
    
    name = input("代理名称: ").strip()
    if not name:
        print("❌ 代理名称不能为空")
        return
    
    url = input("代理URL (格式: http://ip:port 或 socks5://ip:port): ").strip()
    if not url:
        print("❌ 代理URL不能为空")
        return
    
    proxy = {
        "name": name,
        "url": url
    }
    
    client.proxies.append(proxy)
    if client.save_proxies():
        print(f"✅ 代理 {name} 添加成功")
    else:
        print("❌ 保存失败")
        client.proxies.pop()  # 回滚

def delete_proxy(client):
    """删除代理"""
    if not client.proxies:
        print("❌ 没有代理可删除")
        return
    
    show_proxies(client)
    try:
        index = int(input("请输入要删除的代理编号: ")) - 1
        if 0 <= index < len(client.proxies):
            proxy = client.proxies[index]
            confirm = input(f"确认删除代理 '{proxy['name']}'? (y/n): ").strip().lower()
            if confirm in ['y', 'yes']:
                client.proxies.pop(index)
                if client.save_proxies():
                    print(f"✅ 代理 '{proxy['name']}' 删除成功")
                else:
                    print("❌ 保存失败")
                    client.proxies.insert(index, proxy)  # 回滚
            else:
                print("取消删除")
        else:
            print("❌ 无效的代理编号")
    except ValueError:
        print("❌ 请输入有效的数字")

def test_proxy(client):
    """测试代理"""
    if not client.proxies:
        print("❌ 没有代理可测试")
        return
    
    show_proxies(client)
    try:
        index = int(input("请输入要测试的代理编号: ")) - 1
        if 0 <= index < len(client.proxies):
            proxy = client.proxies[index]
            print(f"\n🧪 测试代理: {proxy['name']}")
            
            proxy_config = client.get_random_proxy()
            if proxy_config:
                try:
                    response = requests.get("https://httpbin.org/ip", 
                                          proxies=proxy_config, 
                                          timeout=10)
                    if response.status_code == 200:
                        result = response.json()
                        print(f"✅ 代理测试成功")
                        print(f"IP地址: {result.get('origin', '未知')}")
                    else:
                        print(f"❌ 代理测试失败: {response.status_code}")
                except Exception as e:
                    print(f"❌ 代理测试失败: {str(e)}")
            else:
                print("❌ 代理配置无效")
        else:
            print("❌ 无效的代理编号")
    except ValueError:
        print("❌ 请输入有效的数字")

def import_accounts_from_txt(client):
    """从txt文件导入账号"""
    txt_file = "accounts.txt"
    if not os.path.exists(txt_file):
        print(f"❌ 文件 {txt_file} 不存在")
        print("请先创建 accounts.txt 文件，或使用选项6创建模板")
        return
    
    print(f"\n📥 从 {txt_file} 导入账号...")
    accounts = client.load_accounts_from_txt(txt_file)
    
    if accounts:
        print(f"✅ 成功导入 {len(accounts)} 个账号")
        client.accounts = accounts
        if client.save_accounts():
            print("✅ 账号配置已保存")
        else:
            print("❌ 保存配置失败")
    else:
        print("❌ 没有找到有效的账号配置")

def create_accounts_template():
    """创建账号txt模板"""
    template_content = """# 账号配置文件 - accounts.txt
# 支持多种格式，每行一个账号
# 以 # 开头的行为注释，会被忽略

# 格式1: 账号名称|Authorization Token|User-Agent (可选)
账号1|Bearer eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6InhDMXpOVFR1UGFiNE9sZFF3MXdGUTJkNktQSFBqbk1aY0hXYldINlJJOXMifQ.eyJzaWQiOiJjbWdrYmZhb24wMDhwam0wZGIyNzl5aW91IiwiaXNzIjoicHJpdnkuaW8iLCJpYXQiOjE3NjA1NDIxMjgsImF1ZCI6ImNtN2YwMGs1YzAydGliZWwwbTRvOXRkeTEiLCJzdWIiOiJkaWQ6cHJpdnk6Y21jNGIzMHkwMDAwcGw0MG41c3JjczB5eSIsImV4cCI6MTc2MDU0NTcyN30.5IlUTWzPK51m6sohS_gRowYSpVSGVAZnXHL8lktDIb9eB7JsHLg70W1GYMDdjYEoUf1BY-FQBbgmfD5VWJ70gQ|Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36

# 格式2: 账号名称:Authorization Token
账号2:Bearer eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6InhDMXpOVFR1UGFiNE9sZFF3MXdGUTJkNktQSFBqbk1aY0hXYldINlJJOXMifQ.eyJzaWQiOiJjbWdrYmZhb24wMDhwam0wZGIyNzl5aW91IiwiaXNzIjoicHJpdnkuaW8iLCJpYXQiOjE3NjA1NDIxMjgsImF1ZCI6ImNtN2YwMGs1YzAydGliZWwwbTRvOXRkeTEiLCJzdWIiOiJkaWQ6cHJpdnk6Y21jNGIzMHkwMDAwcGw0MG41c3JjczB5eSIsImV4cCI6MTc2MDU0NTcyN30.5IlUTWzPK51m6sohS_gRowYSpVSGVAZnXHL8lktDIb9eB7JsHLg70W1GYMDdjYEoUf1BY-FQBbgmfD5VWJ70gQ

# 格式3: 仅Authorization Token (自动生成账号名称)
Bearer eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6InhDMXpOVFR1UGFiNE9sZFF3MXdGUTJkNktQSFBqbk1aY0hXYldINlJJOXMifQ.eyJzaWQiOiJjbWdrYmZhb24wMDhwam0wZGIyNzl5aW91IiwiaXNzIjoicHJpdnkuaW8iLCJpYXQiOjE3NjA1NDIxMjgsImF1ZCI6ImNtN2YwMGs1YzAydGliZWwwbTRvOXRkeTEiLCJzdWIiOiJkaWQ6cHJpdnk6Y21jNGIzMHkwMDAwcGw0MG41c3JjczB5eSIsImV4cCI6MTc2MDU0NTcyN30.5IlUTWzPK51m6sohS_gRowYSpVSGVAZnXHL8lktDIb9eB7JsHLg70W1GYMDdjYEoUf1BY-FQBbgmfD5VWJ70gQ

# 格式4: 仅Token (不带Bearer前缀，会自动添加)
eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6InhDMXpOVFR1UGFiNE9sZFF3MXdGUTJkNktQSFBqbk1aY0hXYldINlJJOXMifQ.eyJzaWQiOiJjbWdrYmZhb24wMDhwam0wZGIyNzl5aW91IiwiaXNzIjoicHJpdnkuaW8iLCJpYXQiOjE3NjA1NDIxMjgsImF1ZCI6ImNtN2YwMGs1YzAydGliZWwwbTRvOXRkeTEiLCJzdWIiOiJkaWQ6cHJpdnk6Y21jNGIzMHkwMDAwcGw0MG41c3JjczB5eSIsImV4cCI6MTc2MDU0NTcyN30.5IlUTWzPK51m6sohS_gRowYSpVSGVAZnXHL8lktDIb9eB7JsHLg70W1GYMDdjYEoUf1BY-FQBbgmfD5VWJ70gQ
"""
    
    try:
        with open("accounts.txt", 'w', encoding='utf-8') as f:
            f.write(template_content)
        print("✅ 账号模板文件已创建: accounts.txt")
        print("📝 请编辑 accounts.txt 文件，添加您的账号信息")
    except Exception as e:
        print(f"❌ 创建模板文件失败: {str(e)}")

def import_proxies_from_txt(client):
    """从txt文件导入代理"""
    txt_file = "proxies.txt"
    if not os.path.exists(txt_file):
        print(f"❌ 文件 {txt_file} 不存在")
        print("请先创建 proxies.txt 文件，或使用选项6创建模板")
        return
    
    print(f"\n📥 从 {txt_file} 导入代理...")
    proxies = client.load_proxies_from_txt(txt_file)
    
    if proxies:
        print(f"✅ 成功导入 {len(proxies)} 个代理")
        client.proxies = proxies
        if client.save_proxies():
            print("✅ 代理配置已保存")
        else:
            print("❌ 保存配置失败")
    else:
        print("❌ 没有找到有效的代理配置")

def create_proxies_template():
    """创建代理txt模板"""
    template_content = """# 代理配置文件 - proxies.txt
# 支持多种格式，每行一个代理
# 以 # 开头的行为注释，会被忽略

# 格式1: 代理名称|代理URL
代理1|http://127.0.0.1:8080
代理2|socks5://127.0.0.1:1080

# 格式2: 代理名称:代理URL
代理3:http://username:password@proxy.example.com:8080
代理4|socks5://127.0.0.1:1080

# 格式3: 仅代理URL (自动生成代理名称)
http://127.0.0.1:8080
socks5://127.0.0.1:1080
http://username:password@proxy.example.com:8080

# 支持的代理类型:
# - HTTP代理: http://ip:port
# - HTTPS代理: https://ip:port  
# - SOCKS5代理: socks5://ip:port
# - 带认证的代理: http://username:password@ip:port
"""
    
    try:
        with open("proxies.txt", 'w', encoding='utf-8') as f:
            f.write(template_content)
        print("✅ 代理模板文件已创建: proxies.txt")
        print("📝 请编辑 proxies.txt 文件，添加您的代理信息")
    except Exception as e:
        print(f"❌ 创建模板文件失败: {str(e)}")

def show_file_status(client):
    """显示文件状态"""
    print("\n" + "-"*50)
    print("文件状态检查")
    print("-"*50)
    
    # 检查账号文件
    accounts_txt = "accounts.txt"
    accounts_json = "warden_accounts.json"
    
    if os.path.exists(accounts_txt):
        try:
            accounts = client.load_accounts_from_txt(accounts_txt)
            print(f"✅ {accounts_txt}: 找到 {len(accounts)} 个账号")
        except Exception as e:
            print(f"❌ {accounts_txt}: 读取失败 - {str(e)}")
    else:
        print(f"⚠️ {accounts_txt}: 文件不存在")
    
    if os.path.exists(accounts_json):
        print(f"✅ {accounts_json}: 存在")
    else:
        print(f"⚠️ {accounts_json}: 不存在")
    
    # 检查代理文件
    proxies_txt = "proxies.txt"
    proxies_json = "warden_proxies.json"
    
    if os.path.exists(proxies_txt):
        try:
            proxies = client.load_proxies_from_txt(proxies_txt)
            print(f"✅ {proxies_txt}: 找到 {len(proxies)} 个代理")
        except Exception as e:
            print(f"❌ {proxies_txt}: 读取失败 - {str(e)}")
    else:
        print(f"⚠️ {proxies_txt}: 文件不存在")
    
    if os.path.exists(proxies_json):
        print(f"✅ {proxies_json}: 存在")
    else:
        print(f"⚠️ {proxies_json}: 不存在")
    
    # 检查其他配置文件
    config_files = [
        "warden_config.json",
        "warden_schedule.json",
        "warden_api.log"
    ]
    
    for file in config_files:
        if os.path.exists(file):
            print(f"✅ {file}: 存在")
        else:
            print(f"⚠️ {file}: 不存在")
    
    print("-"*50)
    print("💡 提示：如果缺少配置文件，请使用选项8创建模板")

def create_config_templates():
    """创建所有配置文件模板"""
    print("\n" + "-"*50)
    print("创建配置文件模板")
    print("-"*50)
    
    # 创建账号模板
    create_accounts_template()
    print()
    
    # 创建代理模板
    create_proxies_template()
    print()
    
    # 创建定时任务配置
    if not os.path.exists("warden_schedule.json"):
        try:
            schedule_config = {
                "enabled": False,
                "time": "09:00",
                "interval_hours": 24,
                "last_run": None
            }
            with open("warden_schedule.json", 'w', encoding='utf-8') as f:
                json.dump(schedule_config, f, ensure_ascii=False, indent=2)
            print("✅ 定时任务配置文件已创建: warden_schedule.json")
        except Exception as e:
            print(f"❌ 创建定时任务配置失败: {str(e)}")
    
    print("\n📝 使用说明：")
    print("1. 编辑 accounts.txt 文件，添加您的账号信息")
    print("2. 编辑 proxies.txt 文件，添加您的代理信息（可选）")
    print("3. 运行程序，选择选项1配置定时任务")
    print("4. 选择选项2启动定时任务")

def main():
    """主函数"""
    client = WardenAPIClient()
    
    while True:
        show_menu()
        
        try:
            choice = input("\n请选择操作 (0-8): ").strip()
            
            if choice == "0":
                print("\n👋 感谢使用，再见！")
                break
            elif choice == "1":
                client.configure_schedule()
                input("按回车键继续...")
            elif choice == "2":
                client.start_scheduler()
                input("按回车键继续...")
            elif choice == "3":
                client.stop_scheduler()
                input("按回车键继续...")
            elif choice == "4":
                show_schedule_status(client)
                input("按回车键继续...")
            elif choice == "5":
                if not client.accounts:
                    print("\n❌ 没有找到账号配置！")
                    print("请确保 accounts.txt 文件存在并包含有效的账号信息")
                    print("或使用选项8创建配置文件模板")
                    input("按回车键继续...")
                    continue
                print("\n🚀 开始执行多账号任务...")
                success = client.run_daily_tasks(use_multi_account=True)
                if success:
                    print("✅ 多账号任务执行成功")
                else:
                    print("❌ 多账号任务执行失败")
                input("按回车键继续...")
            elif choice == "6":
                view_logs()
                input("按回车键继续...")
            elif choice == "7":
                show_file_status(client)
                input("按回车键继续...")
            elif choice == "8":
                create_config_templates()
                input("按回车键继续...")
            else:
                print("❌ 无效选择，请输入0-8之间的数字")
                input("按回车键继续...")
                
        except KeyboardInterrupt:
            print("\n\n👋 程序被用户中断，再见！")
            break
        except Exception as e:
            print(f"\n❌ 发生错误: {str(e)}")
            input("按回车键继续...")

if __name__ == "__main__":
    main()
