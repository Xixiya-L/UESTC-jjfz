# 电子科技大学 / UESTC 积极分子培训视频自动播放脚本

> 本项目 Fork 自 [D4wnnn/uestc_dxpx_auto_play](https://github.com/D4wnnn/uestc_dxpx_auto_play)，感谢原作者的开源贡献。在原版基础上适配了2026年新版网站结构，并新增了多种速度模式。

**本项目仅供技术学习交流，为此引出的任何与技术无关的问题与作者本人无关。**

---

## 环境准备（从零开始）

### 1. 安装 Python

前往 [python.org](https://www.python.org/downloads/) 下载安装 Python 3.10+，**安装时勾选"Add Python to PATH"**。

验证安装：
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

### 4. 下载 ChromeDriver

本仓库已自带匹配版本的 `chromedriver.exe`（v148），如果 Chrome 版本更新，需要重新下载：

1. 查看 Chrome 版本：地址栏输入 `chrome://version`
2. 前往 [Chrome for Testing](https://googlechromelabs.github.io/chrome-for-testing/) 下载对应版本的 `chromedriver-win32.zip`
3. 解压后将 `chromedriver.exe` 放到本项目目录下替换旧文件

---

## 使用方法

### 第1步：以调试模式启动 Chrome

按 **Win+R**，粘贴以下命令运行：

```
chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
```

> 如果提示找不到 chrome，需要将 Chrome 安装目录添加到系统环境变量 PATH。Chrome 通常在：
> `C:\Users\<用户名>\AppData\Local\Google\Chrome\Application`

### 第2步：登录课程平台

在刚打开的 Chrome 窗口中：

1. 打开 [https://dxpx.uestc.edu.cn/](https://dxpx.uestc.edu.cn/) 并登录
2. 进入课程中心：[https://dxpx.uestc.edu.cn/jjfz/lesson](https://dxpx.uestc.edu.cn/jjfz/lesson)

### 第3步：运行脚本

打开终端（PowerShell），进入项目目录：

```powershell
cd "你存放项目的路径"
```

选择模式：

```powershell
# 🔥 激进版（最快，15秒跳到末尾，约20秒/视频）
python jjfz_extreme.py

# ⚡ 快速版（渐进跳跃，30分钟视频约2-3分钟）
python jjfz_fast.py
```

---

## 模式对比

| 模式 | 速度 | 原理 | 风险 |
|---|---|---|---|
| **激进版** (`extreme`) | ~20秒/视频 | 播15秒 → 直接到末尾 → 心跳永不触发 | 未验证是否会被检测 |
| **快速版** (`fast`) | 30min视频≈2-3min | 播30秒→跳90秒→播20秒→循环 | 心跳渐进，较安全 |

---

## 激进版原理

```
播放15秒 → JS跳到视频末尾(duration-0.1) → ended触发 → 下一视频
```

网站每30秒向服务器上报一次播放进度：

```javascript
setInterval(function() {
    $.ajax({ url: "/jjfz/lesson/current_time", data: { time: video.currentTime } });
}, 30000);

player.on('ended', function() {
    clearInterval(timer);  // ← ended时清除心跳定时器
});
```

激进版在**15秒时跳到末尾**，触发 `ended` 事件 → 定时器被清除 → **心跳永不触发**。服务器只有一条 `resource_record` 记录，没有两次心跳做对比，无法检测到跳跃行为。

> 火狐浏览器手动拖进度条到末尾已验证此方式有效（服务器记录学时）。

---

## 快速版原理

```
播放30秒 → JS跳过90秒 → 播放20秒 → JS跳过90秒 → ... → 最后2分钟正常播完
```

采用**渐进跳跃**策略，每次跳跃后正常播放20秒，让心跳上报新位置。心跳数据看起来是"进度在推进"，而非一次性跳到末尾。

---

## 注意事项

| 注意事项 | 说明 |
|---|---|
| ❌ 不要最小化浏览器 | 网站检测标签页切换会自动暂停视频 |
| ❌ 不要开新标签页 | 在调试窗口内操作 |
| ❌ 不要倍速播放 | 网站强制重置为1x，且后台统计时长 |
| ⚠️ 5分钟暂停 | 网站每5分钟弹"继续"按钮，脚本会自动点 |

---

## 脚本说明

| 文件 | 用途 |
|---|---|
| `jjfz_extreme.py` | 超激进版（15秒跳到末尾） |
| `jjfz_fast.py` | 渐进快进版 |
| `fzdx.py` | 发展对象版（未更新，可能不兼容新版网站） |
| `chromedriver.exe` | Chrome 浏览器驱动 v148 |
| `save_page.py` | 诊断工具（调试用，抓取页面结构） |

---

## 常见问题

**Q: 运行时提示 Chrome 连接失败？**

Chrome 调试端口未启动。先运行：
```
chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
```

**Q: 运行后立即显示"全部课程学习完成"？**

不在课程列表主页。确保在 `https://dxpx.uestc.edu.cn/jjfz/lesson` 页面运行。

**Q: 激进版会不会被检测？**

激进版在心跳触发前（15秒 < 30秒）就跳到末尾 → `ended` 清除定时器 → 心跳永不发出。服务器只收到一条 `resource_record`，没有心跳对比数据。但**没有任何方案敢保证100%不被检测**，使用风险自负。
