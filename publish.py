#!/usr/bin/env python3
"""Publish an episode of India News Today Hindi (इंडिया न्यूज़ टुडे).
Usage: python3 publish.py scripts/YYYY-MM-DD.txt --date YYYY-MM-DD --headline "हिंदी शीर्षक" [--no-push] [--speed 1.10]
"""
import os,sys,re,json,time,html,shutil,subprocess,argparse,datetime,tempfile,urllib.request,urllib.error
from email.utils import format_datetime
from zoneinfo import ZoneInfo
REPO=os.path.dirname(os.path.abspath(__file__))
BASE="https://tiwarishashank.github.io/india-news-today-hindi/"
ENDPOINT="https://westus2.tts.speech.microsoft.com/cognitiveservices/v1"
VOICE="en-IN-Aarti:DragonHDLatestNeural"   # Hindi is spoken with xml:lang hi-IN (chosen by Shashank, Dec 6, 2026)
TTS_LANG="hi-IN"
# ---- CONFIG: speaking speed. 1.00 = natural pace, 1.10 = 10% faster. Applied with ffmpeg atempo (no pitch shift) to the
# ---- 44.1 kHz voice track before the jingle. (SSML <prosody rate> is NOT used: Dragon HD only partly honors it.)
SPEED=1.10
FEED_LANGUAGE="hi"
KEEP=60
TITLE="India News Today Hindi | इंडिया न्यूज़ टुडे"
AUTHOR="India News Today Hindi"
EMAIL="shashank.iitb@gmail.com"
DESC=("भारत की ताज़ा ख़बरें रोज़, दो-तीन मिनट या उससे ज़्यादा में। इंडिया न्यूज़ टुडे हिंदी राजनीति, कारोबार और बाज़ार, मनोरंजन और क्रिकेट का संक्षिप्त रोज़ाना बुलेटिन है। "
      "होस्ट हैं निशा। ख़बरें प्रतिष्ठित भारतीय समाचार स्रोतों से ली जाती हैं और जाँच के बाद ही आती हैं। निशा एआई आवाज़ वाली न्यूज़रीडर हैं।")
OPENING="ये है इंडिया न्यूज़ टुडे, निशा के साथ।"
CLOSING="शो को फॉलो कीजिए, ताकि आप अपनी रोज़ की इंडिया ब्रीफिंग न चूकें। ये था इंडिया न्यूज़ टुडे। मैं निशा।"
MIN_WORDS,MAX_WORDS,MAX_SEC=400,620,238
# ---- CONFIG: after voicing, transcribe the MP3 with Azure speech-to-text (tools/stt_check.py) and re-voice up to VERIFY_TRIES times
# ---- if the word error rate is above WER_ACCEPT percent; the best take is kept. Set VERIFY_TRIES=1 to skip re-voicing.
VERIFY_TRIES=3
WER_ACCEPT=2.5
HI_DAYS=["सोम","मंगल","बुध","गुरु","शुक्र","शनि","रवि"]
HI_MONTHS=["","जनवरी","फ़रवरी","मार्च","अप्रैल","मई","जून","जुलाई","अगस्त","सितंबर","अक्टूबर","नवंबर","दिसंबर"]
PRON_FILE=os.path.join(REPO,"pronunciations-hi.json")
JINGLE=os.path.join(REPO,"jingle.mp3")
OVERLAP=0.3; OUTRO_GAP=0.6
def sh(*a,**k): return subprocess.run(a,check=True,cwd=REPO,**k)
def ensure_ffmpeg():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        subprocess.run("sudo apt-get update && sudo apt-get install -y ffmpeg",shell=True,check=True)
def chunks(paras,limit=5000):
    out,cur=[],[]
    for p in paras:
        if cur and sum(len(x) for x in cur)+len(p)>limit: out.append(cur); cur=[]
        cur.append(p)
    if cur: out.append(cur)
    return out
def pronounce(t):
    """Wrap words listed in pronunciations-hi.json in <sub alias> / <phoneme> tags."""
    if not os.path.exists(PRON_FILE): return t
    for r in json.load(open(PRON_FILE,encoding="utf-8")).get("rules",[]):
        w=re.escape(r["word"])
        rep=(lambda m: f'<sub alias="{r["alias"]}">{m.group(0)}</sub>') if r.get("alias") else (lambda m: f'<phoneme alphabet="ipa" ph="{r["ipa"]}">{m.group(0)}</phoneme>')
        # Word characters: the Devanagari block except danda/double danda (U+0964/U+0965), so a word right before "।" (e.g. the sign-off चूकें।) still matches.
        L=r"\u0900-\u0963\u0966-\u097F"
        t=re.sub(rf"(?<![{L}A-Za-z<\"]){w}(?![{L}A-Za-z>\"])",rep,t)
    return t
def dehyphen(t):
    """A hyphen between a letter and a digit (अंडर-19, 19-अंडर) makes Aarti HD pause about 0.6 s mid-phrase.
    Speak it as a space instead (tested Dec 20, 2026: 0.59 s pause with the hyphen, none with a space).
    Hyphens between two words (एक-दूसरे, टी-ट्वेंटी) are left alone: they read fine, and जी-ट्वेंटी gains a pause if split."""
    L=r"\u0900-\u097FA-Za-z"
    t=re.sub(rf"(?<=[{L}])[-\u2010-\u2015](?=[0-9\u0966-\u096F])"," ",t)
    return re.sub(rf"(?<=[0-9\u0966-\u096F])[-\u2010-\u2015](?=[{L}])"," ",t)
def ssml(paras):
    body='<break time="700ms"/>'.join(pronounce(dehyphen(html.escape(p,quote=False))) for p in paras)
    return (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{TTS_LANG}">'
            f'<voice name="{VOICE}" parameters="enhancePronunciation=true"><lang xml:lang="{TTS_LANG}">{body}</lang></voice></speak>')
def speech_key():
    key=(os.environ.get("AZURE_SPEECH_KEY") or "").strip()
    if not key:
        for p in ("/home/box/.config/india-news-now/azure-speech-key",):
            if os.path.isfile(p):
                with open(p,encoding="utf-8") as f: key=f.read().strip()
            if key: break
    if not key:
        raise SystemExit("AZURE_SPEECH_KEY is missing. Set the environment variable or write the key to /home/box/.config/india-news-now/azure-speech-key")
    return key
def tts(text_ssml,out):
    key=speech_key()
    for i in range(6):
        req=urllib.request.Request(ENDPOINT,data=text_ssml.encode("utf-8"),method="POST",headers={
            "Ocp-Apim-Subscription-Key":key,"Content-Type":"application/ssml+xml",
            "X-Microsoft-OutputFormat":"audio-24khz-96kbitrate-mono-mp3","User-Agent":"india-news-today-hindi"})
        try:
            with urllib.request.urlopen(req,timeout=120) as r: open(out,"wb").write(r.read()); return
        except urllib.error.HTTPError as e:
            if e.code==429 or e.code>=500:
                time.sleep(int(e.headers.get("Retry-After") or 2**i*3)); continue
            raise SystemExit(f"TTS failed HTTP {e.code}: {e.read()[:300]!r}")
        except urllib.error.URLError: time.sleep(2**i*3)
    raise SystemExit("TTS failed after retries")
def duration(p):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",p]).strip())
def speed_up(src,dst,speed):
    """44.1 kHz mono, tempo x speed with ffmpeg atempo (pitch preserved)."""
    f="aresample=44100,aformat=channel_layouts=mono"+(f",atempo={speed:.4f}" if abs(speed-1)>1e-6 else "")
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",src,"-filter:a",f,"-ar","44100","-ac","1","-b:a","96k",dst],check=True)
def add_jingle(voice,jingle,out,overlap=OVERLAP):
    """Jingle at the start (crossfaded into the voice) and again at the end after a short pause; loudness-normalize to -16 LUFS."""
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",jingle,"-i",voice,"-filter_complex",
        f"[0:a]aresample=44100,aformat=channel_layouts=mono,asplit=2[j][j2];[1:a]aresample=44100,aformat=channel_layouts=mono[v];"
        f"[j][v]acrossfade=d={overlap}:c1=tri:c2=tri[a];anullsrc=r=44100:cl=mono,atrim=0:{OUTRO_GAP}[s];"
        f"[a][s][j2]concat=n=3:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=11[o]",
        "-map","[o]","-ar","44100","-ac","1","-b:a","96k",out],check=True)
def hms(s): s=int(round(s)); return f"{s//3600:02d}:{s%3600//60:02d}:{s%60:02d}"
def x(s): return html.escape(s,quote=True)
def episode_mp3_url(date): return f"{BASE}episodes/{date}.mp3"
def episode_page_url(date): return f"{BASE}episodes/{date}.html"
def short(t,n=400):
    if len(t)<=n: return t
    cut=t[:n]; i=max(cut.rfind("। "),cut.rfind(" "))
    return cut[:i].rstrip(" ,।")+"…"
def write_episode_pages(eps):
    """Write a simple public HTML page per episode so item <link> is a webpage, not the MP3."""
    dstdir=f"{REPO}/episodes"; os.makedirs(dstdir,exist_ok=True)
    keep={e["date"] for e in eps}
    for e in eps:
        page=f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{x(e['title'])} — {x(TITLE)}</title>
<link rel="alternate" type="application/rss+xml" title="{x(TITLE)}" href="{BASE}feed.xml">
</head>
<body>
<p><a href="{BASE}">{x(TITLE)}</a></p>
<h1>{x(e['title'])}</h1>
<p>{x(e['description'])}</p>
<audio controls preload="none" src="{episode_mp3_url(e['date'])}"></audio>
<p>यह नैरेशन एआई द्वारा तैयार किया गया है।</p>
<p><a href="{BASE}feed.xml">RSS feed</a></p>
</body>
</html>
"""
        open(f"{dstdir}/{e['date']}.html","w",encoding="utf-8").write(page)
    for name in os.listdir(dstdir):
        if name.endswith(".html") and name[:-5] not in keep: os.remove(f"{dstdir}/{name}")
def build_feed(eps):
    now=format_datetime(datetime.datetime.now(datetime.timezone.utc))
    items=[]
    for e in eps:
        items.append(f"""  <item>
    <title>{x(e['title'])}</title>
    <link>{episode_page_url(e['date'])}</link>
    <description>{x(e['description'])}</description>
    <itunes:summary>{x(e['description'])}</itunes:summary>
    <author>{EMAIL} ({x(AUTHOR)})</author>
    <itunes:author>{x(AUTHOR)}</itunes:author>
    <guid isPermaLink="false">india-news-today-hindi-{e['date']}</guid>
    <pubDate>{e['pubDate']}</pubDate>
    <enclosure url="{episode_mp3_url(e['date'])}" length="{e['length']}" type="audio/mpeg"/>
    <itunes:duration>{e['duration']}</itunes:duration>
    <itunes:image href="{BASE}cover-hindi-v2.jpg"/>
    <itunes:episodeType>full</itunes:episodeType>
    <itunes:explicit>false</itunes:explicit>
  </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel>
  <title>{x(TITLE)}</title>
  <link>{BASE}</link>
  <atom:link href="{BASE}feed.xml" rel="self" type="application/rss+xml"/>
  <description>{x(DESC)}</description>
  <itunes:summary>{x(DESC)}</itunes:summary>
  <language>{FEED_LANGUAGE}</language>
  <copyright>© {datetime.date.today().year} Shashank Tiwari</copyright>
  <lastBuildDate>{now}</lastBuildDate>
  <itunes:author>{x(AUTHOR)}</itunes:author>
  <managingEditor>{EMAIL} ({x(AUTHOR)})</managingEditor>
  <itunes:owner><itunes:name>{x(AUTHOR)}</itunes:name><itunes:email>{EMAIL}</itunes:email></itunes:owner>
  <itunes:image href="{BASE}cover-hindi-v2.jpg"/>
  <image><url>{BASE}cover-hindi-v2.jpg</url><title>{x(TITLE)}</title><link>{BASE}</link></image>
  <itunes:category text="News"><itunes:category text="Daily News"/></itunes:category>
  <itunes:explicit>false</itunes:explicit>
  <itunes:type>episodic</itunes:type>
  <!-- Synthetic voice: Nisha (Microsoft Azure text-to-speech, en-IN-Aarti DragonHD speaking hi-IN). -->
{chr(10).join(items)}
</channel>
</rss>
"""
def make_audio(paras,speed,mp3):
    """Voice the script, apply the speed config, add jingles, write the 44.1 kHz MP3."""
    with tempfile.TemporaryDirectory() as td:
        parts=[]
        for i,c in enumerate(chunks(paras)):
            p=f"{td}/p{i}.mp3"; tts(ssml(c),p); parts.append(p)
        raw=f"{td}/raw.mp3"
        if len(parts)==1: shutil.copy(parts[0],raw)
        else:
            open(f"{td}/l.txt","w").write("".join(f"file '{p}'\n" for p in parts))
            subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",f"{td}/l.txt","-ar","44100","-ac","1","-b:a","96k",raw],check=True)
        voice=f"{td}/voice.mp3"; speed_up(raw,voice,speed); print(f"speed x{speed:.2f} applied (atempo)")
        if os.path.exists(JINGLE): add_jingle(voice,JINGLE,mp3); print("jingle added")
        else: shutil.copy(voice,mp3)
def check_wer(mp3,script_text):
    sys.path.insert(0,os.path.join(REPO,"tools")); import stt_check
    hyp=stt_check.tokenize(stt_check.transcribe(mp3)); ref=stt_check.tokenize(script_text)
    ops=stt_check.align(ref,hyp); return sum(1 for o in ops if o[0]!="E")/max(1,len(ref))*100
def git_net(*args,attempts=5,timeout=120):
    """Run a networked git command with a timeout and retries (backoff 30/60/120/240s)."""
    waits=[30,60,120,240]
    for i in range(attempts):
        try:
            r=subprocess.run(["git",*args],cwd=REPO,timeout=timeout)
            if r.returncode==0: return
            why=f"exit {r.returncode}"
        except subprocess.TimeoutExpired: why=f"timed out after {timeout}s"
        if i<attempts-1:
            w=waits[min(i,len(waits)-1)]
            print(f"git {' '.join(args)} failed ({why}); retry {i+2}/{attempts} in {w}s",file=sys.stderr); time.sleep(w)
    raise SystemExit(f"ERROR: git {' '.join(args)} failed after {attempts} attempts ({why}); episode built locally but NOT published")
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("--date"); ap.add_argument("--no-push",action="store_true")
    ap.add_argument("--headline",required=True,help="Hindi episode headline, no colons, e.g. 'लद्दाख में कांग्रेस की जीत, मदुरै में मोदी का डीएमके को धन्यवाद'")
    ap.add_argument("--speed",type=float,default=SPEED,help=f"voice speed multiplier (default {SPEED})")
    ap.add_argument("--tries",type=int,default=VERIFY_TRIES,help=f"max voicing attempts with speech-to-text verification (default {VERIFY_TRIES}; 1 = no verification)")
    a=ap.parse_args()
    if ":" in a.headline or "：" in a.headline: raise SystemExit("ERROR: headline must not contain a colon")
    ensure_ffmpeg()
    now_pt=datetime.datetime.now(ZoneInfo("America/Los_Angeles"))
    date=a.date or now_pt.date().isoformat()
    d=datetime.date.fromisoformat(date)
    text=open(a.script,encoding="utf-8").read()
    paras=[re.sub(r"\s+"," ",p).strip() for p in re.split(r"\n\s*\n",text) if p.strip()]
    if len(paras)<=1: paras=[l.strip() for l in text.splitlines() if l.strip()]
    words=len(" ".join(paras).split())
    if words>MAX_WORDS: raise SystemExit(f"ERROR: script has {words} words, over the hard maximum of {MAX_WORDS}; trim it")
    if words<MIN_WORDS: print(f"WARNING: script has {words} words (target {MIN_WORDS}-460)",file=sys.stderr)
    if not paras[0].startswith(OPENING): print(f"WARNING: script does not open with: {OPENING}",file=sys.stderr)
    if not paras[-1].endswith(CLOSING): print(f"WARNING: script does not end with the fixed Hindi sign-off",file=sys.stderr)
    if "सुबह" in text: print("WARNING: script uses the word for morning; the show avoids it",file=sys.stderr)
    os.makedirs(f"{REPO}/episodes",exist_ok=True); os.makedirs(f"{REPO}/scripts",exist_ok=True)
    mp3=f"{REPO}/episodes/{date}.mp3"
    best=None
    for attempt in range(1,max(1,a.tries)+1):
        make_audio(paras,a.speed,mp3)
        if a.tries<=1: break
        wer=check_wer(mp3,text)
        print(f"attempt {attempt}/{a.tries}: speech-to-text WER {wer:.1f}%")
        if best is None or wer<best[0]: best=(wer,f"{mp3}.best"); shutil.copy(mp3,best[1])
        if wer<=WER_ACCEPT: break
    if best and os.path.exists(best[1]):
        shutil.move(best[1],mp3); print(f"kept best take, WER {best[0]:.1f}%")
    dur=duration(mp3)
    if dur>MAX_SEC:
        bar="!"*70
        print(f"{bar}\nWARNING: episode is {dur:.1f}s ({hms(dur)}), over the {MAX_SEC}s guard; trim the script (never over 4:00)\n{bar}",file=sys.stderr)
    else: print(f"duration {dur:.1f}s ({hms(dur)}), {words} words, {words/dur*60:.0f} wpm incl. jingles")
    sp=f"{REPO}/scripts/{date}.txt"
    if os.path.abspath(a.script)!=os.path.abspath(sp): shutil.copy(a.script,sp)
    mf=f"{REPO}/episodes.json"
    eps=json.load(open(mf,encoding="utf-8")) if os.path.exists(mf) else []
    eps=[e for e in eps if e["date"]!=date]
    slot=datetime.datetime.combine(d,datetime.time(7,15),ZoneInfo("America/Los_Angeles"))
    pub=slot if not (d==now_pt.date() and now_pt>slot) else now_pt.replace(second=0,microsecond=0)
    summary=paras[1] if len(paras)>1 else paras[0]
    eps.append({"date":date,"title":f"{a.headline.strip()} | {HI_DAYS[d.weekday()]}, {d.day} {HI_MONTHS[d.month]}",
        "description":short(summary),"pubDate":format_datetime(pub),"length":os.path.getsize(mp3),"duration":hms(duration(mp3))})
    eps.sort(key=lambda e:e["date"],reverse=True)
    keep,old=eps[:KEEP],eps[KEEP:]
    for e in old:
        for f in (f"{REPO}/episodes/{e['date']}.mp3",f"{REPO}/scripts/{e['date']}.txt",f"{REPO}/episodes/{e['date']}.html"):
            if os.path.exists(f): os.remove(f)
    keepd={e["date"] for e in keep}
    for f in os.listdir(f"{REPO}/episodes"):
        if f.endswith(".mp3") and f[:-4] not in keepd: os.remove(f"{REPO}/episodes/{f}")
    json.dump(keep,open(mf,"w",encoding="utf-8"),indent=1,ensure_ascii=False)
    open(f"{REPO}/feed.xml","w",encoding="utf-8").write(build_feed(keep))
    import xml.dom.minidom; xml.dom.minidom.parse(f"{REPO}/feed.xml")
    write_episode_pages(keep)
    if not os.path.exists(f"{REPO}/.nojekyll"): open(f"{REPO}/.nojekyll","w").close()
    if a.no_push: print("built",mp3); return
    sh("git","add","-A")
    if subprocess.run(["git","diff","--cached","--quiet"],cwd=REPO).returncode:
        sh("git","commit","-q","-m",f"Episode {date}")
    if subprocess.run(["git","ls-remote","--exit-code","--heads","origin","main"],cwd=REPO,capture_output=True,timeout=120).returncode==0:
        git_net("pull","-q","--rebase","origin","main")
    git_net("push","-q","origin","HEAD:main")
    print("published",episode_mp3_url(date))
if __name__=="__main__": main()
