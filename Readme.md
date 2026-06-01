# 电子科技大学 / UESTC 积极分子培训视频自动播放脚本

> 本项目 Fork 自 [D4wnnn/uestc_dxpx_auto_play](https://github.com/D4wnnn/uestc_dxpx_auto_play)，感谢原作者的开源贡献。
> 在原版基础上适配了 2026 年新版网站结构，重构了视频导航逻辑，新增两种加速模式。

**本项目仅供技术学习交流，为此引出的任何与技术无关的问题与作者本人无关。**

---

## 目录

- [环境准备](#环境准备从零开始)
- [使用方法](#使用方法)
- [模式对比](#模式对比)
- [实现原理](#实现原理)
- [脚本架构](#脚本架构)
- [注意事项](#注意事项)
- [常见问题](#常见问题)
- [文件说明](#文件说明)

---

## 环境准备（从零开始）

### 1. 安装 Python

前往 [python.org](https://www.python.org/downloads/) 下载安装 Python 3.10+，**安装时勾选 "Add Python to PATH"**。

验证：
```powershell
python --version
```

### 2. 安装 Selenium

```powershell
pip install selenium
```

### 3. 确认 Chrome 已安装

```powershell
chrome.exe --version
```

### 4. ChromeDriver

本仓库自带 `chromedriver.exe`（v148，匹配 Chrome 148）。如果你的 Chrome 版本更新：

1. 地址栏输入 `chrome://version` 查看版本
2. 前往 [Chrome for Testing](https://googlechromelabs.github.io/chrome-for-testing/) 下载对应版本的 `chromedriver-win32.zip`
3. 解压后将 `chromedriver.exe` 覆盖到本项目目录

---

## 使用方法

### 第 1 步：以调试模式启动 Chrome

按 **Win+R**，粘贴运行：

```
chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
```

会打开一个 Chrome 浏览器窗口。

> 提示找不到 chrome？将 Chrome 安装目录添加到 PATH。Chrome 路径一般在：
> `C:\Users\<用户名>\AppData\Local\Google\Chrome\Application`

### 第 2 步：登录课程平台

在刚打开的 Chrome 窗口中：

1. 打开 [https://dxpx.uestc.edu.cn/](https://dxpx.uestc.edu.cn/) 并登录
2. 进入课程中心：[https://dxpx.uestc.edu.cn/jjfz/lesson](https://dxpx.uestc.edu.cn/jjfz/lesson)

### 第 3 步：运行脚本

打开终端（PowerShell），进入项目目录：

```powershell
cd "你存放项目的路径"
```

选择一个模式运行：

```powershell
# 🔥 超激进版（每视频约 8 秒，推荐）
python jjfz_extreme.py

# ⚡ 快速版（渐进跳跃，更保守）
python jjfz_fast.py
```

脚本启动后会自动：
- 扫描主页解析每门课的"必读课件/已完成必读课件"计数
- 跳过已完成的课程
- 逐个处理未完成课程 → 进入精品课程页 → 点击"必修" → 按侧边栏队列逐个快进

### 自动刷题（需 API Key）

刷题脚本使用 DeepSeek API（AI 大模型）实时作答选择题和判断题，自动刷到 85 分以上。

**配置 API Key：**

在项目目录下创建 `key.txt`，写入你的 DeepSeek API Key（一行即可）：

```powershell
echo sk-xxxxxxxxxxxxxxxxxxxxxxxx > key.txt
```

> `key.txt` 已加入 `.gitignore`，不会被提交到 Git。Key 获取：注册 [DeepSeek 开放平台](https://platform.deepseek.com/)，充值几块钱即可。

**运行：**

```powershell
python jjfz_exam.py
```

脚本会自动：
- 扫描主页每门课的 `最高成绩`
- 跳过 ≥85 分或视频未完成的课程
- 逐个进入自测 → AI 作答 20 题 → 交卷 → 若 < 85 分自动重做（最多 3 次）
- 每题调用一次 DeepSeek API（约 ¥0.001/题）

---

## 模式对比

| 特性 | 🔥 超激进版 (`extreme`) | ⚡ 快速版 (`fast`) |
|---|---|---|
| **每视频耗时** | ~8 秒 | 30min 视频 ≈ 2-3min |
| **策略** | 播 2 秒 → 直接到终点 | 渐跳 90s → 播 20s → 循环 |
| **心跳上报** | 1 次也发不出 | 每次跳后发 1 次 |
| **检测风险** | 极低（无心跳对比） | 低（心跳渐进） |
| **适用场景** | 都想快点刷完 | 想稳一点 |

---

## 实现原理

### 网站反作弊机制（逆向分析）

```javascript
// 每 30s 向服务器上报一次 currentTime
timer = setInterval(function () {
    $.ajax({ url: "/jjfz/lesson/current_time", data: { time: video.currentTime } });
}, 30000);

// ended 时清除心跳,发送完成记录
player.on('ended', function () {
    clearInterval(timer);
    $.ajax({ url: "/jjfz/lesson/resource_record", data: { ... } });
});
```

### 超激进版原理

```
播放 2 秒 → JS 设置 video.currentTime = video.duration → ended 触发
```

关键：**在 30 秒心跳触发前就跳到末尾**。

- 第 2 秒：跳 `currentTime = duration`（视频终点）
- 浏览器立即触发 `ended` 事件
- `player.on('ended')` → `clearInterval(timer)` → 心跳定时器被清除 → **永远不会上报**
- `resource_record` AJAX 发送完成记录
- 脚本等待弹窗确认 AJAX 完成后立即跳转下一视频

服务器只收到一条 `resource_record`，没有心跳对比数据，无法检测"跳跃"。

> 火狐浏览器手动拖进度条到末尾已验证有效（服务器正常记录学时），本脚本自动化了这一操作。

### 快速版原理

```
播放 30s（建心跳基线） → JS currentTime+90s → 播 20s（发心跳确认新位置） → 再跳 → ... → 末尾 2min 正常播完
```

采用**渐进跳跃**策略。每次跳后正常播放 20 秒，让心跳上报新位置。服务器看到的进度数据是"稳步推进"而非一次巨大跳跃。

### 完成检测

- **主检测**：JS 注入 `video.addEventListener('ended', ...)` 监听 `ended` 事件，比轮询 `00:00` 时间显示更精准，消除竞态
- **备用检测**：轮询 `div[aria-label="Current time"]` 的 `00:00` 值
- **AJAX 等待**：检测到 `ended` 后等待 `a.public_submit` 弹窗出现（确认 `resource_record` AJAX 已完成）

### 智能跳过已完成课程

脚本启动时解析主页 HTML：
```html
<dd>必读课件：4</dd>
<dd>已完成必读课件：4</dd>
<!-- 两个数字相等 → 本课已完成 → 跳过 -->
```

### 侧边栏队列导航

播放页侧边栏列出所有视频，脚本一次性构建播放队列（href 列表），用 `wd.get(url)` 逐个导航。好处：
- 不依赖浏览器 history（`wd.back()` 在多页面跳转后不可靠）
- 队列提前构建，不受页面动态变化影响
- `wd.get()` 每次干净加载新页面，旧页面的 AJAX/弹窗自动取消
- `color:red` 标记 = 已完成，自动加入本地记录跳过

### 弹窗自动处理

| 弹窗 | 出现时机 | 处理方式 |
|---|---|---|
| "您需要完整观看一遍课程视频" | 首次播放 | `_click_play_button` 中自动点击 `a.public_submit` |
| "视频已暂停，点击继续" | 每 5 分钟 | `handle_all_popups` 每 1-2 秒轮询点击 |
| "当前视频播放完毕" | 视频 `ended` | 不点击（触发 `reload` 会导致重播），直接跳转下一视频 |

---

## 脚本架构

```
课程中心主页 (jjfz/lesson)
  │
  ├─ 1. 解析 "必读课件:N / 已完成必读课件:M"
  │      N==M → 跳过; N>M → 处理
  │
  ├─ 2. 点击 "开始学习" → 精品课程页面
  │     └─ 点击 "必修" Tab
  │
  ├─ 3. 遍历页面课程条目
  │     ├─ 有分讲(微课件) → 点击进入播放页
  │     └─ 无分讲 → 点击进入播放页
  │
  └─ 4. 播放页侧边栏循环
        ├─ _build_queue: 读取侧边栏所有未完成视频 href
        ├─ for each href:
        │    ├─ wd.get(href)        # 干净加载
        │    ├─ _click_play_button  # 关弹窗+点播放
        │    ├─ _seek_to_end        # 快进到末尾
        │    └─ _wait_ajax_record   # 等服务器确认
        └─ wd.get(course_url)       # 回到课程页
```

---

## 注意事项

| 事项 | 说明 |
|---|---|
| ❌ **不要最小化浏览器** | 网站检测标签页切换会自动暂停视频 |
| ❌ **不要开新标签页** | 在调试窗口内操作，新标签页会失焦 |
| ❌ **不要倍速播放** | 网站 JavaScript 强制重置 `playbackRate` 为 1x |
| ✅ **可以切到后台** | 调试窗口可以最小化到任务栏（只要 tab 是活跃的） |
| ⚠️ **5 分钟暂停** | 网站每 5 分钟弹"继续"，脚本自动点击 |
| 🔄 **断点续播** | 网站每 30s 检查 `session`，超时需重新登录 |

---

## 常见问题

**Q: 提示 "无法连接到 Chrome 调试端口"？**

Chrome 没有以调试模式启动。先运行：
```
chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
```

**Q: 运行后立即显示"全部课程学习完成"？**

浏览器不在课程列表页。确保在 `https://dxpx.uestc.edu.cn/jjfz/lesson` 页面。

**Q: 提示 "NoSuchElementException"？**

网站页面结构可能又变了。运行 `python save_page.py` 保存当前页面 HTML，发给开发者分析。

**Q: 视频播放到末尾不动了/重播？**

可能是网络延迟导致 AJAX 响应慢。等待几秒，脚本会自动处理。如果持续卡住，检查 Chrome 控制台是否有报错。

**Q: 会被检测到吗？**

- 超激进版：心跳从未发出，服务器没有数据对比，**实测可正常运行获取学时**
- 快速版：心跳数据显示渐进式播放，更加自然

**没有任何方案敢保证 100% 不被检测**，使用风险自负。本项目仅供技术学习交流。

---

## 文件说明

| 文件 | 说明 |
|---|---|
| `jjfz_extreme.py` 🔥 | 超激进刷课 — 2 秒跳到末尾，每视频约 8 秒 |
| `jjfz_fast.py` ⚡ | 渐进刷课 — 渐进跳跃，30min 视频约 2-3min |
| `jjfz_exam.py` 🤖 | AI 自动刷题 — DeepSeek 作答，自动刷至 85 分+ |
| `fzdx.py` | 发展对象版（旧版，可能不兼容） |
| `chromedriver.exe` | Chrome 浏览器驱动 v148 |
| `key.txt` | DeepSeek API Key（需自行创建，已 gitignore） |
| `save_page.py` | 诊断工具 — 保存当前页面 HTML 和关键元素 |
