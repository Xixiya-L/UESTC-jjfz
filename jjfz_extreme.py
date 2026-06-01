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
        """注入ended监听+拦截reload"""
        self.wd.execute_script("""
            try {
                Object.defineProperty(window.location, 'reload', {
                    value: function() {},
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

    def _seek_to_end_and_wait(self, title=""):
        """
        激进策略: 播5秒建立状态 → 直接跳到视频终点触发ended
        ended时顺序: ended事件→clearInterval心条→resource_record
        心条永不被触发,服务器无对比数据
        """
        print(f"  激进快进: {title}")
        if self.wd.execute_script("return window.__videoDone;"):
            print("  已完成,跳过")
            return

        self.wd.implicitly_wait(0)

        # 等待2秒(极小,不触发30秒心跳)
        print("  播放2秒...")
        for _ in range(2):
            self.handle_all_popups()
            if self.wd.execute_script("return window.__videoDone;"):
                self._wait_ajax_record()
                return
            time.sleep(1)

        # 直接跳到终点(duration位置,立即触发ended)
        try:
            self.wd.execute_script("""
                var v = document.getElementById('video');
                if (v && v.duration && v.duration > 0) {
                    v.currentTime = v.duration;
                }
            """)
        except Exception as e:
            print(f"  跳转失败: {e}")
            return

        # 最多等3秒ended + AJAX完成
        for _ in range(3):
            if self.wd.execute_script("return window.__videoDone;"):
                print("  [ended] 完成!")
                self._wait_ajax_record()
                return
            time.sleep(1)

    def _wait_ajax_record(self):
        """等待resource_record AJAX完成(等"我知道了"弹窗出现或超时)"""
        self.wd.implicitly_wait(0)
        for _ in range(4):
            try:
                if self.wd.find_element(By.CSS_SELECTOR, 'a.public_submit').is_displayed():
                    # 弹窗已出现,AJAX完成
                    return
            except Exception:
                pass
            time.sleep(0.5)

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

        if total == 0:
            # 没有侧边栏或全部已完成 → 检查当前页是否有视频需要播放
            self._play_if_video_exists()
            self.wd.implicitly_wait(5)
            return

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

    def _play_if_video_exists(self):
        """当前页如果有video#video且未完成,直接播放"""
        try:
            self.wd.find_element(By.CSS_SELECTOR, 'video#video')
        except Exception:
            return  # 没有视频元素
        done = self.wd.execute_script(
            "var v=document.getElementById('video');return v?(v.ended||v.currentTime>=v.duration-0.5):true;")
        if not done:
            print("  当前页面有视频,直接播放")
            self._inject_ended_detector()
            self._click_play_button()
            self._seek_to_end_and_wait("当前页面视频")
        else:
            print("  当前页面视频已完成")

    # ====== 课程列表 ======
    def _enter_play_page_from_item(self, item):
        """进入播放页处理所有视频,完成后用URL导航回课程页"""
        course_url = self.wd.current_url  # 保存当前课程页URL
        sub_links = item.find_elements(By.CSS_SELECTOR, 'div.lesson1_a dl dd a')
        sub_links = [a for a in sub_links if a.is_displayed()]
        if sub_links:
            sub_links[0].click()
            time.sleep(2)
            self.dismiss_overlay()
            self._process_play_page()
            self.wd.get(course_url)  # 用URL导航,不走history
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
            self.wd.get(course_url)  # 用URL导航,不走history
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

        # 获取所有课程li,解析必读课件计数
        course_items = self.wd.find_elements(By.CSS_SELECTOR, 'ul.lesson_c_ul > li')
        course_info = []
        for item in course_items:
            try:
                dds = item.find_elements(By.CSS_SELECTOR, 'dl.lesson_center_dl dd')
                total_req = 0
                done_req = 0
                for dd in dds:
                    txt = dd.text.strip()
                    if '必读课件' in txt and '已完成' not in txt:
                        total_req = int(txt.replace('必读课件：', '').strip())
                    elif '已完成必读课件' in txt:
                        done_req = int(txt.replace('已完成必读课件：', '').strip())
                btn = item.find_element(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
                name = item.find_element(By.CSS_SELECTOR, 'h2').text
                completed = (total_req > 0 and total_req == done_req)
                course_info.append((name, btn, completed, total_req, done_req))
            except Exception:
                pass

        remaining = sum(1 for c in course_info if not c[2])
        print(f"===== 共{len(course_info)}门课程, {remaining}门未完成 =====")

        for li, (name, btn, completed, total_req, done_req) in enumerate(course_info):
            if completed:
                print(f"\n课程 {li+1}/{len(course_info)}: {name} ({done_req}/{total_req}) - 已完成,跳过")
                continue

            print(f"\n{'='*50}")
            print(f"课程 {li+1}/{len(course_info)}: {name} ({done_req}/{total_req})")
            print(f"{'='*50}")

            self.wd.get(self.base_url)  # 回到主列表确保按钮可点击
            time.sleep(2)
            btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
            if li >= len(btns): continue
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
            print(f"\n>>> 课程{li+1}/{len(course_info)} 完成!")

        print("\n===== 全部课程学习完成! =====")


if __name__ == '__main__':
    m = Main()
    m.run()
