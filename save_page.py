"""
诊断工具：连接已打开的Chrome调试窗口，保存当前页面的HTML和关键元素信息。
使用方法：在Chrome中进入需要分析的页面后，运行:
    python save_page.py
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import time, os

opt = Options()
opt.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
wd = webdriver.Chrome(service=Service('chromedriver.exe'), options=opt)

# 超时设短一点,某些页面可能没有执行上下文
wd.implicitly_wait(2)

# 获取页面信息(捕获超时/无上下文异常)
try:
    url = wd.current_url
    print(f"URL: {url}")
except Exception as e:
    print(f"URL获取失败: {type(e).__name__}")
    url = "unknown"

try:
    title = wd.title
    print(f"Title: {title}")
except Exception as e:
    print(f"Title获取失败: {type(e).__name__}")
    title = "unknown"

# 保存HTML(可能在iframe内,尝试主页面和所有iframe)
try:
    html = wd.page_source
    if html:
        safe_title = title.replace("/", "_").replace(" ", "_").replace(":", "_")[:30]
        filename = f"播放页_{safe_title}.html"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"已保存: {filename}")
    else:
        print("page_source为空")
except Exception as e:
    print(f"page_source获取失败: {type(e).__name__}")

# 提取关键元素选择器(每个选择器单独try)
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
            els = wd.find_elements("css selector", sel)
            if els:
                print(f"  ✅ {name}: {sel} (找到{len(els)}个)")
                found = True
                break
        except Exception:
            pass
    if not found:
        print(f"  ❌ {name}: 未找到")

print("\n诊断完成!")
try:
    wd.quit()
except Exception:
    pass
