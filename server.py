#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ai书来话长 · 抖音读书号制作软件（免安装版）
双击 start.bat 启动，浏览器打开操作界面。
功能：文案生成（模板/AI接口）→ 配音 → 选免费素材 → 一键合成竖屏视频 + 封面。
"""
import asyncio, hashlib, json, os, random, re, subprocess, sys, threading, time
import urllib.request, urllib.error, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

APP = os.path.dirname(os.path.abspath(__file__))
APP_VERSION = "1.3.0"
UPDATE_REPO = "zhran16/AiShuLaiHuaChang"
UPDATE_URLS = [
    f"https://api.github.com/repos/{UPDATE_REPO}/contents/",
    f"https://raw.githubusercontent.com/{UPDATE_REPO}/main/",
    f"https://cdn.jsdelivr.net/gh/{UPDATE_REPO}@main/",
    f"https://cdn.statically.io/gh/{UPDATE_REPO}/main/",
]
IS_WIN = os.name == "nt"
FFMPEG = os.environ.get("FFMPEG_BIN") or (
    os.path.join(APP, "bin", "ffmpeg.exe") if IS_WIN else "ffmpeg")
CACHE = os.path.join(APP, "cache")
OUTPUT = os.path.join(APP, "output")
MYCLIPS = os.path.join(APP, "myclips")
for d in (CACHE, OUTPUT, MYCLIPS):
    os.makedirs(d, exist_ok=True)

CONFIG_PATH = os.path.join(APP, "config.json")
DEFAULT_CONFIG = {
    "ai_base": "https://api.deepseek.com", "ai_key": "", "ai_model": "deepseek-flash",
    "voice": "zh-CN-XiaoxiaoNeural", "rate": -8, "bgm": "bgm_piano.mp3", "bgm_vol": 10,
    "pexels_key": "", "pixabay_key": "",
}
def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try: cfg.update(json.load(open(CONFIG_PATH, encoding="utf-8")))
        except Exception: pass
    return cfg
def save_config(cfg):
    json.dump(cfg, open(CONFIG_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# ---------------- 文案生成 ----------------
HOOKS = [
    "如果你最近有点累，先把这段话听完。",
    "有些夜晚，心里的话只能说给书听。",
    "成年人的崩溃，往往是从一句「没事」开始的。",
    "你有没有一句话，记了很多年？",
    "日子再忙，也别忘了给自己留一盏灯。",
    "有些道理，要走过很远的路才懂。",
    "心累的时候，不必逞强，先坐下来歇一会儿。",
    "愿你所有的努力，都不被辜负。",
]
OPENERS = [
    "最近重读{author}的《{book}》，心里安静了许多。",
    "今天想和你分享{author}的《{book}》。",
    "《{book}》里有一段话，我读了三遍。",
    "如果你也喜欢在夜里翻书，别错过{author}的《{book}》。",
]
MIDDLES = [
    "书里说，{quote}。第一次读到，只觉得平淡；后来才懂，平淡里全是日子。",
    "{quote}。你看，道理从来不复杂，复杂的是我们不肯放过自己。",
    "我最喜欢这一句：{quote}。它不催你，也不劝你，只是陪你坐一会儿。",
    "{quote}。合上书的时候，窗外的光正好落进来，心里一下子就松了。",
]
GENERIC_QUOTES = [
    "生活不是赶路，而是感受路",
    "心安之处，便是归处",
    "所有的失去，都会以另一种方式归来",
    "慢一点没关系，只要方向是对的",
]
FEELINGS = [
    "读这本书的时候，不用急着懂。有些句子，是要陪你走一段路，才会慢慢发光的。",
    "愿你在忙碌的日子里，也能留一盏灯给自己，读几页书，想一想心事。",
    "人生没有白走的路，每一步都算数。难过的时候，就回来读读这几页。",
    "把期待放低，把日子过好。剩下的，交给时间。",
]
ENDINGS = [
    "愿你今晚睡个好觉，明天醒来，心里有光。",
    "把烦恼留在今天，把温柔带进梦里。晚安。",
    "愿你的日子，慢慢变好，细水长流。",
    "不管今天过得怎么样，你都已经很努力了。好好休息。",
    "愿你被岁月温柔相待，所求皆如愿，所行皆坦途。",
]
EXTRA_PARAS = [
    "这本书不厚，读起来却很慢。不是因为难懂，而是很多句子，你读着读着就停下来，想起了自己的事。想起某个人，某段日子，或者某个没说出口的遗憾。",
    "我们这一生，好像总在赶路。赶着长大，赶着成功，赶着向别人证明什么。可这本书提醒我：慢下来，不是认输，是把日子还给自己。",
    "人到了一定年纪就会明白，热闹是别人的，安静才是自己的。能一个人安安静静读完一本书，是一种福气。",
    "书里没有大道理，只有小日子。一顿饭，一场雨，一次告别，一次重逢。原来治愈我们的，从来不是什么奇迹，而是这些平平常常的瞬间。",
    "如果你也曾在深夜里睡不着，脑子里全是白天的事，那就翻开这本书吧。它不会给你答案，但会陪你把心放平。",
    "有些路，只能一个人走；有些话，只能对自己说。这本书就像一位老朋友，不打扰，不说教，只是在你需要的时候，坐在你身边。",
    "愿我们都能在兵荒马乱的日子里，留一个角落给自己。一杯茶，一本书，一个安静的晚上，就足够了。",
    "年轻的时候，我们总以为幸福在远方。后来才发现，幸福就是有人等你吃饭，有人陪你说话，夜里睡得着，早上醒得来。",
    "这本书适合放在床头。睡不着的时候翻几页，不用读懂，读着读着，心就静了，梦也香了。",
    "生活给我们的，酸甜苦辣都有。难过的时候别硬撑，哭一场，睡一觉，明天太阳照常升起。",
    "人与人之间，最难得的是理解。你懂我的沉默，我懂你的不易，这就够了。",
    "岁月不声不响，却带走了很多东西，也留下了很多东西。留下来的，都是最珍贵的。",
    "不必羡慕别人的生活。每个人都有自己的花期，你只管努力，剩下的交给时间。",
    "心小了，事就大了；心大了，事就小了。很多烦恼，都是自己跟自己过不去。",
    "愿你走过半生，归来仍是少年。眼里有光，心里有爱，脚下有路。",
]
SHORT_LINES = [
    "日子慢慢过，答案慢慢找。",
    "心安了，世界就安静了。",
    "不慌不忙，是一种本事。",
    "把心放宽，路就宽了。",
    "平平淡淡，才是真。",
    "愿你眼里有光，心里有爱。",
    "慢下来，才能看见生活。",
    "好好吃饭，好好睡觉，好好爱自己。",
]

def template_script(book, author, quote, style, length="50s"):
    book = book.strip() or "这本书"
    author = author.strip()
    quote = (quote.strip().strip("“”\"'") or random.choice(GENERIC_QUOTES))
    parts = [random.choice(HOOKS)]
    opener = random.choice(OPENERS).format(book=book, author=author)
    if not author:
        opener = opener.replace("的《", "《")
    parts.append(opener)
    parts.append(random.choice(MIDDLES).format(quote=quote))
    if length == "3min":
        extras = random.sample(EXTRA_PARAS, k=len(EXTRA_PARAS))
        feelings = random.sample(FEELINGS, k=len(FEELINGS))
        parts.append(extras[0]); parts.append(feelings[0])
        parts.append(extras[1]); parts.append(extras[2])
        parts.append(feelings[1]); parts.append(extras[3])
        i = 4
        while len("".join(parts)) < 840:
            if i >= len(extras):
                extras = random.sample(EXTRA_PARAS, k=len(EXTRA_PARAS)); i = 0
            if extras[i] != parts[-1]:
                parts.append(extras[i])
            i += 1
    else:
        parts.append(random.choice(FEELINGS))
        parts.append(random.choice(EXTRA_PARAS))
        pool = random.sample(SHORT_LINES, k=len(SHORT_LINES)); i = 0
        while len("".join(parts)) < 240 and i < 2:
            parts.append(pool[i]); i += 1
    parts.append(random.choice(ENDINGS))
    return "\n".join(parts)

def ai_script(book, author, quote, style, cfg, length="50s"):
    base = cfg["ai_base"].rstrip("/")
    url = base + "/chat/completions"
    style_hint = {"healing": "治愈系，温柔安静", "inspire": "励志向上但不喊口号",
                  "emotion": "情感细腻，戳人心"}.get(style, "治愈系，温柔安静")
    sys_prompt = (
        "你是抖音治愈系读书号的文案写手。写一段适合朗读配音的短视频文案，要求："
        "1. 第一句就是钩子，3秒内抓住人（金句、反问或扎心场景），不要铺垫；"
        "2. 结合书名和作者的内容气质，不要编造书中不存在的情节，不要伪造原文引言；"
        "3. 口语化、短句、适合朗读，每句一行；"
        "4. 总长" + ("830到900字，分成几个自然段" if length == "3min" else "235到265字") + "；"
        "5. 不说教、不喊口号、不出现'做两件事'这类指令；"
        "6. 结尾留白或一句轻互动。只输出文案正文，不要标题不要解释。")
    user = f"书名：《{book}》 作者：{author or '未知'} 风格：{style_hint}"
    if quote.strip():
        user += f"\n请自然融入这句原话：{quote.strip()}"
    body = json.dumps({
        "model": cfg["ai_model"],
        "messages": [{"role": "system", "content": sys_prompt},
                     {"role": "user", "content": user}],
        "temperature": 0.85,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + cfg["ai_key"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()

def split_sentences(text):
    text = text.replace("\r", "\n")
    parts = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        for s in re.split(r"(?<=[。！？；…])", line):
            s = s.strip()
            if s:
                parts.append(s)
    return parts

# ---------------- 配音 ----------------
def probe_duration(path):
    r = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

async def _edge_one(text, voice, rate_pct, out, pitch_hz=0):
    import edge_tts
    rate = f"{rate_pct:+d}%"
    proxy = (os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
             or os.environ.get("http_proxy") or None)
    await edge_tts.Communicate(text, voice, rate=rate,
                               pitch=f"{pitch_hz:+d}Hz", proxy=proxy).save(out)

def tts_edge(sentences, voice, rate_pct, workdir, pitch_hz=0):
    files = []
    for i, s in enumerate(sentences):
        out = os.path.join(workdir, f"s{i}.mp3")
        asyncio.run(_edge_one(s, voice, rate_pct, out, pitch_hz))
        files.append(out)
    return files

def tts_sapi(sentences, workdir):
    """Windows 系统语音兜底（离线）。"""
    files = []
    for i, s in enumerate(sentences):
        out = os.path.join(workdir, f"s{i}.wav")
        safe = s.replace("'", "''")
        ps = ("Add-Type -AssemblyName System.Speech; "
              "$v=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "try{$v.SelectVoice('Microsoft Huihui Desktop')}catch{}; "
              f"$v.SetOutputToWaveFile('{out}'); $v.Speak('{safe}'); $v.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, timeout=60)
        if not os.path.exists(out):
            raise RuntimeError("系统语音合成失败")
        files.append(out)
    return files

def synth_voice(sentences, voice, rate_pct, workdir, log, pitch_hz=0):
    try:
        files = tts_edge(sentences, voice, rate_pct, workdir, pitch_hz)
        log("配音完成（在线语音）")
        return files
    except Exception as e:
        log(f"在线配音不可用（{type(e).__name__}），切换系统语音…")
        if not IS_WIN:
            raise
        return tts_sapi(sentences, workdir)

# ---------------- 素材 ----------------
def load_clips():
    path = os.path.join(APP, "clips.json")
    clips = []
    if os.path.exists(path):
        try: clips = json.load(open(path, encoding="utf-8"))
        except Exception: clips = []
    mine = []
    for fn in sorted(os.listdir(MYCLIPS)):
        if fn.lower().endswith((".mp4", ".mov", ".webm", ".mkv")):
            mine.append({"url": "", "local": fn, "theme": "我的素材",
                         "tags": os.path.splitext(fn)[0], "source": "local"})
    return clips + mine

def download_clip(url, log):
    name = hashlib.md5(url.encode()).hexdigest()[:16] + ".mp4"
    path = os.path.join(CACHE, name)
    if os.path.exists(path) and os.path.getsize(path) > 100_000:
        return path
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    return path


def search_clips(query, aspect, cfg):
    """按关键词搜免费素材（Pexels 优先，其次 Pixabay），返回统一格式列表。"""
    from urllib.parse import quote
    results, errors = [], []
    if cfg.get("pexels_key"):
        try:
            orient = "landscape" if aspect == "16:9" else "portrait"
            url = (f"https://api.pexels.com/videos/search?query={quote(query)}"
                   f"&per_page=24&orientation={orient}")
            req = urllib.request.Request(url, headers={
                "Authorization": cfg["pexels_key"], "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            for v in data.get("videos", []):
                files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"]
                if not files:
                    continue
                target = 1920 if aspect == "16:9" else 1080
                best = min(files, key=lambda f: abs((f.get("width") or 0) - target))
                results.append({"url": best["link"], "theme": "搜索", "tags": query,
                                "thumb": v.get("image", ""), "width": best.get("width"),
                                "height": best.get("height"), "duration": v.get("duration"),
                                "source": "pexels"})
        except Exception as e:
            errors.append(f"Pexels 搜索失败：{e}")
    if cfg.get("pixabay_key"):
        try:
            url = (f"https://pixabay.com/api/videos/?key={cfg['pixabay_key']}"
                   f"&q={quote(query)}&per_page=24&safesearch=true")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            for h in data.get("hits", []):
                vids = h.get("videos", {})
                best = vids.get("large") or vids.get("medium") or {}
                if not best.get("url"):
                    continue
                thumb = (f"https://i.vimeocdn.com/video/{h['picture_id']}_640x360.jpg"
                         if h.get("picture_id") else "")
                results.append({"url": best["url"], "theme": "搜索", "tags": query,
                                "thumb": thumb, "width": best.get("width"),
                                "height": best.get("height"), "duration": h.get("duration"),
                                "source": "pixabay"})
        except Exception as e:
            errors.append(f"Pixabay 搜索失败：{e}")
    return results, errors

# ---------------- 合成 ----------------
def font_path():
    if IS_WIN:
        for p in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc"):
            if os.path.exists(p):
                return p.replace("\\", "/").replace(":", "\\:")
    return "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

def esc_text(s):
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace("%", "\\%")

def fmt_ts(sec):
    h, rem = divmod(sec, 3600); m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", ",")

def render_job(job, params):
    def log(msg):
        job["stage"] = msg
        job["log"].append(msg)
    try:
        cfg = load_config()
        book = params.get("book", "").strip()
        author = params.get("author", "").strip()
        script = params["script"].strip()
        sentences = split_sentences(script)
        if not sentences:
            raise RuntimeError("文案是空的")
        clips_sel = params["clips"]
        if not clips_sel:
            raise RuntimeError("请至少选一条素材")
        workdir = os.path.join(CACHE, "job_" + job["id"])
        os.makedirs(workdir, exist_ok=True)

        # 1) 配音（逐句，字幕时间精确）
        log("正在配音…")
        voice_files = synth_voice(sentences, params.get("voice", cfg["voice"]),
                                  int(params.get("rate", cfg["rate"])), workdir, log,
                                  int(params.get("pitch", 0)))
        durs = [probe_duration(f) for f in voice_files]
        gap = 0.35
        total_voice = sum(durs) + gap * (len(durs) - 1)

        # 语音拼接（句间留白）
        sil = os.path.join(workdir, "sil.mp3")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi",
                        "-i", "anullsrc=r=44100:cl=mono", "-t", str(gap),
                        "-c:a", "libmp3lame", sil], check=True)
        lst = os.path.join(workdir, "alist.txt")
        with open(lst, "w", encoding="utf-8") as f:
            for i, vf in enumerate(voice_files):
                f.write(f"file '{vf}'\n")
                if i < len(voice_files) - 1:
                    f.write(f"file '{sil}'\n")
        voice_all = os.path.join(workdir, "voice.mp3")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0",
                        "-i", lst, "-c:a", "libmp3lame", "-ar", "44100", voice_all], check=True)

        # 2) 素材下载
        clip_paths = []
        for i, c in enumerate(clips_sel):
            if c.get("local"):
                clip_paths.append(os.path.join(MYCLIPS, c["local"]))
            else:
                log(f"下载素材 {i+1}/{len(clips_sel)}…")
                clip_paths.append(download_clip(c["url"], log))
        clip_durs = [probe_duration(p) or 10 for p in clip_paths]

        # 3) 字幕
        srt = os.path.join(workdir, "subs.srt")
        with open(srt, "w", encoding="utf-8") as f:
            t = 0.0
            for i, (s, d) in enumerate(zip(sentences, durs), 1):
                f.write(f"{i}\n{fmt_ts(t)} --> {fmt_ts(t + d)}\n{s}\n\n")
                t += d + gap

        # 4) 合成
        log("正在合成视频…")
        n = len(clip_paths)
        xfade = 0.5 if n > 1 else 0
        seg_total = total_voice + xfade * (n - 1)
        # 按素材时长比例分配每段
        weights = clip_durs[:]
        segs = [seg_total * w / sum(weights) for w in weights]
        aspect = params.get("aspect", "16:9")
        W, H = (1920, 1080) if aspect == "16:9" else (1080, 1920)
        inputs, filters = [], []
        for i, p in enumerate(clip_paths):
            inputs += ["-stream_loop", "-1", "-i", p]
            filters.append(
                f"[{i}:v]trim=0:{segs[i]:.2f},setpts=PTS-STARTPTS,"
                f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                f"fps=30,setsar=1,eq=saturation=1.06:brightness=0.015,format=yuv420p[v{i}]")
        if n == 1:
            filters.append("[v0]null[vc]")
        else:
            prev, offset = "v0", segs[0] - xfade
            for i in range(1, n):
                out = f"x{i}"
                filters.append(f"[{prev}][v{i}]xfade=transition=fade:duration={xfade}:offset={offset:.2f}[{out}]")
                offset += segs[i] - xfade
                prev = out
            filters.append(f"[{prev}]null[vc]")

        hook = (params.get("hook") or sentences[0]).strip()
        fp = font_path()
        vf = (f"[vc]trim=0:{total_voice:.2f},"
              f"subtitles='{srt.replace(chr(92), '/').replace(':', chr(92) + ':')}':"
              "force_style='FontName=Microsoft YaHei,FontSize=10,PrimaryColour=&H00FFFFFF,"
              "OutlineColour=&H66000000,BorderStyle=1,Outline=2,Shadow=0,MarginV=54,Alignment=2',"
              f"drawtext=fontfile='{fp}':text='{esc_text(hook)}':fontsize=64:fontcolor=white:"
              "borderw=5:bordercolor=black@0.65:shadowx=2:shadowy=2:shadowcolor=black@0.45:"
              "x=(w-text_w)/2:y=" + str(int(H*0.16)) + ":enable='lt(t,3.2)'")
        if book and params.get("show_book", True):
            title = f"《{book}》" + (f" · {author}" if author else "")
            vf += (f",drawtext=fontfile='{fp}':text='{esc_text(title)}':fontsize=42:"
                   "fontcolor=white@0.92:borderw=2:bordercolor=black@0.5:"
                   "x=(w-text_w)/2:y=" + str(int(H*0.045)) + ":enable='gte(t,3.2)'")
        vf += "[vout]"
        filters.append(vf)

        bgm_path = os.path.join(APP, "bgm", params.get("bgm", cfg["bgm"]))
        bgm_vol = int(params.get("bgm_vol", cfg["bgm_vol"])) / 100.0
        inputs += ["-i", voice_all, "-stream_loop", "-1", "-i", bgm_path]
        filters.append(
            f"[{n}:a]aresample=44100,volume=1.15[va];"
            f"[{n+1}:a]aresample=44100,volume={bgm_vol:.2f},"
            f"afade=t=out:st={max(total_voice-2,0):.2f}:d=2[ba];"
            "[va][ba]amix=inputs=2:duration=first:dropout_transition=0[aout]")

        stamp = time.strftime("%Y%m%d_%H%M%S")
        safe_book = re.sub(r'[\\/:*?"<>|]', "", book) or "读书号"
        out_name = f"{safe_book}_{stamp}.mp4"
        out_path = os.path.join(OUTPUT, out_name)
        cmd = [FFMPEG, "-y", "-v", "error", *inputs,
               "-filter_complex", ";".join(filters),
               "-map", "[vout]", "-map", "[aout]",
               "-c:v", "libx264", "-preset", "medium", "-crf", "20",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
               "-movflags", "+faststart", out_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("合成失败：" + r.stderr[-500:])

        # 5) 封面（第1秒帧，自带钩子大字）
        cover_name = f"{safe_book}_{stamp}_封面.jpg"
        subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", "1", "-i", out_path,
                        "-frames:v", "1", "-q:v", "3", os.path.join(OUTPUT, cover_name)],
                       check=False)
        job["result"] = {"video": out_name, "cover": cover_name,
                         "duration": round(total_voice, 1)}
        job["stage"] = "完成"
        log(f"完成：{out_name}（{total_voice:.0f} 秒）")
    except Exception as e:
        job["error"] = str(e)
        job["stage"] = "失败"
        job["log"].append("出错：" + str(e))

JOBS = {}


# ---------------- 自动更新 ----------------
def _fetch_from(base, name, timeout=25):
    headers = {"User-Agent": "Mozilla/5.0"}
    if "api.github.com" in base:
        headers["Accept"] = "application/vnd.github.raw+json"
    req = urllib.request.Request(base + name + f"?t={int(time.time())}",
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        content = r.read()
    if content[:15].lower().startswith((b"<!doctype", b"<html")):
        raise RuntimeError("更新源返回了拦截页面")
    return content

def _fetch_update_file(name, expect_version=None):
    last = None
    for base in UPDATE_URLS:
        try:
            content = _fetch_from(base, name)
            if expect_version and name == "server.py":
                m = re.search(rb'APP_VERSION = "([0-9.]+)"', content)
                if not m or m.group(1).decode() != expect_version:
                    raise RuntimeError("该更新源还是旧版文件")
            return content
        except Exception as e:
            last = e
    raise last

def _ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)

def check_update():
    # 两个更新源都查，取版本最高的（CDN 可能有缓存延迟）
    best, errors = None, []
    for base in UPDATE_URLS:
        try:
            data = json.loads(_fetch_from(base, "version.json", timeout=15).decode("utf-8"))
            if best is None or _ver_tuple(data.get("version", "0")) > _ver_tuple(best.get("version", "0")):
                best = data
        except Exception as e:
            errors.append(str(e))
    if best is None:
        raise RuntimeError("；".join(errors))
    latest = best.get("version", "0")
    return {"current": APP_VERSION, "latest": latest,
            "has_update": _ver_tuple(latest) > _ver_tuple(APP_VERSION),
            "notes": best.get("notes", ""), "files": best.get("files", [])}

def do_update():
    log_lines = [f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 当前版本 {APP_VERSION}"]
    try:
        return _do_update_inner(log_lines)
    except Exception as e:
        log_lines.append(f"更新失败：{e}")
        raise
    finally:
        try:
            with open(os.path.join(APP, "更新日志.txt"), "a", encoding="utf-8") as f:
                f.write("\n".join(log_lines) + "\n")
        except Exception:
            pass

def _do_update_inner(log_lines):
    info = check_update()
    log_lines.append(f"最新版本 {info['latest']}，文件 {info['files']}")
    if not info["has_update"]:
        return {"ok": True, "msg": "已经是最新版"}
    staged = {}
    for name in info["files"]:
        if name not in ("server.py", "ui.html", "clips.json", "README.txt", "app.py", "start.bat"):
            continue
        content = _fetch_update_file(name, expect_version=info["latest"])
        if len(content) < 100:
            raise RuntimeError(f"{name} 下载不完整，已取消更新")
        if name == "server.py":
            compile(content.decode("utf-8"), "server.py", "exec")  # 语法校验，坏文件不落地
        staged[name] = content
    for name, content in staged.items():
        with open(os.path.join(APP, name), "wb") as f:
            f.write(content)
    return {"ok": True, "msg": f"已更新到 {info['latest']}，请关闭黑色窗口，重新双击 start 启动新版"}

# ---------------- HTTP 服务 ----------------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def read_json(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            data = open(os.path.join(APP, "ui.html"), "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data)
        elif u.path == "/api/clips":
            self.send_json({"clips": load_clips()})
        elif u.path == "/api/config":
            cfg = load_config()
            cfg = dict(cfg); cfg["ai_key_set"] = bool(cfg.pop("ai_key", ""))
            cfg["pexels_key_set"] = bool(cfg.pop("pexels_key", ""))
            cfg["pixabay_key_set"] = bool(cfg.pop("pixabay_key", ""))
            self.send_json(cfg)
        elif u.path == "/api/version":
            self.send_json({"version": APP_VERSION})
        elif u.path == "/api/check_update":
            try:
                self.send_json(check_update())
            except Exception as e:
                self.send_json({"current": APP_VERSION, "has_update": False,
                                "error": f"检查更新失败（网络）：{e}"})
        elif u.path == "/api/job":
            jid = parse_qs(u.query).get("id", [""])[0]
            job = JOBS.get(jid)
            self.send_json(job or {"error": "任务不存在"})
        elif u.path.startswith("/output/"):
            fn = unquote(u.path[len("/output/"):])
            path = os.path.join(OUTPUT, os.path.basename(fn))
            if os.path.exists(path):
                data = open(path, "rb").read()
                ctype = "video/mp4" if path.endswith(".mp4") else "image/jpeg"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers(); self.wfile.write(data)
            else:
                self.send_json({"error": "文件不存在"}, 404)
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        try:
            params = self.read_json()
            if u.path == "/api/script":
                cfg = load_config()
                book, author = params.get("book", ""), params.get("author", "")
                quote, style = params.get("quote", ""), params.get("style", "healing")
                length = params.get("length", "50s")
                if cfg.get("ai_key"):
                    try:
                        text = ai_script(book, author, quote, style, cfg, length)
                        self.send_json({"script": text, "mode": "ai"})
                        return
                    except Exception as e:
                        text = template_script(book, author, quote, style, length)
                        self.send_json({"script": text, "mode": "template",
                                        "warn": f"AI 接口调用失败，已用模板生成（{e}）"})
                        return
                self.send_json({"script": template_script(book, author, quote, style, length),
                                "mode": "template"})
            elif u.path == "/api/config":
                cfg = load_config()
                for k in ("ai_base", "ai_model", "voice", "rate", "bgm", "bgm_vol"):
                    if k in params:
                        cfg[k] = params[k]
                if params.get("ai_key"):
                    cfg["ai_key"] = params["ai_key"]
                if params.get("pexels_key"):
                    cfg["pexels_key"] = params["pexels_key"]
                if params.get("pixabay_key"):
                    cfg["pixabay_key"] = params["pixabay_key"]
                save_config(cfg)
                self.send_json({"ok": True})
            elif u.path == "/api/preview_voice":
                sentences = split_sentences(params.get("script", ""))[:1] or ["你好，这是一段试听。"]
                workdir = os.path.join(CACHE, "preview")
                os.makedirs(workdir, exist_ok=True)
                files = synth_voice(sentences, params.get("voice", "zh-CN-XiaoxiaoNeural"),
                                    int(params.get("rate", -8)), workdir, lambda m: None,
                                    int(params.get("pitch", 0)))
                data = open(files[0], "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers(); self.wfile.write(data)
            elif u.path == "/api/search_clips":
                cfg = load_config()
                if not cfg.get("pexels_key") and not cfg.get("pixabay_key"):
                    self.send_json({"clips": [], "error":
                        "还没填素材 API Key。在第 3 步下方「素材搜索设置」里填 Pexels 或 Pixabay 的免费 Key（注册免费）"})
                    return
                results, errors = search_clips(params.get("query", "").strip(),
                                               params.get("aspect", "16:9"), cfg)
                self.send_json({"clips": results,
                                "error": "；".join(errors) if errors and not results else ""})
            elif u.path == "/api/restart":
                self.send_json({"ok": True})
                def _restart():
                    import subprocess, time as _t
                    _t.sleep(0.5)
                    exe = os.path.join(APP, "python", "pythonw.exe")
                    if not os.path.exists(exe):
                        exe = sys.executable
                    subprocess.Popen([exe, os.path.join(APP, "app.py")], cwd=APP)
                    os._exit(0)
                threading.Thread(target=_restart, daemon=True).start()
            elif u.path == "/api/do_update":
                self.send_json(do_update())
            elif u.path == "/api/render":
                jid = hashlib.md5(str(time.time()).encode()).hexdigest()[:10]
                job = {"id": jid, "stage": "准备中", "log": [], "result": None, "error": None}
                JOBS[jid] = job
                threading.Thread(target=render_job, args=(job, params), daemon=True).start()
                self.send_json({"id": jid})
            else:
                self.send_json({"error": "not found"}, 404)
        except Exception as e:
            self.send_json({"error": str(e)}, 500)

def main():
    port = 8765
    for p in range(8765, 8775):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    url = f"http://127.0.0.1:{port}/"
    print("=" * 46)
    print(f"  Ai书来话长 · 读书号制作软件 v{APP_VERSION} 已启动")
    print(f"  操作界面：{url}")
    print("  关闭这个窗口 = 关闭软件")
    print("=" * 46)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    srv.serve_forever()

if __name__ == "__main__":
    main()
