"""
诊断工具：连接已打开的Chrome调试窗口，保存当前页面的HTML和关键元素信息。
使用方法：在Chrome中进入视频播放页面后，运行:
    python save_page.py
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
import time, os

opt = Options()
opt.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
wd = webdriver.Chrome(service=Service('chromedriver.exe'), options=opt)
wd.implicitly_wait(3)

# 当前页面信息
print(f"URL: {wd.current_url}")
print(f"Title: {wd.title}")

# 保存完整HTML
html = wd.page_source
filename = "播放页_" + wd.title.replace("/", "_").replace(" ", "_")[:30] + ".html"
with open(filename, "w", encoding="utf-8") as f:
    f.write(html)
print(f"\n已保存: {filename}")

# 提取关键元素选择器供分析
print("\n===== 页面关键元素诊断 =====")
checks = {
    "视频播放器容器": ["#wrapper", "video", ".plyr", "[class*='player']"],
    "播放/暂停按钮": ["button[aria-label='Play']", "button[aria-label='Pause']", ".plyr__controls button"],
    "当前时间": ["div[aria-label='Current time']", ".plyr__time--current"],
    "弹窗-我知道了": ["a.public_submit", ".public_submit"],
    "弹窗-继续观看": ["a.public_cancel", ".public_cancel"],
    "弹窗容器": [".public_cont", ".public_mask", ".public_btn"],
    "侧边栏/课程列表": ["a[style]", ".l_list_right a", "[class*='sidebar']"],
    "视频标题": ["h1", "h2", ".video_title", "[class*='title']"],
}
for name, selectors in checks.items():
    found = False
    for sel in selectors:
        try:
            els = wd.find_elements(By.CSS_SELECTOR, sel)
            if els:
                print(f"  ✅ {name}: {sel} (找到{len(els)}个)")
                found = True
                break
        except Exception:
            pass
    if not found:
        print(f"  ❌ {name}: 未找到")

print("\n诊断完成! 请将生成的HTML文件发给我。")
wd.quit()
