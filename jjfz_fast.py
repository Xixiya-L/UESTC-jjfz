# chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
# https://dxpx.uestc.edu.cn/
# https://dxpx.uestc.edu.cn/jjfz/lesson
"""
积极分子自动刷课脚本 v3 快速版 (2026)
核心: 侧边栏直接跳转 + 渐进式快进
  课程列表 → 精品课程页 → 点击条目 → 播放页 → 侧边栏逐个快进 → 返回
快进策略: 播放30s建心跳 → JS跳90s → 播20s → 再跳 → 最后2分钟正常播完
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
import time
import os


class Main:
    JUMP_SECONDS = 90
    PLAY_BEFORE_JUMP = 30
    PLAY_AFTER_JUMP = 20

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
        # 记录本次会话已完成视频的链接href,替代依赖页面color:red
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
        """播放中的弹窗: 允许所有按钮(首次提示'我知道了'、5分钟暂停'继续')"""
        self.click_if_exists('a.public_submit')
        self.click_if_exists('a.public_cancel')

    def dismiss_overlay(self):
        """只从DOM移除遮罩不点击按钮"""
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

    def dismiss_after_ended(self):
        """视频播完: 绝不点击按钮(防止触发reload)"""
        time.sleep(1)
        self.dismiss_overlay()
        self.wd.implicitly_wait(5)

    # ====== 播放页核心 ======
    def _click_play_button(self):
        """先关首次弹窗,再点播放三角键"""
        # 首次播放会弹出"您需要完整观看一遍课程视频",关闭它是安全的
        self.click_if_exists('a.public_submit', '首次提示弹窗')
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
        """注入JS: 监听ended + 拦截reload"""
        self.wd.execute_script("""
            try {
                Object.defineProperty(window.location, 'reload', {
                    value: function() { console.log('[脚本] 拦截reload'); },
                    writable: false
                });
            } catch(e) {
                window.location.reload = function() {};
            }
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

    def _wait_for_video_fast(self, title=""):
        """快速观看: 渐进式快进"""
        print(f"  快速观看: {title}")
        if self.wd.execute_script("return window.__videoDone;"):
            print("  已完成,跳过")
            self.dismiss_after_ended()
            return

        dur = self._get_duration()
        print(f"  总时长: {self._fmt(dur)}")
        self.wd.implicitly_wait(0)

        # 阶段1: 正常播放建立心跳
        print("  阶段1: 建立心跳...")
        for _ in range(self.PLAY_BEFORE_JUMP):
            self.handle_all_popups()
            if self.wd.execute_script("return window.__videoDone;"):
                print("\n  [ended] 完成!")
                self.dismiss_after_ended()
                return
            time.sleep(1)

        # 阶段2: 渐进跳跃
        jumped = 0
        while True:
            self.handle_all_popups()
            if self.wd.execute_script("return window.__videoDone;"):
                print("\n  [ended] 完成!")
                self.dismiss_after_ended()
                return

            try:
                rem = self.wd.find_element(By.CSS_SELECTOR, 'div[aria-label="Current time"]')
                rem_sec = self._parse_time(rem.get_attribute("innerText").replace('-', ''))
            except Exception:
                rem_sec = 0

            if rem_sec <= 180:
                print(f"\n  阶段3: 剩余{self._fmt(rem_sec)},正常播完")
                self._play_to_end()
                return

            jump = min(self.JUMP_SECONDS, rem_sec - 120)
            jumped += jump
            new_time = dur - rem_sec + jump
            try:
                v = self.wd.find_element(By.CSS_SELECTOR, 'video#video')
                self.wd.execute_script(f"arguments[0].currentTime={new_time};", v)
                print(f"\r  跳至 {self._fmt(new_time)}/{self._fmt(dur)} (已跳{self._fmt(jumped)})", end='')
            except Exception as e:
                print(f"\n  跳跃失败: {e}")
                self._play_to_end()
                return

            for _ in range(self.PLAY_AFTER_JUMP):
                self.handle_all_popups()
                if self.wd.execute_script("return window.__videoDone;"):
                    print("\n  [ended] 完成!")
                    self.dismiss_after_ended()
                    return
                time.sleep(1)

    def _play_to_end(self):
        """正常播放直到ended"""
        lt = ""
        sc = 0
        while True:
            self.handle_all_popups()
            if self.wd.execute_script("return window.__videoDone;"):
                print("\n  [ended] 完成!")
                self.dismiss_after_ended()
                return
            try:
                el = self.wd.find_element(By.CSS_SELECTOR, 'div[aria-label="Current time"]')
                t = el.get_attribute("innerText").replace('-', '')
                if t != lt:
                    print(f"\r  剩余: {t}", end='')
                    lt = t; sc = 0
                else:
                    sc += 1
                if t == "00:00":
                    print("\n  [时间] 完成!")
                    self.dismiss_after_ended()
                    return
            except Exception:
                pass
            if sc > 10:
                try:
                    b = self.wd.find_element(By.CSS_SELECTOR, 'button[aria-label="Play"]')
                    if b.is_displayed(): b.click()
                except Exception:
                    pass
                sc = 0
            time.sleep(2)

    def _get_duration(self):
        try:
            d = self.wd.execute_script("var v=document.getElementById('video');return v?v.duration:0;")
            if d: return int(d)
        except Exception:
            pass
        try:
            spans = self.wd.find_elements(By.CSS_SELECTOR, '.video_lists li span')
            if spans: return self._parse_time(spans[0].text.strip())
        except Exception:
            pass
        return 1800

    def _get_next_sidebar_video(self):
        """侧边栏: 找下一个未完成视频(同时检查color:red和本地已记录)"""
        items = self.wd.find_elements(By.CSS_SELECTOR, '.video_lists ul li')
        for i, item in enumerate(items):
            try:
                link = item.find_element(By.CSS_SELECTOR, 'a')
                href = link.get_attribute('href') or ''
                style = link.get_attribute('style') or ''
                color_red = 'color:red' in style or 'color: red' in style
                # 排除: 页面标记已完成 OR 本会话已播放过
                if color_red or href in self._completed_sidebar_hrefs:
                    continue
                return i, item, link
            except Exception:
                pass
        return -1, None, None

    def _process_play_page(self):
        """侧边栏循环: 逐个完成视频"""
        items = self.wd.find_elements(By.CSS_SELECTOR, '.video_lists ul li')
        total = len(items)
        print(f"  侧边栏共{total}个视频")
        # 统计初始已完成
        done_init = sum(
            1 for item in items
            if 'color:red' in (item.find_element(By.CSS_SELECTOR, 'a').get_attribute('style') or '')
            or item.find_element(By.CSS_SELECTOR, 'a').get_attribute('href') in self._completed_sidebar_hrefs
        )
        print(f"  已完成: {done_init}/{total}")

        # 预填充已完成的href到本地集合
        for item in items:
            try:
                link = item.find_element(By.CSS_SELECTOR, 'a')
                href = link.get_attribute('href') or ''
                style = link.get_attribute('style') or ''
                if 'color:red' in style or 'color: red' in style:
                    self._completed_sidebar_hrefs.add(href)
            except Exception:
                pass

        while True:
            idx, item, link = self._get_next_sidebar_video()
            if idx < 0:
                print("  侧边栏全部完成!")
                break

            title = link.text.strip()
            href = link.get_attribute('href') or ''
            dur = ''
            try:
                dur = item.find_element(By.CSS_SELECTOR, 'span').text.strip()
            except Exception:
                pass
            print(f"\n  [{idx+1}/{total}] {title} ({dur})")

            # 点击侧边栏链接进入该视频
            self.wd.execute_script("""
                var el = arguments[0];
                el.scrollIntoView({block: 'center'});
            """, link)
            time.sleep(0.3)
            self.wd.execute_script("arguments[0].click();", link)
            time.sleep(2)
            self._inject_ended_detector()
            self._click_play_button()

            # 先记录已处理,防止播放失败时重复
            self._completed_sidebar_hrefs.add(href)

            self._wait_for_video_fast(title)
            time.sleep(1)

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

    @staticmethod
    def _parse_time(t):
        p = t.strip().split(':')
        if len(p) == 3: return int(p[0])*3600+int(p[1])*60+int(p[2])
        if len(p) == 2: return int(p[0])*60+int(p[1])
        return 0

    @staticmethod
    def _fmt(s):
        m, sec = divmod(int(s), 60)
        return f"{m:02d}:{sec:02d}"


if __name__ == '__main__':
    m = Main()
    m.run()
