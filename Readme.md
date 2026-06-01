# 电子科技大学 / UESTC 积极分子培训视频自动播放 + AI 刷题

> 本项目 Fork 自 [D4wnnn/uestc_dxpx_auto_play](https://github.com/D4wnnn/uestc_dxpx_auto_play)，感谢原作者的开源贡献。
> 在原版基础上适配了 2026 年新版网站结构，新增超激进快进模式与 AI 自动刷题功能。

**本项目仅供技术学习交流，为此引出的任何与技术无关的问题与作者本人无关。**

---

## 功能一览

| 功能 | 脚本 | 说明 |
|---|---|---|
| 🚀 一键完成 | `jjfz_all.py` | **推荐** — 自动判断：先刷课 → 再刷题，全自动 |
| 🎬 仅刷课 | `jjfz_extreme.py` | 逐个快进视频，每视频约 8 秒 |
| 🤖 仅刷题 | `jjfz_exam.py` | DeepSeek API 作答选择/判断题，自动交卷刷至 85 分+ |

---

## 环境准备（从零开始）

### 1. 安装 Python

前往 [python.org](https://www.python.org/downloads/) 下载安装 Python 3.10+，**安装时勾选 "Add Python to PATH"**。

验证：
```powershell
python --version
```

### 2. 安装依赖

```powershell
pip install selenium requests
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

### 5. DeepSeek API Key（仅刷题需要）

> 如果只刷课不刷题，跳过此步骤。

1. 打开 [DeepSeek 开放平台](https://platform.deepseek.com/) 注册账号
2. 进入 [API Keys 管理页](https://platform.deepseek.com/api_keys)
3. 点击「创建 API Key」，复制生成的 Key（格式为 `sk-xxxxxxxxxxxxxxxxxxxxxxxx`）
4. 在本项目目录下创建 `key.txt`，写入 Key：
   ```powershell
   echo sk-你的key > key.txt
   ```
5. 在 [充值页面](https://platform.deepseek.com/top_up) 充值（最低 ¥1 即可，每刷 20 题约 ¥0.02）

> `key.txt` 已加入 `.gitignore`，不会被提交到 Git。

---

## 使用方法

### 第 1 步：以调试模式启动 Chrome

按 **Win+R**，粘贴运行：

```
chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
```

> 提示找不到 chrome？将 Chrome 安装目录添加到系统环境变量 PATH。Chrome 路径通常在：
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

**🚀 一键完成（推荐）：**

```powershell
python jjfz_all.py
```

脚本自动：
- 扫描主页所有课程状态
- 视频未完成的 → 自动快进刷课
- 视频已完成但成绩 <85 → 自动 AI 刷题
- 按顺序逐个课程处理，直到全部完成

**单独运行：**

```powershell
# 只刷课（快进视频）
python jjfz_extreme.py

# 只刷题（AI 作答，需 key.txt）
python jjfz_exam.py
```

---

## 刷课原理

### 网站反作弊机制（逆向分析）

```javascript
// 每 30s 向服务器上报一次 currentTime
timer = setInterval(function () {
    $.ajax({ url: "/jjfz/lesson/current_time", data: { time: video.currentTime } });
}, 30000);

// ended 时清除心跳，发送完成记录
player.on('ended', function () {
    clearInterval(timer);
    $.ajax({ url: "/jjfz/lesson/resource_record", data: { ... } });
});
```

### 策略

```
播放 2 秒 → JS 设置 video.currentTime = video.duration → ended 触发
```

关键：**在 30 秒心跳触发前就跳到末尾**。

- 第 2 秒：`currentTime = duration`（视频终点）
- 浏览器立即触发 `ended` 事件
- `player.on('ended')` → `clearInterval(timer)` → 心跳定时器被清除 → **永远不会上报**
- `resource_record` AJAX 发送完成记录
- 服务器只收到一条 `resource_record`，没有心跳对比数据，无法检测"跳跃"

> 火狐浏览器手动拖进度条到末尾已验证有效（服务器正常记录学时）。

### 完成检测

- **主检测**：JS 注入 `video.addEventListener('ended', ...)` 监听 `ended` 事件
- **备用检测**：轮询 `div[aria-label="Current time"]` 的 `00:00` 值
- **AJAX 等待**：检测到 `ended` 后等待 `a.public_submit` 弹窗出现（确认 `resource_record` AJAX 完成）

### 智能跳过

```
<dd>必读课件：4</dd>
<dd>已完成必读课件：4</dd>
<!-- 相等 → 本课已完成 → 跳过 -->
```

### 侧边栏队列导航

进入播放页后一次性构建侧边栏所有视频的 href 队列，用 `wd.get(url)` 逐个导航。不依赖浏览器 history，不依赖侧边栏实时刷新。

---

## 刷题原理

### 流程

```
进入自测页面
  ↓
for i = 1..20:
  读取题目文本 + 所有选项
  ↓
  发送给 DeepSeek API (deepseek-chat 模型)
  LLM 返回: "A" 或 "A|B|C|D"
  ↓
  点击对应选项 → answerQuestion AJAX 自动提交
  ↓
  点击下一题
  ↓
点击交卷 → 确认弹窗 → 提交
  ↓
if 分数 < 85: "再来一次" (最多 3 次)
```

### LLM 提示词

发送给 DeepSeek 的每条消息包含：
- 系统指令：严格按字母格式返回答案
- 题型标记：单选/判断或多选
- 题目全文 + 所有选项（A/B/C/D 格式）

### 成本

`deepseek-chat` 模型每 20 题约消耗 10K token，按官方定价 ¥1/百万 token ≈ **¥0.01/次测试**。一次 20 题约 ¥0.02。

---

## 脚本架构

```
课程中心主页 (jjfz/lesson)
  │
  ├─ 扫描课程：解析 "必读课件/已完成必读课件" + "最高成绩"
  │
  ├─ 刷课 (jjfz_extreme.py)
  │   ├─ 跳过已完成课程
  │   ├─ 点击"开始学习" → 精品课程 → 必修 Tab
  │   ├─ 遍历条目 → 进入播放页
  │   └─ 侧边栏队列循环 → 2s → 跳到终点 → ended → 下一个
  │
  └─ 刷题 (jjfz_exam.py)
      ├─ 跳过 ≥85 分或视频未完成的课程
      ├─ 点击"开始自测" → 进入考试页
      ├─ 20 题循环: 读题 → LLM → 点击 → 下一题
      └─ 交卷 → 读分数 → 若 <85 重试
```

---

## 注意事项

| 事项 | 说明 |
|---|---|
| ❌ **不要最小化浏览器** | 网站检测标签页切换会自动暂停视频 |
| ❌ **不要开新标签页** | 在调试窗口内操作 |
| ❌ **不要倍速播放** | 网站 JS 强制重置 `playbackRate` 为 1x |
| ⚠️ **5 分钟暂停** | 网站每 5 分钟弹「继续」，脚本自动点击 |
| 🔄 **会话超时** | 每 30s 检查 `session`，超时需重新登录 |

---

## 常见问题

**Q: 提示 "无法连接到 Chrome 调试端口"？**

Chrome 没有以调试模式启动。先运行：
```
chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
```

**Q: 运行后立即显示"全部课程学习完成"？**

浏览器不在课程列表页。确保在 `https://dxpx.uestc.edu.cn/jjfz/lesson` 页面。

**Q: 刷题脚本提示"未找到 key.txt"？**

需要先获取 DeepSeek API Key 并创建 `key.txt`，详见上方「环境准备」第 5 步。

**Q: 会被检测到吗？**

- 刷课：心跳从未发出，服务器无数据对比，**实测可正常获取学时**
- 刷题：模拟正常点击行为，交卷逻辑与手动无区别

**没有任何方案敢保证 100% 不被检测**，使用风险自负。本项目仅供技术学习交流。

---

## 文件说明

| 文件 | 说明 |
|---|---|
| `jjfz_all.py` 🚀 | **一键完成** — 先刷课后刷题，全自动 |
| `jjfz_extreme.py` 🔥 | 仅刷课 — 2 秒跳到末尾，每视频约 8 秒 |
| `jjfz_exam.py` 🤖 | 仅刷题 — DeepSeek 作答，自动刷至 85 分+ |
| `fzdx.py` | 发展对象版（未更新，不兼容新版网站） |
| `chromedriver.exe` | Chrome 浏览器驱动 v148 |
| `key.txt` | DeepSeek API Key（需自行创建，已 gitignore） |
| `save_page.py` | 诊断工具 — 保存当前页面 HTML 分析结构 |
