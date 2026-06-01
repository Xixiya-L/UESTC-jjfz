# chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
# https://dxpx.uestc.edu.cn/
# https://dxpx.uestc.edu.cn/jjfz/lesson
"""
积极分子自动刷课脚本 v3 正常版 (2026)
核心流程:
  课程列表 → 开始学习 → 精品课程页+必修Tab → 点击课程条目 → 进入播放页
  → 构建侧边栏队列 → wd.get逐个播放(自动切换) → 全部完成后返回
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

    # ====== 弹窗处理 ======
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
        """播放中的弹窗: 仅播放过程中调用"""
        self.click_if_exists('a.public_submit')
        self.click_if_exists('a.public_cancel')

    # ====== 视频播放页核心 ======
    def _click_play_button(self):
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

    def _wait_for_video(self, title=""):
        """等待视频播完,ended后立即返回(不处理弹窗)"""
        print(f"  播放: {title}")
        self._inject_ended_detector()

        if self.wd.execute_script("return window.__videoDone;"):
            print("  已完成,跳过")
            return

        self.wd.implicitly_wait(0)
        last_time = ""
        stall_count = 0

        while True:
            try:
                # 播放中弹窗 (首次提示、5分钟暂停)
                self.handle_all_popups()

                if self.wd.execute_script("return window.__videoDone;"):
                    print("\n  [ended] 完成!")
                    return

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
                        print("\n  [时间] 完成!")
                        return
                except Exception:
                    pass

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

    def _build_queue(self):
        """从侧边栏构建待播队列href列表"""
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
        """构建队列 → wd.get逐个播放(自动切换,避免弹窗干扰)"""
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
            self._wait_for_video(title)

        self.wd.implicitly_wait(5)
        print("  侧边栏全部完成!")

    # ====== 课程列表页 ======
    def _enter_play_page_from_item(self, item):
        sub_links = item.find_elements(By.CSS_SELECTOR, 'div.lesson1_a dl dd a')
        sub_links = [a for a in sub_links if a.is_displayed()]

        if sub_links:
            sub_links[0].click()
            time.sleep(2)
            self._process_play_page()
            self.wd.back()
            time.sleep(2)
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
            self._process_play_page()
            self.wd.back()
            time.sleep(2)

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

        study_btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
        total = len(study_btns)
        print(f"===== 共{total}门课程 =====")

        for lesson_idx in range(total):
            self.wd.get(self.base_url)
            time.sleep(2)

            study_btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
            if lesson_idx >= len(study_btns): continue

            try:
                name = (study_btns[lesson_idx]
                        .find_element(By.XPATH, '../../..')
                        .find_element(By.CSS_SELECTOR, 'h2').text)
            except Exception:
                name = f"课程{lesson_idx+1}"

            print(f"\n{'='*50}")
            print(f"课程 {lesson_idx+1}/{total}: {name}")
            print(f"{'='*50}")

            study_btns[lesson_idx].click()
            time.sleep(2)
            time.sleep(1)

            try:
                tab = self.wd.find_element(By.CSS_SELECTOR, 'div.lesson1_right a[href*="required=1"]')
                if tab.is_displayed():
                    tab.click()
                    time.sleep(2)
                    print("已切换到'必修'")
            except Exception:
                print("未找到必修Tab")

            self.process_all_pages()
            print(f"\n>>> 课程{lesson_idx+1}/{total} 完成!")

        print("\n===== 全部课程学习完成! =====")


if __name__ == '__main__':
    m = Main()
    m.run()
