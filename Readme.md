# 电子科技大学 / UESTC 积极分子培训视频自动播放脚本

> 本项目 Fork 自 [D4wnnn/uestc_dxpx_auto_play](https://github.com/D4wnnn/uestc_dxpx_auto_play)，感谢原作者的开源贡献。在原版基础上适配了2026年新版网站结构，并新增了快速版脚本。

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

选择运行模式：

```powershell
# 正常速度版（挂机慢放，最安全）
python jjfz.py

# 快速版（渐进式快进，30分钟视频约2-3分钟搞定）
python jjfz_fast.py
```

---

## 快速版原理

**导航**: 利用播放页侧边栏直接跳转下一个视频（无需返回课程列表），`color:red`=已完成自动跳过。

**快进策略**:
```
播放30秒 → JS跳过90秒 → 播放20秒 → JS跳过90秒 → ... → 最后2分钟正常播完
```

网站每30秒向服务器上报一次播放进度。快速版采用**渐进跳跃**策略，心跳数据看起来是"进度在推进"，而非一次性跳到末尾。通过监听 `player.on('ended')` 事件检测播放完成，更精准可靠。

**完成检测**: JS注入 `video.addEventListener('ended')`，比轮询 `00:00` 更可靠，消除竞态条件。

---

## 注意事项

| 注意事项 | 说明 |
|---|---|
| ❌ 不要最小化浏览器 | 网站检测标签页切换会自动暂停视频 |
| ❌ 不要开新标签页 | 在调试窗口内操作 |
| ❌ 不要倍速播放 | 网站强制重置为1x，且后台统计时长 |
| ✅ 推荐晚上挂机 | 正常版跑完11门课约需数小时 |
| ⚠️ 5分钟暂停 | 网站每5分钟弹"继续"按钮，脚本会自动点 |

---

## 脚本说明

| 文件 | 用途 |
|---|---|
| `jjfz.py` | 积极分子正常版 |
| `jjfz_fast.py` | 积极分子快速版 |
| `fzdx.py` | 发展对象版（未更新，可能不兼容新版网站） |
| `chromedriver.exe` | Chrome 浏览器驱动 |
| `save_page.py` | 诊断工具（调试用，抓取页面结构） |

---

## 常见问题

**Q: 运行时提示 "NoSuchElementException"？**

浏览器可能不在正确的页面上。确保在 `https://dxpx.uestc.edu.cn/jjfz/lesson` 页面再运行脚本。

**Q: 运行后立即显示"完成所有课程学习"？**

你可能不在课程列表主页，脚本找不到"开始学习"按钮。用 `self.wd.get(base_url)` 回到主页或手动导航。

**Q: 快速版会不会被检测？**

快速版采用渐进跳跃策略，每次跳90秒后正常播放20秒让心跳上报。相比直接跳到末尾，这种方式更安全。但**没有任何方案敢保证100%不被检测**，使用风险自负。
