# chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
# https://dxpx.uestc.edu.cn/
# https://dxpx.uestc.edu.cn/jjfz/lesson
"""
积极分子自动刷课脚本 v3 激进版 (2026)
超激进: 播放15秒 → 直接跳到末尾触发ended → 服务器记录完成
  原理: 心跳每30秒上报一次,我们在心跳触发前就跳到结尾
        心跳定时器在ended时被clearInterval清除,永不触发
        服务器完全没有两次心跳对比,无法检测"跳跃"
        火狐手动拖进度条到末尾已验证有效,本脚本自动化此操作
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
import time
import os


class Main:
    def __init__(self):
        self.base_url = 'https://dxpx.uestc.edu.cn/jjfz/lesson'
        self.option = Options()
        self.option.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
        driver_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chromedriver.exe')
        try:
            self.wd = webdriver.Chrome(service=Service(driver_path), options=self.option)
        except Exception:
            print("\n错误: 无法连接到Chrome调试端口！")
            print("请先运行: chrome.exe --remote-debugging-port=9222 --user-data-dir=\"D:/selenium_test\"")
            print("然后在浏览器中登录网站并进入课程页面,再运行本脚本。")
            raise
        self.wd.implicitly_wait(5)
        self._completed_sidebar_hrefs = set()

    # ====== 弹窗 ======
    def click_if_exists(self, selector, label=""):
        try:
            el = self.wd.find_element(By.CSS_SELECTOR, selector)
            if el.is_displayed():
                el.click()
                if label: print(f"  [{label}]")
                time.sleep(0.5)
                return True
        except Exception:
            pass
        return False

    def handle_all_popups(self):
        """播放中的弹窗(首次提示、5分钟暂停)"""
        self.click_if_exists('a.public_submit')
        self.click_if_exists('a.public_cancel')

    # ====== 播放页核心 ======
    def _click_play_button(self):
        """先关首次弹窗,再点播放三角键"""
        self.click_if_exists('a.public_submit', '首次提示')
        for sel in ['button.plyr__control--overlaid',
                     'button[data-plyr="play"]',
                     '.plyr__control--overlaid']:
            try:
                el = self.wd.find_element(By.CSS_SELECTOR, sel)
                if el.is_displayed():
                    el.click()
                    print("  已点击播放键")
                    time.sleep(1)
                    return True
            except Exception:
                pass
        return False

    def _inject_ended_detector(self):
        self.wd.execute_script("""
            window.__videoDone = false;
            var v = document.getElementById('video');
            if (v) {
                if (v.ended || v.currentTime >= v.duration - 0.5) {
                    window.__videoDone = true;
                }
                v.addEventListener('ended', function() {
                    window.__videoDone = true;
                });
            }
        """)

    def _seek_to_end_and_wait(self, title=""):
        """
        激进策略:
        1. 播15秒让系统有记录(但不超过30秒心跳)
        2. 跳到视频末尾(duration - 0.1)
        3. 等待ended事件触发 → 定时器被clear → 服务器记录完成
        """
        print(f"  激进快进: {title}")
        if self.wd.execute_script("return window.__videoDone;"):
            print("  已完成,跳过")
            return

        self.wd.implicitly_wait(0)

        # 获取视频时长
        dur = 0
        try:
            dur = self.wd.execute_script(
                "var v=document.getElementById('video');return v?v.duration:0;")
            dur = int(dur) if dur else 0
        except Exception:
            pass
        if not dur:
            try:
                spans = self.wd.find_elements(By.CSS_SELECTOR, '.video_lists li span')
                if spans:
                    p = spans[0].text.strip().split(':')
                    if len(p) == 3: dur = int(p[0])*3600+int(p[1])*60+int(p[2])
                    elif len(p) == 2: dur = int(p[0])*60+int(p[1])
            except Exception:
                pass
        if not dur: dur = 600
        print(f"  总时长: {dur//60:02d}:{dur%60:02d}")

        # 阶段1: 正常播放15秒(给予合理"观看时间",但不触30秒心跳)
        print("  播放15秒建立基线...")
        for _ in range(15):
            self.handle_all_popups()
            if self.wd.execute_script("return window.__videoDone;"):
                print("\n  [ended] 播放已提前完成")
                return
            time.sleep(1)

        # 阶段2: 直接跳到末尾(火狐拖进度条已验证此方式有效)
        print("  跳到末尾...")
        try:
            v = self.wd.find_element(By.CSS_SELECTOR, 'video#video')
            self.wd.execute_script(
                f"arguments[0].currentTime = arguments[0].duration - 0.1;", v)
        except Exception as e:
            print(f"  跳转失败: {e}")
            return

        # 阶段3: 等待ended触发(最多等10秒)
        for _ in range(10):
            self.handle_all_popups()
            if self.wd.execute_script("return window.__videoDone;"):
                print("\n  [ended] 播放完成!")
                return
            time.sleep(1)

        # 超时后备: 通过时间检测
        for _ in range(10):
            if self.wd.execute_script("return window.__videoDone;"):
                print("\n  [ended] 完成!")
                return
            time.sleep(2)

    def _build_queue(self):
        """从当前页面侧边栏构建待播队列href列表"""
        queue = []
        items = self.wd.find_elements(By.CSS_SELECTOR, '.video_lists ul li')
        for item in items:
            try:
                link = item.find_element(By.CSS_SELECTOR, 'a')
                href = link.get_attribute('href') or ''
                style = link.get_attribute('style') or ''
                if 'color:red' in style or 'color: red' in style:
                    self._completed_sidebar_hrefs.add(href)
                    continue
                if href in self._completed_sidebar_hrefs:
                    continue
                title = link.text.strip()
                dur = ''
                try:
                    dur = item.find_element(By.CSS_SELECTOR, 'span').text.strip()
                except Exception:
                    pass
                queue.append((href, title, dur))
            except Exception:
                pass
        return queue

    def _process_play_page(self):
        """构建队列后用wd.get(url)逐个播放"""
        queue = self._build_queue()
        total = len(queue)
        print(f"  侧边栏共{total}个待处理视频")

        for idx, (href, title, dur) in enumerate(queue):
            print(f"\n  [{idx+1}/{total}] {title} ({dur})")
            self._completed_sidebar_hrefs.add(href)
            self.wd.get(href)
            time.sleep(2)
            self._inject_ended_detector()
            self._click_play_button()
            self._seek_to_end_and_wait(title)

        self.wd.implicitly_wait(5)
        print("  侧边栏全部完成!")

    # ====== 课程列表 ======
    def _enter_play_page_from_item(self, item):
        sub_links = item.find_elements(By.CSS_SELECTOR, 'div.lesson1_a dl dd a')
        sub_links = [a for a in sub_links if a.is_displayed()]
        if sub_links:
            sub_links[0].click()
            time.sleep(2)
            self.dismiss_overlay()
            self._process_play_page()
            self.wd.back()
            time.sleep(2)
            self.dismiss_overlay()
        else:
            try:
                link = item.find_element(By.CSS_SELECTOR, 'div.l_list_right > h2 > a')
            except Exception:
                link = item.find_element(By.CSS_SELECTOR, 'a.lesson1_img')
            href = link.get_attribute('href')
            if href:
                self.wd.get(href)
            else:
                link.click()
            time.sleep(2)
            self.dismiss_overlay()
            self._process_play_page()
            self.wd.back()
            time.sleep(2)
            self.dismiss_overlay()

    def dismiss_overlay(self):
        try:
            self.wd.execute_script("""
                var m = document.querySelector('.public_mask');
                if(m) m.remove();
                ['.public_cont','.public_cont1'].forEach(function(s){
                    var e = document.querySelector(s);
                    if(e) e.remove();
                });
            """)
        except Exception:
            pass

    def process_items_on_page(self):
        for btn in self.wd.find_elements(By.CSS_SELECTOR, '.sub_key_click'):
            try: btn.click(); time.sleep(0.3)
            except Exception: pass
        items = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson1_lists ul > li')
        print(f"  当前页共{len(items)}个条目")
        for i in range(len(items)):
            items = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson1_lists ul > li')
            if i >= len(items): break
            item = items[i]
            if item.find_elements(By.CSS_SELECTOR, '.lesson_pass'):
                try:
                    t = item.find_element(By.CSS_SELECTOR, 'h2 a').get_attribute('title')
                except Exception:
                    t = f"条目{i+1}"
                print(f"  [{i+1}/{len(items)}] {t} - 已完成,跳过")
                continue
            for btn in self.wd.find_elements(By.CSS_SELECTOR, '.sub_key_click'):
                try:
                    p = btn.find_element(By.XPATH, './ancestor::li')
                    if p.find_elements(By.CSS_SELECTOR, 'div.lesson1_a.hidden'):
                        btn.click(); time.sleep(0.3)
                except Exception: pass
            try:
                t = item.find_element(By.CSS_SELECTOR, 'h2 a').get_attribute('title')
            except Exception:
                t = f"条目{i+1}"
            print(f"\n  [{i+1}/{len(items)}] {t}")
            self._enter_play_page_from_item(item)

    def go_next_page(self):
        try:
            n = self.wd.find_element(By.LINK_TEXT, "下一页")
            if n.is_displayed(): n.click(); time.sleep(2); return True
        except Exception: pass
        return False

    def process_all_pages(self):
        pg = 1
        while True:
            print(f"\n--- 第{pg}页 ---")
            self.process_items_on_page()
            if not self.go_next_page(): break
            pg += 1
        print(f"  共{pg}页")

    # ====== 主流程 ======
    def run(self):
        self.wd.get(self.base_url)
        time.sleep(2)
        self.dismiss_overlay()
        btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
        total = len(btns)
        print(f"===== 共{total}门课程 =====")
        for li in range(total):
            self.wd.get(self.base_url)
            time.sleep(2)
            btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
            if li >= len(btns): continue
            try:
                name = (btns[li].find_element(By.XPATH, '../../..')
                        .find_element(By.CSS_SELECTOR, 'h2').text)
            except Exception:
                name = f"课程{li+1}"
            print(f"\n{'='*50}")
            print(f"课程 {li+1}/{total}: {name}")
            print(f"{'='*50}")
            btns[li].click()
            time.sleep(2)
            self.dismiss_overlay()
            time.sleep(1)
            try:
                tab = self.wd.find_element(By.CSS_SELECTOR, 'div.lesson1_right a[href*="required=1"]')
                if tab.is_displayed(): tab.click(); time.sleep(2); print("已切换到'必修'")
            except Exception:
                print("未找到必修Tab")
            self.dismiss_overlay()
            self.process_all_pages()
            print(f"\n>>> 课程{li+1}/{total} 完成!")
        print("\n===== 全部课程学习完成! =====")


if __name__ == '__main__':
    m = Main()
    m.run()
