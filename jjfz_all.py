"""
积极分子一键完成脚本
自动判断: 视频未刷完 → 先刷课; 视频已刷完 → 刷题至85分+
按课程顺序逐个处理,直到全部完成

用法:
  1. chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"
  2. 浏览器登录并进入 https://dxpx.uestc.edu.cn/jjfz/lesson
  3. python jjfz_all.py
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
import time, os, re, sys, requests

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(SCRIPT_DIR, "key.txt")

# ====== 初始化 ======
def load_key():
    if not os.path.exists(KEY_FILE):
        print("[警告] 未找到 key.txt,将只刷课不刷题")
        print(f"如需AI刷题请创建 {KEY_FILE} 并写入DeepSeek API Key")
        print("获取: https://platform.deepseek.com/api_keys")
        return None
    with open(KEY_FILE) as f:
        key = f.read().strip()
    if not key:
        print("[警告] key.txt 为空,将只刷课不刷题")
        return None
    # 验证
    print("验证 API Key...", end=" ", flush=True)
    try:
        r = requests.post("https://api.deepseek.com/chat/completions",
            json={"model":"deepseek-chat","messages":[{"role":"user","content":"hi"}],"max_tokens":1},
            headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"},timeout=10)
        if r.status_code == 200:
            print("✓")
            return key
        elif r.status_code == 401:
            print("无效!"); return None
        elif r.status_code == 402:
            print("余额不足!"); return None
        else:
            print(f"状态{r.status_code}"); return key
    except Exception:
        print("连接失败!"); return None

opt = Options()
opt.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
driver_path = os.path.join(SCRIPT_DIR, 'chromedriver.exe')
try:
    wd = webdriver.Chrome(service=Service(driver_path), options=opt)
except Exception:
    print("\n[错误] 无法连接Chrome! 请先启动调试模式:")
    print('chrome.exe --remote-debugging-port=9222 --user-data-dir="D:/selenium_test"')
    sys.exit(1)
wd.implicitly_wait(5)
DEEPSEEK_KEY = load_key()
BASE_URL = "https://dxpx.uestc.edu.cn/jjfz/lesson"

def log(*args):
    print(*args, flush=True)

# ====== 弹窗 ======
def dismiss():
    try:
        wd.execute_script("""
            ['.public_mask','.public_cont','.public_cont1'].forEach(function(s){
                var e=document.querySelector(s); if(e)e.remove();
            });
        """)
    except Exception: pass

def handle_popups():
    for s in ['a.public_submit','a.public_cancel']:
        try:
            el = wd.find_element(By.CSS_SELECTOR, s)
            if el.is_displayed(): el.click(); time.sleep(0.3)
        except Exception: pass

# ====== 刷课模块(精简自jjfz_extreme.py) ======
def click_play_button():
    handle_popups()
    for s in ['button.plyr__control--overlaid','button[data-plyr="play"]','.plyr__control--overlaid']:
        try:
            el = wd.find_element(By.CSS_SELECTOR, s)
            if el.is_displayed(): el.click(); time.sleep(1); return True
        except Exception: pass
    return False

def inject_ended():
    wd.execute_script("""
        window.__videoDone=false;
        try{Object.defineProperty(window.location,'reload',{value:function(){},writable:false});}
        catch(e){window.location.reload=function(){};}
        var v=document.getElementById('video');
        if(v){if(v.ended||v.currentTime>=v.duration-0.5)window.__videoDone=true;
        v.addEventListener('ended',function(){window.__videoDone=true;});}
    """)

def wait_ajax_record():
    wd.implicitly_wait(0)
    for _ in range(4):
        try:
            if wd.find_element(By.CSS_SELECTOR,'a.public_submit').is_displayed(): return
        except Exception: pass
        time.sleep(0.5)

def seek_to_end(title=""):
    log(f"  刷课: {title}")
    inject_ended()
    if wd.execute_script("return window.__videoDone;"):
        log("  已完成,跳过"); return
    wd.implicitly_wait(0)
    for _ in range(2):
        handle_popups()
        if wd.execute_script("return window.__videoDone;"): return
        time.sleep(1)
    wd.execute_script("var v=document.getElementById('video');if(v&&v.duration>0)v.currentTime=v.duration;")
    for _ in range(3):
        if wd.execute_script("return window.__videoDone;"):
            log("  [ended] 完成!")
            wait_ajax_record()
            return
        time.sleep(1)

def build_queue():
    queue = []
    completed = set()
    items = wd.find_elements(By.CSS_SELECTOR, '.video_lists ul li')
    for item in items:
        try:
            link = item.find_element(By.CSS_SELECTOR, 'a')
            href = link.get_attribute('href') or ''
            style = link.get_attribute('style') or ''
            if 'color:red' in style or 'color: red' in style:
                completed.add(href); continue
            title = link.text.strip()
            dur = ''
            try: dur = item.find_element(By.CSS_SELECTOR,'span').text.strip()
            except Exception: pass
            queue.append((href, title, dur))
        except Exception: pass
    return queue, completed

def process_play_page():
    queue, completed = build_queue()
    queued = [(h,t,d) for h,t,d in queue if h not in completed]
    if not queued:
        try:
            wd.find_element(By.CSS_SELECTOR,'video#video')
            inject_ended()
            if not wd.execute_script("return window.__videoDone;"):
                log("  当前页面有未播视频")
                click_play_button()
                seek_to_end("当前视频")
        except Exception: pass
        return
    log(f"  侧边栏共{len(queued)}个待播视频")
    for href, title, dur in queued:
        wd.get(href); time.sleep(2)
        click_play_button()
        seek_to_end(title)
    wd.implicitly_wait(5)

def enter_item(item):
    course_url = wd.current_url
    subs = [a for a in item.find_elements(By.CSS_SELECTOR,'div.lesson1_a dl dd a') if a.is_displayed()]
    if subs:
        subs[0].click(); time.sleep(2); dismiss()
        process_play_page(); wd.get(course_url); time.sleep(2); dismiss()
    else:
        try: link = item.find_element(By.CSS_SELECTOR,'div.l_list_right > h2 > a')
        except Exception: link = item.find_element(By.CSS_SELECTOR,'a.lesson1_img')
        href = link.get_attribute('href')
        wd.get(href) if href else link.click()
        time.sleep(2); dismiss()
        process_play_page(); wd.get(course_url); time.sleep(2); dismiss()

def process_course_page():
    for btn in wd.find_elements(By.CSS_SELECTOR,'.sub_key_click'):
        try: btn.click(); time.sleep(0.3)
        except Exception: pass
    items = wd.find_elements(By.CSS_SELECTOR,'div.lesson1_lists ul > li')
    for i in range(len(items)):
        items = wd.find_elements(By.CSS_SELECTOR,'div.lesson1_lists ul > li')
        if i >= len(items): break
        item = items[i]
        if item.find_elements(By.CSS_SELECTOR,'.lesson_pass'):
            try: t = item.find_element(By.CSS_SELECTOR,'h2 a').get_attribute('title')
            except Exception: t = f"条目{i+1}"
            log(f"  [{i+1}/{len(items)}] {t} - 已完成,跳过"); continue
        for btn in wd.find_elements(By.CSS_SELECTOR,'.sub_key_click'):
            try:
                p = btn.find_element(By.XPATH,'./ancestor::li')
                if p.find_elements(By.CSS_SELECTOR,'div.lesson1_a.hidden'): btn.click(); time.sleep(0.3)
            except Exception: pass
        try: t = item.find_element(By.CSS_SELECTOR,'h2 a').get_attribute('title')
        except Exception: t = f"条目{i+1}"
        log(f"\n  [{i+1}/{len(items)}] {t}")
        enter_item(item)

def process_all_pages():
    pg = 1
    while True:
        log(f"\n--- 第{pg}页 ---")
        process_course_page()
        try:
            n = wd.find_element(By.LINK_TEXT,"下一页")
            if n.is_displayed(): n.click(); time.sleep(2); pg+=1
            else: break
        except Exception: break
    log(f"  共{pg}页")

def brush_videos(lesson_name, lesson_id):
    """刷完一课的所有视频"""
    log(f"\n🎬 刷课: {lesson_name}")
    wd.get(BASE_URL); time.sleep(2)
    btns = wd.find_elements(By.CSS_SELECTOR,'div.lesson_center_a a.study')
    # 找到对应课程的按钮
    clicked = False
    for btn in btns:
        try:
            href = btn.get_attribute('url') or ''
            if lesson_id in href:
                btn.click(); time.sleep(2); dismiss()
                try:
                    tab = wd.find_element(By.CSS_SELECTOR,'div.lesson1_right a[href*="required=1"]')
                    if tab.is_displayed(): tab.click(); time.sleep(2)
                except Exception: pass
                dismiss()
                process_all_pages()
                clicked = True
                break
        except Exception: pass
    if not clicked:
        log("  未找到对应按钮,跳过")

# ====== 刷题模块(精简自jjfz_exam.py) ======
SYSTEM_PROMPT = """你是党史考试助手,根据题目选出正确答案。严格按格式回复,不要解释:
- 单选题/判断题: 一个字母,如 A
- 多选题: 所有正确字母,用|分隔,如 A|B|C
- 填空题: 直接输出答案文字,不超过20字
重要: 多选题必须选出所有正确选项!"""

def call_api(payload, retries=3):
    h = {"Authorization":f"Bearer {DEEPSEEK_KEY}","Content-Type":"application/json"}
    for attempt in range(retries):
        try:
            r = requests.post("https://api.deepseek.com/chat/completions",json=payload,headers=h,timeout=20)
            if r.status_code == 200: return r.json()
            log(f"  API状态{r.status_code},重试{attempt+1}/{retries}")
        except Exception as e:
            log(f"  API错误(尝试{attempt+1}/{retries}): {e}")
            if attempt < retries-1: time.sleep(2*(attempt+1))
    return None

def ask_llm(question, options_text, is_multi):
    qtype = "【多选题-必须选出所有正确选项】" if is_multi else "【单选题/判断题】"
    opts = "\n".join(options_text)
    payload = {"model":"deepseek-chat","messages":[
        {"role":"system","content":SYSTEM_PROMPT},
        {"role":"user","content":f"{qtype}\n题目: {question}\n选项:\n{opts}\n请输出正确选项字母:"}
    ],"temperature":0.1,"max_tokens":60}
    data = call_api(payload)
    if not data: log("  LLM失败"); return ["A"]
    raw = data["choices"][0]["message"]["content"].strip()
    log(f"  LLM: {raw}")
    letters = [ch for ch in raw.upper() if 'A'<=ch<='H']
    return list(dict.fromkeys(letters)) or ["A"]

def read_question():
    wd.implicitly_wait(0)
    try: q = re.sub(r'^\d+\.\s*','',wd.find_element(By.CSS_SELECTOR,'.exam_h2').text.strip())
    except Exception: q = ""
    # 填空(重试防止AJAX未加载)
    for _ in range(3):
        try:
            inp = wd.find_element(By.CSS_SELECTOR,'.summary_question')
            qid = inp.get_attribute('qid') or ''
            wd.implicitly_wait(3)
            log(f"  题型: 填空题")
            return q, {'__blank_qid':qid,'__blank':inp}, [], False
        except Exception: time.sleep(0.3)
    try:
        if '填空' in wd.find_element(By.CSS_SELECTOR,'.e_cont_title').text:
            time.sleep(0.5)
            for _ in range(3):
                try:
                    inp = wd.find_element(By.CSS_SELECTOR,'.summary_question')
                    qid = inp.get_attribute('qid') or ''
                    wd.implicitly_wait(3)
                    log(f"  题型: 填空题(重检)")
                    return q, {'__blank_qid':qid,'__blank':inp}, [], False
                except Exception: time.sleep(0.5)
    except Exception: pass
    is_multi = any(ip.get_attribute('type')=='checkbox' for ip in
        wd.find_elements(By.CSS_SELECTOR,'.answer_list_box input, .answer_list input'))
    options = {}; option_texts = []
    for ul_sel in ['.answer_list_box ul','.answer_list ul']:
        try:
            for i, li in enumerate(wd.find_elements(By.CSS_SELECTOR,f'{ul_sel} li')):
                try:
                    inp = li.find_element(By.CSS_SELECTOR,'input')
                    val = inp.get_attribute('value')
                    label = li.find_element(By.CSS_SELECTOR,'label')
                    txt = re.sub(r'<[^>]+>','',label.get_attribute('innerText') or label.text or '').strip()
                    if not txt: txt = li.text.strip()
                    options[chr(65+i)] = val
                    option_texts.append(f"{chr(65+i)}. {txt}")
                except Exception: pass
            if options: break
        except Exception: pass
    wd.implicitly_wait(3)
    return q, options, option_texts, is_multi

def ask_llm_blank(question):
    payload = {"model":"deepseek-chat","messages":[
        {"role":"system","content":"你是党史考试助手。给出填空答案,只输出答案文字,不超过20字,不要解释。"},
        {"role":"user","content":f"填空题: {question}\n答案:"}
    ],"temperature":0.1,"max_tokens":30}
    data = call_api(payload)
    if not data: log("  LLM填空失败"); return ""
    raw = data["choices"][0]["message"]["content"].strip()
    log(f"  LLM填空: {raw}")
    return re.sub(r'^[：:、，,。\.\s]+|[：:、，,。\.\s]+$','',raw)

def answer_fill_blank(blank_info, answer_text):
    if not answer_text: log("  [警告] LLM未返回填空答案"); return
    try:
        inp = blank_info['__blank']
        inp.clear(); inp.send_keys(answer_text)
        log(f"  填入: {answer_text}"); time.sleep(0.5)
        wd.execute_script("arguments[0].dispatchEvent(new Event('blur'));",inp)
        time.sleep(0.3)
        try:
            sv = wd.find_element(By.CSS_SELECTOR,'.n_exam_pages a')
            if sv.is_displayed(): sv.click(); time.sleep(0.3)
        except Exception: pass
    except Exception as e: log(f"  填空失败: {e}")

def click_answer(letters, options):
    for l in letters:
        if l not in options: log(f"  [警告] 选项{l}不存在"); continue
        try:
            inp = wd.find_element(By.CSS_SELECTOR,f'input[value="{options[l]}"]')
            wd.execute_script("var i=arguments[0];var lb=i.closest('label');if(lb)lb.click();else i.click();",inp)
            log(f"  已选: {l}"); time.sleep(0.4)
        except Exception as e: log(f"  点击{l}失败: {e}")
    time.sleep(1)

def get_current_qnum():
    try: return int(wd.find_element(By.CSS_SELECTOR,'.exam_pages span').text.strip().split('/')[0])
    except Exception: return 0

def click_next():
    """点下一题并轮询等待题号变化(最多4s)"""
    b = get_current_qnum()
    try:
        btn = wd.find_element(By.CSS_SELECTOR,'#next_question')
        if btn.is_displayed(): btn.click()
    except Exception:
        try:
            lis = wd.find_elements(By.CSS_SELECTOR,'.exam_ul li')
            if b < len(lis): lis[b].click()
        except Exception: pass
    for _ in range(8):
        time.sleep(0.5)
        a = get_current_qnum()
        if a != b: time.sleep(0.5); return True
    return False

def submit_and_get_score():
    time.sleep(2)
    try: wd.find_element(By.CSS_SELECTOR,'#submit_exam').click(); time.sleep(1)
    except Exception: return 0
    try:
        c = wd.find_element(By.CSS_SELECTOR,'a.public_submit')
        if c.is_displayed(): c.click(); time.sleep(4)
    except Exception: pass
    return read_score()

def read_score():
    try:
        s = int(wd.find_element(By.CSS_SELECTOR,'#score_rate1').text.strip())
        correct = wrong = "?"
        try:
            sp = wd.find_elements(By.CSS_SELECTOR,'.exam_submit_span b')
            if len(sp)>=2: correct=sp[0].text.strip(); wrong=sp[1].text.strip()
        except Exception: pass
        log(f"得分: {s} | 对: {correct} | 错: {wrong}")
        return s
    except Exception: return 0

def brush_exam(name, lesson_id):
    """刷一课的自测到85分以上"""
    log(f"\n🤖 刷题: {name} (目标85分)")
    if not DEEPSEEK_KEY:
        log("  无API Key,跳过刷题")
        return
    exam_url = f"https://dxpx.uestc.edu.cn/jjfz/lesson/exam?lesson_id={lesson_id}"
    for attempt in range(1, 4):
        log(f"\n  --- 第{attempt}次 ---")
        wd.get(exam_url); time.sleep(3); handle_popups()
        if 'exam' not in wd.current_url:
            log("  未进入考试页面,跳过"); return
        seen = set()
        while True:
            qnum = get_current_qnum()
            if qnum in seen:
                log(f"  [跳过] 第{qnum}题已答过")
                if not click_next(): break; continue
            seen.add(qnum)
            log(f"\n  第{qnum}题 (已答{len(seen)-1}题)")
            # 等渲染
            for _ in range(6):
                try:
                    if len(wd.find_element(By.CSS_SELECTOR,'.exam_h2').text.strip()) > 5: break
                except Exception: pass
                time.sleep(0.5)
            q, opts, otexts, multi = read_question()
            if not q:
                log("  读取失败,跳过")
                if not click_next(): break; continue
            log(f"  题: {q[:60]}...")
            if isinstance(opts, dict) and '__blank_qid' in opts:
                answer_fill_blank(opts, ask_llm_blank(q))
                if not click_next(): break; continue
            if not opts:
                log("  选项失败,跳过")
                if not click_next(): break; continue
            valid = [l for l in ask_llm(q,otexts,multi) if l in opts] or ["A"]
            log(f"  选: {valid}")
            click_answer(valid, opts)
            if not click_next(): break
        score = submit_and_get_score()
        if score >= 85:
            log(f"  ✓ 达标! {score}≥85"); return
        elif attempt < 3:
            log(f"  ✗ {score}<85,重试...")
            try:
                retry = wd.find_element(By.CSS_SELECTOR,'a.submit_btn1')
                if retry.is_displayed(): retry.click(); time.sleep(3); handle_popups(); continue
            except Exception: pass
        else:
            log(f"  最终{score}分")

# ====== 主流程 ======
def scan_courses():
    """扫描所有课程,返回 (name, lesson_id, videos_done, exam_score) 列表"""
    wd.get(BASE_URL); time.sleep(2); dismiss()
    courses = []
    for item in wd.find_elements(By.CSS_SELECTOR, 'ul.lesson_c_ul > li'):
        try:
            name = item.find_element(By.CSS_SELECTOR,'h2').text.strip()
            dds = item.find_elements(By.CSS_SELECTOR,'dl.lesson_center_dl dd')
            total_req = done_req = score = 0
            for dd in dds:
                txt = dd.text.strip()
                if '必读课件' in txt and '已完成' not in txt:
                    m = re.search(r'\d+',txt); total_req = int(m.group()) if m else 0
                elif '已完成必读课件' in txt:
                    m = re.search(r'\d+',txt); done_req = int(m.group()) if m else 0
                elif '最高成绩' in txt:
                    m = re.search(r'\d+',txt); score = int(m.group()) if m else 0
            lesson_id = ""
            try:
                href = item.find_element(By.CSS_SELECTOR,'a.self_text').get_attribute('href') or ''
                m = re.search(r'lesson_id=(\d+)',href)
                lesson_id = m.group(1) if m else ""
            except Exception: pass
            if not lesson_id:
                try:
                    href = item.find_element(By.CSS_SELECTOR,'a.study').get_attribute('url') or ''
                    m = re.search(r'lesson_id=(\d+)',href)
                    lesson_id = m.group(1) if m else ""
                except Exception: pass
            videos_done = (total_req > 0 and total_req == done_req)
            need = "刷题" if (videos_done and score < 85) else ("刷课" if not videos_done else "✓完成")
            log(f"{name}: 课件{done_req}/{total_req} 成绩{score} → {need}")
            courses.append((name, lesson_id, videos_done, score))
        except Exception as e:
            log(f"扫描失败: {e}")
    return courses

def run():
    log("="*50)
    log("一键完成脚本 — 先刷课后刷题")
    log("="*50)
    courses = scan_courses()
    if not courses:
        log("未找到课程!"); return

    # 统计
    need_videos = [c for c in courses if not c[2]]
    need_exam = [c for c in courses if c[2] and c[3] < 85]
    done_all = [c for c in courses if c[2] and c[3] >= 85]
    log(f"\n需刷课: {len(need_videos)}门 | 需刷题: {len(need_exam)}门 | 已完成: {len(done_all)}门")

    for name, lid, videos_done, score in courses:
        if videos_done and score >= 85:
            log(f"\n✓ {name}: 课件+成绩均完成,跳过")
            continue
        if not videos_done:
            brush_videos(name, lid)
        # 刷完课重新检查成绩
        wd.get(BASE_URL); time.sleep(2)
        # 重新扫描该课程状态
        for item in wd.find_elements(By.CSS_SELECTOR,'ul.lesson_c_ul > li'):
            try:
                href = item.find_element(By.CSS_SELECTOR,'a.self_text').get_attribute('href') or ''
                if lid in href:
                    dds = item.find_elements(By.CSS_SELECTOR,'dl.lesson_center_dl dd')
                    for dd in dds:
                        if '最高成绩' in dd.text.strip():
                            m = re.search(r'\d+',dd.text.strip())
                            score = int(m.group()) if m else 0
                    break
            except Exception: pass
        if score < 85:
            brush_exam(name, lid)

    log("\n===== 全部完成! =====")

if __name__ == '__main__':
    run()
