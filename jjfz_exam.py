"""
积极分子自动刷题脚本 - LLM驱动版
使用DeepSeek API实时作答,支持单选题/多选题/判断题
支持从课程主页自动扫描并刷到85分以上

用法:
  1. chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
  2. 浏览器登录并进入 https://dxpx.uestc.edu.cn/jjfz/lesson
  3. python jjfz_exam.py

API Key: 需要在同目录下创建 key.txt 存放 DeepSeek API Key
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
import time, os, json, requests, re, sys

# 读取API Key
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(SCRIPT_DIR, "key.txt")
if os.path.exists(KEY_FILE):
    with open(KEY_FILE, "r") as f:
        DEEPSEEK_KEY = f.read().strip()
    if not DEEPSEEK_KEY:
        print("\n[错误] key.txt 内容为空！")
        print(f"请在 {KEY_FILE} 中写入你的 DeepSeek API Key")
        print("获取: https://platform.deepseek.com/api_keys")
        sys.exit(1)
else:
    print("\n[错误] 未找到 key.txt!")
    print(f"请在 {SCRIPT_DIR} 下创建 key.txt，写入你的 DeepSeek API Key")
    print("获取: https://platform.deepseek.com/api_keys")
    print("示例: echo sk-xxxxxxxxxxxxxxxxxxxxxxxx > key.txt")
    sys.exit(1)

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-chat"

# 验证Key有效性(发送一次最小请求)
print("验证 API Key...", end=" ", flush=True)
try:
    resp = requests.post(
        DEEPSEEK_URL,
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": "hi"}],
            "max_tokens": 1
        },
        headers={"Authorization": f"Bearer {DEEPSEEK_KEY}", "Content-Type": "application/json"},
        timeout=10
    )
    if resp.status_code == 200:
        print("✓ 有效")
    elif resp.status_code == 401:
        print("\n[错误] API Key 无效(401 Unauthorized)!")
        print("请检查 key.txt 中的 Key 是否正确")
        print("获取新 Key: https://platform.deepseek.com/api_keys")
        sys.exit(1)
    elif resp.status_code == 402:
        print("\n[错误] 账户余额不足(402 Payment Required)!")
        print("请充值: https://platform.deepseek.com/top_up")
        sys.exit(1)
    else:
        print(f"\n[警告] API 返回状态码 {resp.status_code}: {resp.text[:200]}")
        print("将尝试继续,如失败请检查 Key 和网络")
except requests.exceptions.Timeout:
    print("\n[错误] API 请求超时,请检查网络连接")
    sys.exit(1)
except Exception as e:
    print(f"\n[错误] 无法连接 DeepSeek API: {e}")
    print("请检查网络连接")
    sys.exit(1)

SYSTEM_PROMPT = """你是党史考试助手,根据题目选出正确答案。严格按格式回复,不要解释:

- 单选题/判断题: 一个字母,如 A
- 多选题: 所有正确字母,用|分隔,如 A|B|C
- 填空题: 直接输出答案文字,不超过20字,如 民主集中

重要: 多选题必须选出所有正确选项!"""



class ExamBot:
    def __init__(self):
        opt = Options()
        opt.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
        driver_path = os.path.join(SCRIPT_DIR, 'chromedriver.exe')
        try:
            self.wd = webdriver.Chrome(service=Service(driver_path), options=opt)
        except Exception:
            print("\n[错误] 无法连接Chrome调试端口!")
            print("请先运行: chrome.exe --remote-debugging-port=9222 --user-data-dir=\"D:/selenium_test\"")
            raise
        self.wd.implicitly_wait(3)
        self.total_llm_calls = 0

    def log(self, *args):
        print(*args, flush=True)

    # ====== LLM ======
    def _call_api(self, payload, retries=3):
        """带重试的API调用"""
        headers = {"Authorization": f"Bearer {DEEPSEEK_KEY}", "Content-Type": "application/json"}
        for attempt in range(retries):
            try:
                resp = requests.post(DEEPSEEK_URL, json=payload, headers=headers, timeout=20)
                if resp.status_code == 200:
                    return resp.json()
                self.log(f"  API状态{resp.status_code},重试{attempt+1}/{retries}")
            except Exception as e:
                self.log(f"  API错误(尝试{attempt+1}/{retries}): {e}")
                if attempt < retries - 1:
                    time.sleep(2 * (attempt + 1))  # 递增等待
        return None

    def _ask_llm(self, question, options_text, is_multi):
        qtype = "【多选题-必须选出所有正确选项】" if is_multi else "【单选题/判断题】"
        options_str = "\n".join(options_text)
        user_msg = f"""{qtype}
题目: {question}
选项:
{options_str}
请输出正确选项字母:"""

        payload = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg}
            ],
            "temperature": 0.1,
            "max_tokens": 60
        }
        self.total_llm_calls += 1
        data = self._call_api(payload)
        if not data:
            self.log("  LLM API调用失败(已重试)")
            return ["A"]
        raw = data["choices"][0]["message"]["content"].strip()
        self.log(f"  LLM原始返回: {raw}")
        letters = []
        for ch in raw.upper():
            if 'A' <= ch <= 'H':
                letters.append(ch)
        if not letters:
            letters = ["A"]
        seen = set()
        result = []
        for l in letters:
            if l not in seen:
                seen.add(l)
                result.append(l)
        return result

    # ====== 填空题专用 ======
    def _ask_llm_blank(self, question):
        """填空题: 返回纯文本答案"""
        payload = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": "你是党史考试助手。根据题目给出填空答案,只输出答案文字,不超过20字,不要解释。如: 民主集中制"},
                {"role": "user", "content": f"填空题: {question}\n答案:"}
            ],
            "temperature": 0.1,
            "max_tokens": 30
        }
        self.total_llm_calls += 1
        data = self._call_api(payload)
        if not data:
            self.log("  LLM填空API调用失败(已重试)")
            return ""
        raw = data["choices"][0]["message"]["content"].strip()
        self.log(f"  LLM填空: {raw}")
        raw = re.sub(r'^[：:、，,。\.\s]+|[：:、，,。\.\s]+$', '', raw)
        return raw

    def _answer_fill_blank(self, blank_info, answer_text):
        """填写填空题并触发提交"""
        if not answer_text:
            self.log("  [警告] LLM未返回填空答案")
            return
        try:
            inp = blank_info['__blank_input']
            # 清空并输入答案
            inp.clear()
            inp.send_keys(answer_text)
            self.log(f"  填入: {answer_text}")
            time.sleep(0.5)
            # 触发blur事件提交答案
            self.wd.execute_script("arguments[0].dispatchEvent(new Event('blur'));", inp)
            time.sleep(0.3)
            # 点击保存按钮
            try:
                save_btn = self.wd.find_element(By.CSS_SELECTOR, '.n_exam_pages a')
                if save_btn.is_displayed():
                    save_btn.click()
                    time.sleep(0.3)
            except Exception:
                pass
            self._check_answer_recorded()
        except Exception as e:
            self.log(f"  填空失败: {e}")

    # ====== 题目读取 ======
    def _read_question(self):
        self.wd.implicitly_wait(0)
        try:
            q = self.wd.find_element(By.CSS_SELECTOR, '.exam_h2').text.strip()
            q = re.sub(r'^\d+\.\s*', '', q)
        except Exception:
            q = ""
        # 检测填空题(重试3次,防止AJAX还没加载完)
        for _ in range(3):
            try:
                blank_input = self.wd.find_element(By.CSS_SELECTOR, '.summary_question')
                qid = blank_input.get_attribute('qid') or ''
                self.wd.implicitly_wait(3)
                self.log(f"  题型: 填空题")
                return q, {'__blank_qid': qid, '__blank_input': blank_input}, [], False
            except Exception:
                time.sleep(0.3)
        # 检查是否题目区域有"填空题"标题
        try:
            if '填空' in self.wd.find_element(By.CSS_SELECTOR, '.e_cont_title').text:
                time.sleep(0.5)
                for _ in range(3):
                    try:
                        blank_input = self.wd.find_element(By.CSS_SELECTOR, '.summary_question')
                        qid = blank_input.get_attribute('qid') or ''
                        self.wd.implicitly_wait(3)
                        self.log(f"  题型: 填空题(重检)")
                        return q, {'__blank_qid': qid, '__blank_input': blank_input}, [], False
                    except Exception:
                        time.sleep(0.5)
        except Exception:
            pass

        is_multi = False
        inputs = self.wd.find_elements(By.CSS_SELECTOR, '.answer_list_box input, .answer_list input')
        for inp in inputs:
            if inp.get_attribute('type') == 'checkbox':
                is_multi = True
                break
        options = {}
        option_texts = []
        for ul_sel in ['.answer_list_box ul', '.answer_list ul']:
            try:
                lis = self.wd.find_elements(By.CSS_SELECTOR, f'{ul_sel} li')
                if lis:
                    for i, li in enumerate(lis):
                        try:
                            inp = li.find_element(By.CSS_SELECTOR, 'input')
                            val = inp.get_attribute('value')
                            label = li.find_element(By.CSS_SELECTOR, 'label')
                            txt_raw = label.get_attribute('innerText') or label.text or ''
                            txt = re.sub(r'<[^>]+>', '', txt_raw).strip()
                            if not txt:
                                txt = li.text.strip()
                            letter = chr(65 + i)
                            options[letter] = val
                            option_texts.append(f"{letter}. {txt}")
                        except Exception:
                            pass
                    if options:
                        break
            except Exception:
                pass
        self.wd.implicitly_wait(3)
        self.log(f"  题型: {'多选' if is_multi else '单选/判断'} | 选项数: {len(options)}")
        return q, options, option_texts, is_multi

    # ====== 点击答案 ======
    def _click_answer(self, letters, options):
        clicked = False
        for letter in letters:
            if letter not in options:
                self.log(f"  [警告] 选项{letter}不存在,可用: {list(options.keys())}")
                continue
            val = options[letter]
            try:
                inp = self.wd.find_element(By.CSS_SELECTOR, f'input[value="{val}"]')
                self.wd.execute_script("""
                    var inp = arguments[0];
                    var label = inp.closest('label');
                    if (label) { label.click(); }
                    else { inp.click(); }
                """, inp)
                self.log(f"  已选: {letter}")
                time.sleep(0.4)
                clicked = True
            except Exception as e:
                self.log(f"  点击{letter}失败: {e}")
        if clicked:
            time.sleep(1)
            self._check_answer_recorded()

    def _check_answer_recorded(self):
        try:
            qnum_text = self.wd.find_element(By.CSS_SELECTOR, '.exam_pages span').text.strip()
            qnum = int(qnum_text.split('/')[0])
            for ul in self.wd.find_elements(By.CSS_SELECTOR, '.exam_ul'):
                for li in ul.find_elements(By.CSS_SELECTOR, 'li'):
                    if li.text.strip() == str(qnum):
                        if 'done' in (li.get_attribute('class') or ''):
                            self.log(f"  答题卡第{qnum}题已标记done ✓")
                        return
        except Exception:
            pass

    # ====== 单次测试 ======
    def _take_one_exam(self):
        self.log(f"\n{'='*40}")
        self.log(f"开始答题(自动检测终点)")
        self.log(f"{'='*40}")
        seen_questions = set()  # 防重复
        while True:
            qnum = self._get_current_qnum()
            if qnum in seen_questions:
                self.log(f"  [跳过] 第{qnum}题已答过,可能AJAX未完成")
                if not self._click_next(): break; continue
            seen_questions.add(qnum)
            self.log(f"\n--- 第{qnum}题 (已答{len(seen_questions)-1}题) ---")

            # 读题前先确保内容已渲染(最多等3秒)
            for _ in range(6):
                try:
                    if len(self.wd.find_element(By.CSS_SELECTOR, '.exam_h2').text.strip()) > 5:
                        break
                except Exception:
                    pass
                time.sleep(0.5)

            q, options, option_texts, is_multi = self._read_question()
            if not q:
                self.log("  [错误] 题目读取失败,尝试跳题")
                if not self._click_next(): break; continue

            # 填空题
            if isinstance(options, dict) and '__blank_qid' in options:
                self.log(f"  题目: {q[:80]}...")
                a = self._ask_llm_blank(q)
                self._answer_fill_blank(options, a)
                if not self._click_next(): break; continue

            if not options:
                self.log("  [错误] 选项读取失败,尝试跳题")
                if not self._click_next(): break; continue

            self.log(f"  题目: {q[:80]}...")
            letters = self._ask_llm(q, option_texts, is_multi)
            valid = [l for l in letters if l in options]
            if not valid:
                self.log(f"  [警告] LLM返回{letters}不匹配,默认选A")
                valid = ["A"]
            self.log(f"  最终选择: {valid}")
            self._click_answer(valid, options)
            if not self._click_next():
                break
        self.log(f"\n===== 全部作答完成,LLM调用{self.total_llm_calls}次 =====")
        return self._submit_and_get_score()

    def _get_current_qnum(self):
        """获取当前题号"""
        try:
            txt = self.wd.find_element(By.CSS_SELECTOR, '.exam_pages span').text.strip()
            return int(txt.split('/')[0])
        except Exception:
            return 0

    def _click_next(self):
        """点击下一题,轮询等待题号变化(最多等4s)"""
        before = self._get_current_qnum()
        # 点下一题
        try:
            btn = self.wd.find_element(By.CSS_SELECTOR, '#next_question')
            if btn.is_displayed():
                btn.click()
        except Exception:
            try:
                lis = self.wd.find_elements(By.CSS_SELECTOR, '.exam_ul li')
                if before < len(lis):
                    lis[before].click()
            except Exception:
                pass
        # 轮询直到题号变化或超时
        for _ in range(8):
            time.sleep(0.5)
            after = self._get_current_qnum()
            if after != before:
                # 等新题目DOM渲染完成
                time.sleep(0.5)
                return True
        return False

    def _submit_and_get_score(self):
        time.sleep(2)
        try:
            self.wd.find_element(By.CSS_SELECTOR, '#submit_exam').click()
            time.sleep(1)
        except Exception as e:
            self.log(f"交卷失败: {e}")
            return 0
        try:
            confirm = self.wd.find_element(By.CSS_SELECTOR, 'a.public_submit')
            if confirm.is_displayed():
                self.log("确认交卷...")
                confirm.click()
                time.sleep(4)
        except Exception:
            pass
        return self._read_score()

    def _read_score(self):
        try:
            score = int(self.wd.find_element(By.CSS_SELECTOR, '#score_rate1').text.strip())
            pass_status = correct = wrong = "?"
            try:
                pass_status = self.wd.find_element(By.CSS_SELECTOR, '.exam_submit_text').text.strip()
            except Exception:
                pass
            try:
                spans = self.wd.find_elements(By.CSS_SELECTOR, '.exam_submit_span b')
                if len(spans) >= 2:
                    correct = spans[0].text.strip()
                    wrong = spans[1].text.strip()
            except Exception:
                pass
            self.log(f"得分: {score} | 对: {correct} | 错: {wrong} | {pass_status}")
            return score
        except Exception as e:
            self.log(f"读取分数失败: {e}")
            return 0

    # ====== 课程主页扫描(只存lesson_id,不存元素) ======
    def _scan_courses(self):
        """扫描课程主页,返回 (name, lesson_id, score) 列表(无Selenium元素)"""
        courses = []
        items = self.wd.find_elements(By.CSS_SELECTOR, 'ul.lesson_c_ul > li')
        for item in items:
            try:
                name = item.find_element(By.CSS_SELECTOR, 'h2').text.strip()
                dds = item.find_elements(By.CSS_SELECTOR, 'dl.lesson_center_dl dd')
                total_req = done_req = 0
                score = 0
                test_count = "0"
                for dd in dds:
                    txt = dd.text.strip()
                    if '必读课件' in txt and '已完成' not in txt:
                        m = re.search(r'\d+', txt); total_req = int(m.group()) if m else 0
                    elif '已完成必读课件' in txt:
                        m = re.search(r'\d+', txt); done_req = int(m.group()) if m else 0
                    elif '最高成绩' in txt:
                        m = re.search(r'\d+', txt); score = int(m.group()) if m else 0
                    elif '测试次数' in txt:
                        m = re.search(r'\d+', txt); test_count = m.group() if m else "0"

                # 提取 lesson_id
                lesson_id = ""
                has_exam_btn = False
                try:
                    exam_btn = item.find_element(By.CSS_SELECTOR, 'a.self_text')
                    href = exam_btn.get_attribute('href') or ''
                    m = re.search(r'lesson_id=(\d+)', href)
                    lesson_id = m.group(1) if m else ""
                    has_exam_btn = True
                except Exception:
                    pass

                videos_done = (total_req > 0 and total_req == done_req)
                need_exam = score < 85

                self.log(f"\n{name}")
                self.log(f"  课件: {done_req}/{total_req} | 成绩: {score} | 测试: {test_count}")
                self.log(f"  视频完成: {'是' if videos_done else '否'} | 需刷题: {'是' if need_exam else '否(≥85)'}")

                if has_exam_btn and videos_done and need_exam:
                    courses.append((name, lesson_id, score))
                elif has_exam_btn and not videos_done:
                    self.log("  [跳过] 视频未完成,无法自测")
                elif not has_exam_btn:
                    self.log("  [跳过] 无自测按钮")
            except Exception as e:
                self.log(f"  解析失败: {e}")
        return courses

    # ====== 主流程 ======
    def run_full(self):
        """从课程主页开始扫描并刷所有<85分的课"""
        self.log("=" * 50)
        self.log("开始扫描课程主页...")
        self.log("=" * 50)

        courses = self._scan_courses()
        if not courses:
            self.log("\n没有需要刷题的课程!")
            return

        self.log(f"\n{'='*50}")
        self.log(f"共{len(courses)}门课需要刷题")
        self.log(f"{'='*50}")

        for idx, (name, lesson_id, prev_score) in enumerate(courses):
            self.log(f"\n{'#'*50}")
            self.log(f"刷题 {idx+1}/{len(courses)}: {name} (上次{prev_score}分)")
            self.log(f"{'#'*50}")

            # 用URL直接导航到自测页面(避免元素过期)
            exam_url = f"https://dxpx.uestc.edu.cn/jjfz/lesson/exam?lesson_id={lesson_id}"
            self.log(f"  导航至: {exam_url}")
            self.wd.get(exam_url)
            time.sleep(3)
            self._handle_popups()

            if 'exam' not in self.wd.current_url:
                self.log("  未进入考试页面,跳过")
                continue

            # 循环刷题直到≥85(最多3次)
            for attempt in range(1, 4):
                self.log(f"\n  --- 第{attempt}次尝试 ---")
                score = self._take_one_exam()
                if score >= 85:
                    self.log(f"  ✓ 达标! {score}分 ≥ 85分")
                    break
                elif attempt < 3:
                    self.log(f"  ✗ {score}分 < 85分,重试...")
                    try:
                        retry = self.wd.find_element(By.CSS_SELECTOR, 'a.submit_btn1')
                        if retry.is_displayed():
                            retry.click()
                            time.sleep(3)
                            self._handle_popups()
                            continue
                    except Exception:
                        pass
                    # 回退: 直接重新导航
                    self.wd.get(exam_url)
                    time.sleep(3)
                    self._handle_popups()
                else:
                    self.log(f"  已达最大重试,最终{score}分")

        self.wd.get("https://dxpx.uestc.edu.cn/jjfz/lesson")
        time.sleep(2)
        self.log("\n===== 全部刷题完成! =====")

    def _handle_popups(self):
        for sel in ['a.public_submit', 'a.public_cancel']:
            try:
                el = self.wd.find_element(By.CSS_SELECTOR, sel)
                if el.is_displayed():
                    el.click()
                    time.sleep(0.5)
            except Exception:
                pass

    def run_single(self):
        if 'exam' in self.wd.current_url:
            score = self._take_one_exam()
            self.log(f"\n最终得分: {score}")
        else:
            self.log("当前不在考试页面,自动启用全自动模式")
            self.run_full()


if __name__ == '__main__':
    bot = ExamBot()
    url = bot.wd.current_url
    if 'exam' in url and 'result' not in url:
        bot.log("检测到考试页面,执行单次测试")
        bot.run_single()
    else:
        bot.log("自动扫描课程主页并刷题")
        bot.run_full()
