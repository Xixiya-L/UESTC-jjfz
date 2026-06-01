# chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
# https://dxpx.uestc.edu.cn/
# https://dxpx.uestc.edu.cn/jjfz/lesson
"""
积极分子自动刷课脚本 v3 (2026)
核心流程:
  课程列表 → 开始学习 → 精品课程页+必修Tab → 点击课程条目 → 进入播放页
  → 利用播放页侧边栏逐个完成视频 → 全部完成后返回课程列表 → 下一条目
优势:
  - 侧边栏直接跳转,无需每次都回课程列表
  - color:red标记已完成,自动跳过
  - JS ended事件检测,精准判断播放完成
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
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

    # ====== 弹窗处理 ======
    def click_if_exists(self, selector, label=""):
        try:
            el = self.wd.find_element(By.CSS_SELECTOR, selector)
            if el.is_displayed():
                el.click()
                if label:
                    print(f"  [{label}]")
                time.sleep(0.5)
                return True
        except Exception:
            pass
        return False

    def handle_all_popups(self):
        """播放中的弹窗: 允许所有按钮(首次提示'我知道了',5分钟暂停'继续')"""
        self.click_if_exists('a.public_submit')
        self.click_if_exists('a.public_cancel')

    def dismiss_overlay(self):
        """只从DOM移除遮罩,不点击按钮(不触发reload回调)"""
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
        """视频播完后的清理: 只移除DOM,绝不点击按钮"""
        time.sleep(1)
        self.dismiss_overlay()
        self.wd.implicitly_wait(5)

    # ====== 视频播放页核心 ======
    def _click_play_button(self):
        """先关首次弹窗,再点播放三角键"""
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
        """注入JS: 监听ended + 拦截window.location.reload阻止重播"""
        self.wd.execute_script("""
            try {
                Object.defineProperty(window.location, 'reload', {
                    value: function() { console.log('[脚本] 已拦截reload'); },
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

    def _wait_for_video(self, title=""):
        """等待当前视频播放完成(JS ended检测 + 时间备用)"""
        print(f"  播放: {title}")
        self._inject_ended_detector()

        # 检查是否一开始就已完成
        if self.wd.execute_script("return window.__videoDone;"):
            print("  已完成,跳过")
            self.dismiss_after_ended()
            return

        self.wd.implicitly_wait(0)
        last_time = ""
        stall_count = 0

        while True:
            try:
                # 处理弹窗(首次提示、5分钟暂停继续)
                self.handle_all_popups()

                # JS ended检测(主要判断)
                if self.wd.execute_script("return window.__videoDone;"):
                    print("\n  [ended事件] 播放完成")
                    self.dismiss_after_ended()
                    return

                # 备用: 时间显示检测
                try:
                    el = self.wd.find_element(By.CSS_SELECTOR, 'div[aria-label="Current time"]')
                    t = el.get_attribute("innerText").replace('-', '')
                    if t != last_time:
                        print(f"\r  剩余: {t}", end='')
                        last_time = t
                        stall_count = 0
                    else:
                        stall_count += 1
                    if t == "00:00":
                        print("\n  [时间检测] 播放完成")
                        self.dismiss_after_ended()
                        return
                except Exception:
                    pass

                # 暂停恢复
                if stall_count > 10:
                    try:
                        btn = self.wd.find_element(By.CSS_SELECTOR, 'button[aria-label="Play"]')
                        if btn.is_displayed():
                            btn.click()
                            stall_count = 0
                            print("\n  恢复播放")
                    except Exception:
                        pass
                    stall_count = 0

                time.sleep(2)
            except Exception:
                time.sleep(1)

    def _get_next_sidebar_video(self):
        """侧边栏: 找下一个未完成视频(检查color:red+本地已记录)"""
        items = self.wd.find_elements(By.CSS_SELECTOR, '.video_lists ul li')
        for i, item in enumerate(items):
            try:
                link = item.find_element(By.CSS_SELECTOR, 'a')
                href = link.get_attribute('href') or ''
                style = link.get_attribute('style') or ''
                color_red = 'color:red' in style or 'color: red' in style
                if color_red or href in self._completed_sidebar_hrefs:
                    continue
                return i, item, link
            except Exception:
                pass
        return -1, None, None

    def _process_play_page(self):
        """在播放页使用侧边栏逐个完成所有视频"""
        items = self.wd.find_elements(By.CSS_SELECTOR, '.video_lists ul li')
        total = len(items)
        print(f"  侧边栏共{total}个视频")

        # 预填充本地记录: 把页面已标记color:red的加入集合
        for item in items:
            try:
                link = item.find_element(By.CSS_SELECTOR, 'a')
                href = link.get_attribute('href') or ''
                style = link.get_attribute('style') or ''
                if 'color:red' in style or 'color: red' in style:
                    self._completed_sidebar_hrefs.add(href)
            except Exception:
                pass

        done_init = len(self._completed_sidebar_hrefs)
        print(f"  已完成: {done_init}/{total}")

        while True:
            idx, item, link = self._get_next_sidebar_video()
            if idx < 0:
                print("  侧边栏全部完成!")
                break

            title = link.text.strip()
            href = link.get_attribute('href') or ''
            dur = item.find_element(By.CSS_SELECTOR, 'span').text.strip() if item.find_elements(By.CSS_SELECTOR, 'span') else ''
            print(f"\n  [{idx+1}/{total}] {title} ({dur})")

            # 优先记录已处理,防止播放失败时重复
            self._completed_sidebar_hrefs.add(href)

            # 滚动到链接位置,JS点击
            self.wd.execute_script("""
                var el = arguments[0];
                el.scrollIntoView({block: 'center'});
            """, link)
            time.sleep(0.3)
            self.wd.execute_script("arguments[0].click();", link)
            time.sleep(2)

            self._inject_ended_detector()
            self._click_play_button()
            self._wait_for_video(title)
            time.sleep(1)

    # ====== 课程列表页 ======
    def _enter_play_page_from_item(self, item):
        """从课程列表页的条目点击进入播放页"""
        # 先看是否有子讲
        sub_links = item.find_elements(By.CSS_SELECTOR, 'div.lesson1_a dl dd a')
        sub_links = [a for a in sub_links if a.is_displayed()]

        if sub_links:
            # 有子讲: 找到第一个未完成的子讲
            for sl in sub_links:
                href = sl.get_attribute('href') or ''
                # 子讲的完成状态无法从颜色判断,直接点第一个进入播放页
                # 进入后用侧边栏判断
                sl.click()
                time.sleep(2)
                self.handle_all_popups()
                self._process_play_page()
                # 返回课程列表
                self.wd.back()
                time.sleep(2)
                self.handle_all_popups()
                return
        else:
            # 无子讲: 直接点主链接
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
            self.handle_all_popups()
            self._process_play_page()
            # 返回
            self.wd.back()
            time.sleep(2)
            self.handle_all_popups()

    def process_items_on_page(self):
        """处理当前页所有课程条目"""
        expand_btns = self.wd.find_elements(By.CSS_SELECTOR, '.sub_key_click')
        for btn in expand_btns:
            try:
                btn.click()
                time.sleep(0.3)
            except Exception:
                pass

        items = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson1_lists ul > li')
        print(f"  当前页共{len(items)}个条目")

        for i in range(len(items)):
            items = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson1_lists ul > li')
            if i >= len(items):
                break
            item = items[i]

            # 跳过已标记完成的
            if item.find_elements(By.CSS_SELECTOR, '.lesson_pass'):
                try:
                    t = item.find_element(By.CSS_SELECTOR, 'h2 a').get_attribute('title')
                except Exception:
                    t = f"条目{i+1}"
                print(f"  [{i+1}/{len(items)}] {t} - 已完成,跳过")
                continue

            # 展开所有子讲
            for btn in self.wd.find_elements(By.CSS_SELECTOR, '.sub_key_click'):
                try:
                    parent = btn.find_element(By.XPATH, './ancestor::li')
                    if parent.find_elements(By.CSS_SELECTOR, 'div.lesson1_a.hidden'):
                        btn.click()
                        time.sleep(0.3)
                except Exception:
                    pass

            try:
                t = item.find_element(By.CSS_SELECTOR, 'h2 a').get_attribute('title')
            except Exception:
                t = f"条目{i+1}"
            print(f"\n  [{i+1}/{len(items)}] {t}")

            self._enter_play_page_from_item(item)

    def go_next_page(self):
        """翻下一页"""
        try:
            nxt = self.wd.find_element(By.LINK_TEXT, "下一页")
            if nxt.is_displayed():
                nxt.click()
                time.sleep(2)
                return True
        except Exception:
            pass
        return False

    def process_all_pages(self):
        page = 1
        while True:
            print(f"\n--- 第{page}页 ---")
            self.process_items_on_page()
            if not self.go_next_page():
                break
            page += 1
        print(f"  共{page}页")

    # ====== 主流程 ======
    def run(self):
        self.wd.get(self.base_url)
        time.sleep(2)
        self.handle_all_popups()

        study_btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
        total = len(study_btns)
        print(f"===== 共{total}门课程 =====")

        for lesson_idx in range(total):
            self.wd.get(self.base_url)
            time.sleep(2)

            study_btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
            if lesson_idx >= len(study_btns):
                continue

            try:
                name = (study_btns[lesson_idx]
                        .find_element(By.XPATH, '../../..')
                        .find_element(By.CSS_SELECTOR, 'h2').text)
            except Exception:
                name = f"课程{lesson_idx+1}"

            print(f"\n{'='*50}")
            print(f"课程 {lesson_idx+1}/{total}: {name}")
            print(f"{'='*50}")

            # 点击"开始学习" → 精品课程页
            study_btns[lesson_idx].click()
            time.sleep(2)
            self.handle_all_popups()
            time.sleep(1)

            # 点击"必修"Tab
            try:
                tab = self.wd.find_element(By.CSS_SELECTOR, 'div.lesson1_right a[href*="required=1"]')
                if tab.is_displayed():
                    tab.click()
                    time.sleep(2)
                    print("已切换到'必修'")
            except Exception:
                print("未找到必修Tab")

            self.handle_all_popups()
            self.process_all_pages()
            print(f"\n>>> 课程{lesson_idx+1}/{total} 完成!")

        print("\n===== 全部课程学习完成! =====")


if __name__ == '__main__':
    m = Main()
    m.run()
