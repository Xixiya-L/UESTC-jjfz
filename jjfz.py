# chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
# https://dxpx.uestc.edu.cn/
# https://dxpx.uestc.edu.cn/jjfz/lesson
"""
积极分子自动刷课脚本 v2 - 适配新版网站 (2026)
新网站流程: 课程列表 → 开始学习 → 精品课程页 → 点击必修Tab → 逐个视频观看
播放页特性:
  - 每5分钟自动暂停,需点击"继续"
  - 切换标签页即暂停
  - 首次播放弹"我知道了",续播弹"继续观看"
  - 禁止倍速,反作弊每30秒上报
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
        self.wd = webdriver.Chrome(service=Service(driver_path), options=self.option)
        self.wd.implicitly_wait(5)

    # ====== 弹窗处理 ======
    def click_if_exists(self, selector, label=""):
        """如果元素存在且可见就点击"""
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
        """处理所有可能的弹窗"""
        # "我知道了" - 首次播放提示 / 视频播放完毕
        self.click_if_exists('a.public_submit', '我知道了')
        # "继续观看" / "从头开始" - 续播提示
        self.click_if_exists('a.public_cancel', '继续观看')
        # "继续" - 每5分钟暂停后的继续按钮（也是public_submit）
        # 已在上面处理

    def dismiss_overlay(self):
        """关闭遮罩层"""
        try:
            self.wd.execute_script("""
                var mask = document.querySelector('.public_mask');
                if(mask) mask.remove();
                var cont = document.querySelector('.public_cont');
                if(cont) cont.remove();
                var cont1 = document.querySelector('.public_cont1');
                if(cont1) cont1.remove();
            """)
        except Exception:
            pass

    # ====== 视频播放页 ======
    def wait_for_video_complete(self, video_title=""):
        """等待视频播放完成（基于JS ended事件,比时间检测更可靠）"""
        print(f"\n  开始观看: {video_title}")
        time.sleep(2)
        self.handle_all_popups()
        time.sleep(1)

        self.wd.implicitly_wait(0)

        # 注入JS: 监听video的ended事件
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

        # 检查是否一进来就已经完成了
        if self.wd.execute_script("return window.__videoDone;"):
            print("  视频已完成,跳过")
            self.handle_all_popups()
            time.sleep(1)
            self.dismiss_overlay()
            self.wd.implicitly_wait(5)
            return

        last_time = ""
        stall_count = 0

        while True:
            try:
                # 1. 持续处理弹窗
                self.handle_all_popups()

                # 2. JS检测: ended事件是否触发
                if self.wd.execute_script("return window.__videoDone;"):
                    print("\n  播放完成(ended事件)!")
                    time.sleep(1)
                    # 点击"我知道了"关闭完成弹窗
                    self.handle_all_popups()
                    time.sleep(1)
                    self.dismiss_overlay()
                    self.wd.implicitly_wait(5)
                    return

                # 3. 备用: 时间检测
                try:
                    time_el = self.wd.find_element(By.CSS_SELECTOR, 'div[aria-label="Current time"]')
                    current = time_el.get_attribute("innerText").replace('-', '')

                    if current != last_time:
                        print(f"\r  剩余时间: {current}", end='')
                        last_time = current
                        stall_count = 0
                    else:
                        stall_count += 1

                    # 00:00 作为备用判断
                    if current == "00:00":
                        print("\n  播放完成(时间检测)!")
                        time.sleep(2)
                        self.handle_all_popups()
                        time.sleep(1)
                        self.dismiss_overlay()
                        self.wd.implicitly_wait(5)
                        return
                except Exception:
                    pass

                # 4. 暂停检测
                if stall_count > 10:
                    try:
                        play_btn = self.wd.find_element(By.CSS_SELECTOR, 'button[aria-label="Play"]')
                        if play_btn.is_displayed():
                            play_btn.click()
                            print("\n  检测到暂停,主动恢复播放")
                            stall_count = 0
                    except Exception:
                        pass
                    self.handle_all_popups()
                    self.dismiss_overlay()
                    stall_count = 0

                time.sleep(2)

            except Exception:
                time.sleep(1)

    # ====== 课程列表页(精品课程+必修Tab) ======
    def process_course_items_on_page(self):
        """处理当前页面所有必修课程条目"""
        # 展开所有"分讲展示"
        expand_btns = self.wd.find_elements(By.CSS_SELECTOR, '.sub_key_click')
        for btn in expand_btns:
            try:
                btn.click()
                time.sleep(0.3)
            except Exception:
                pass

        # 获取课程条目
        items = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson1_lists ul > li')
        print(f"  当前页共{len(items)}个条目")

        for i in range(len(items)):
            # 重新获取
            items = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson1_lists ul > li')
            if i >= len(items):
                break
            item = items[i]

            # 跳过已完成的
            try:
                if item.find_elements(By.CSS_SELECTOR, '.lesson_pass'):
                    # 获取标题
                    title_el = item.find_elements(By.CSS_SELECTOR, 'h2 a')
                    title = title_el[0].get_attribute("title") if title_el else f"条目{i+1}"
                    print(f"  [{i+1}/{len(items)}] {title} - 已完成,跳过")
                    continue
            except Exception:
                pass

            # 获取标题
            try:
                title_el = item.find_element(By.CSS_SELECTOR, 'h2 a')
                item_title = title_el.get_attribute("title") or title_el.text
            except Exception:
                item_title = f"条目{i+1}"

            # 检查是否有子讲
            sub_links = item.find_elements(By.CSS_SELECTOR, 'div.lesson1_a dl dd a')
            sub_links = [a for a in sub_links if a.is_displayed()]

            if sub_links:
                print(f"\n  [{i+1}/{len(items)}] {item_title} ({len(sub_links)}个子讲)")
                self._watch_sub_items(item, sub_links, i)
            else:
                print(f"\n  [{i+1}/{len(items)}] {item_title}")
                self._watch_single_item(item, i)

    def _watch_single_item(self, item, item_index):
        """观看单视频条目"""
        try:
            link = item.find_element(By.CSS_SELECTOR, 'div.l_list_right > h2 > a')
            title = link.get_attribute("title") or link.text
            self._click_and_watch(link, title)
        except Exception as e:
            print(f"  错误: {e}")

    def _watch_sub_items(self, item, sub_links, item_index):
        """逐个观看子讲条目"""
        for si, sub_link in enumerate(sub_links):
            title = sub_link.get_attribute("title") or sub_link.text or f"子讲{si+1}"
            print(f"    子讲{si+1}/{len(sub_links)}: {title}")

            # 确保子讲可见（可能需要重新展开）
            try:
                self._click_and_watch(sub_link, title)
            except Exception:
                # 重新展开再试
                try:
                    btn = item.find_element(By.CSS_SELECTOR, '.sub_key_click')
                    btn.click()
                    time.sleep(0.5)
                    sub_links2 = item.find_elements(By.CSS_SELECTOR, 'div.lesson1_a dl dd a')
                    if si < len(sub_links2):
                        self._click_and_watch(sub_links2[si], title)
                except Exception as e2:
                    print(f"    跳过: {e2}")

            # _click_and_watch 已经 back() 了,不需要再次返回

    def _click_and_watch(self, link_el, title):
        """点击链接进入播放页并等待视频完成,然后返回课程列表页"""
        # 保存课程列表页URL,用于完成后直接导航回来(比back()更可靠)
        course_page_url = self.wd.current_url

        href = link_el.get_attribute("href")
        if href:
            self.wd.get(href)
        else:
            link_el.click()
        time.sleep(2)
        self.handle_all_popups()
        self.wait_for_video_complete(title)
        # 返回课程列表页(使用get而非back,避免页面reload导致历史混乱)
        self.wd.get(course_page_url)
        time.sleep(2)
        self.handle_all_popups()

    def _go_next_page(self, current_page):
        """翻到下一页"""
        try:
            next_link = self.wd.find_element(By.LINK_TEXT, "下一页")
            if next_link.is_displayed():
                next_link.click()
                time.sleep(2)
                return current_page + 1
        except Exception:
            pass
        return None

    def process_all_pages(self):
        """处理所有分页的课程"""
        page = 1
        while True:
            print(f"\n--- 第{page}页 ---")
            self.process_course_items_on_page()

            # 尝试翻页
            next_result = self._go_next_page(page)
            if next_result:
                page = next_result
            else:
                break

        print(f"  共处理{page}页")

    # ====== 主流程 ======
    def run(self):
        # 1. 进入课程中心
        self.wd.get(self.base_url)
        time.sleep(2)
        self.handle_all_popups()

        # 2. 获取所有"开始学习"按钮
        study_btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
        total = len(study_btns)
        print(f"===== 共找到{total}门课程 =====")

        for lesson_idx in range(total):
            # 回课程列表
            self.wd.get(self.base_url)
            time.sleep(2)

            # 重新获取按钮
            study_btns = self.wd.find_elements(By.CSS_SELECTOR, 'div.lesson_center_a a.study')
            if lesson_idx >= len(study_btns):
                continue

            # 获取课程名
            try:
                course_name = (study_btns[lesson_idx]
                               .find_element(By.XPATH, '../../..')
                               .find_element(By.CSS_SELECTOR, 'h2').text)
            except Exception:
                course_name = f"课程{lesson_idx+1}"

            print(f"\n{'='*50}")
            print(f"课程 {lesson_idx+1}/{total}: {course_name}")
            print(f"{'='*50}")

            # 点击"开始学习" → 进入精品课程页
            study_btns[lesson_idx].click()
            time.sleep(2)
            self.handle_all_popups()
            time.sleep(1)

            # 3. 点击"必修"Tab筛选必修内容
            try:
                required_tab = self.wd.find_element(By.CSS_SELECTOR,
                                                     'div.lesson1_right a[href*="required=1"]')
                if required_tab.is_displayed():
                    required_tab.click()
                    time.sleep(2)
                    print("已切换到'必修'")
            except Exception:
                print("未找到必修Tab,使用当前页面")

            self.handle_all_popups()

            # 4. 处理所有页面的课程条目
            self.process_all_pages()

            print(f"\n>>> 课程{lesson_idx+1}/{total} 完成!")

        print("\n===== 全部课程学习完成! =====")


if __name__ == '__main__':
    m = Main()
    m.run()
