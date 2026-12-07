#!/usr/bin/env python3
"""Authenticity check: transcribe an episode MP3 with Azure speech-to-text (hi-IN) and compare with the script.
Usage: python3 tools/stt_check.py episodes/2026-12-06.mp3 scripts/2026-12-06.txt [--json out.json]
Prints WER, mispronounced/misrecognised words, number mismatches and Latin (English-read) words. Never prints the key."""
import json,os,re,subprocess,sys,tempfile,unicodedata,uuid,time,urllib.request,urllib.error
STT="https://westus2.api.cognitive.microsoft.com/speechtotext/transcriptions:transcribe?api-version=2024-11-15"
def key():
    k=(os.environ.get("AZURE_SPEECH_KEY") or "").strip()
    if not k and os.path.isfile("/home/box/.config/india-news-now/azure-speech-key"): k=open("/home/box/.config/india-news-now/azure-speech-key",encoding="utf-8").read().strip()
    if not k: raise SystemExit("no Azure speech key")
    return k
def _post(wav_bytes):
    b=uuid.uuid4().hex
    body=(f"--{b}\r\nContent-Disposition: form-data; name=\"definition\"\r\nContent-Type: application/json\r\n\r\n".encode()+json.dumps({"locales":["hi-IN"]}).encode()+b"\r\n"
          +f"--{b}\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"a.wav\"\r\nContent-Type: audio/wav\r\n\r\n".encode()+wav_bytes+b"\r\n"+f"--{b}--\r\n".encode())
    for i in range(5):
        req=urllib.request.Request(STT,data=body,method="POST",headers={"Ocp-Apim-Subscription-Key":key(),"Content-Type":f"multipart/form-data; boundary={b}"})
        try:
            with urllib.request.urlopen(req,timeout=300) as r: data=json.loads(r.read().decode())
            return " ".join(p.get("text","") for p in data.get("combinedPhrases",[])).strip()
        except urllib.error.HTTPError as e:
            if e.code in (429,500,502,503,504): time.sleep(2**i+1); continue
            raise SystemExit(f"STT HTTP {e.code}")
    raise SystemExit("STT failed")
def transcribe(mp3,max_seg=40.0):
    """Cut the audio at pauses into segments of at most max_seg seconds (long files make the recognizer drop numbers), transcribe each."""
    dur=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",mp3]).strip())
    log=subprocess.run(["ffmpeg","-i",mp3,"-af","silencedetect=n=-35dB:d=0.45","-f","null","-"],capture_output=True,text=True).stderr
    mids=[(float(a)+float(b))/2 for a,b in zip(re.findall(r"silence_start: ([\d.]+)",log),re.findall(r"silence_end: ([\d.]+)",log))]
    cuts=[0.0]; last=0.0
    for i,m in enumerate(mids):
        nxt=mids[i+1] if i+1<len(mids) else dur
        if nxt-last>max_seg and m-last>5: cuts.append(m); last=m
    cuts.append(dur); texts=[]
    with tempfile.TemporaryDirectory() as td:
        for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
            wav=f"{td}/s{k}.wav"
            subprocess.run(["ffmpeg","-y","-loglevel","error","-ss",f"{a:.2f}","-to",f"{b:.2f}","-i",mp3,"-ar","16000","-ac","1","-c:a","pcm_s16le",wav],check=True)
            texts.append(_post(open(wav,"rb").read()))
    return " ".join(t for t in texts if t)
ORTHO={"ये":"यह","ना":"न","चूके":"चूकें","मिली":"मिलीं","ऐलान":"एलान","स्क्वाड":"स्क्वॉड","सीरीज":"सीरीज़","गान्धी":"गांधी","गाँधी":"गांधी","रुपए":"रुपये","न्यूज":"न्यूज़","दिसम्बर":"दिसंबर","पट्टनम":"पत्तनम","विशाखापट्टनम":"विशाखापत्तनम"}
def nfc(s): return unicodedata.normalize("NFC",s)
def norm_tok(t):
    t=ORTHO.get(t,t); t=t.replace("ँ","ं").replace("़","").replace("ऑ","ऑ"); t=ORTHO.get(t,t)
    return t
NUMW={"एक":"1","दो":"2","तीन":"3","चार":"4","पांच":"5","पाँच":"5","छह":"6","छः":"6","सात":"7","आठ":"8","नौ":"9","दस":"10","बीस":"20","पचास":"50","तेरह":"13","उन्नीस":"19","बाईस":"22","तेईस":"23","सत्तानवे":"97"}
def tokenize(text):
    text=nfc(text).replace("₹"," ")
    text=re.sub(r"(\d),(\d)",r"\1\2",text)
    text=re.sub(r"(\d+) करोड़ (\d+) लाख",lambda m:f"{m.group(1)}.{int(m.group(2))/10:g}".replace(".0","")[:0]+f"{float(m.group(1))+int(m.group(2))/100:g} करोड़",text)
    text=re.sub(r"(\d+) रुपये (\d+) पैसे",lambda m:f"{float(m.group(1))+int(m.group(2))/100:g} रुपये",text)
    text=re.sub(r"(\d+)\s*[.]\s*(\d+)\s*%",r" \1.\2 प्रतिशत ",text).replace("%"," प्रतिशत ")
    text=re.sub(r"टी[\s\-]?(20|ट्वेंटी)"," टी-ट्वेंटी ",text); text=re.sub(r"वन[\s\-]?डे"," वनडे ",text)
    text=re.sub(r"बी\s*सी\s*सी\s*आई"," बीसीसीआई ",text)
    text=text.replace("।"," ").replace("|"," "); text=re.sub(r"[,“”\"'’‘`()\[\]{}:;!?/\\—–-]"," ",text)
    toks=[NUMW.get(norm_tok(t),norm_tok(t)) for t in nfc(re.sub(r"\s+"," ",text)).split()]
    return [t for t in toks if t not in ("रुपये","रुपया")]   # STT writes the rupee sign instead of the word
def align(ref,hyp):
    n,m=len(ref),len(hyp); dp=[[0]*(m+1) for _ in range(n+1)]; bt=[[""]*(m+1) for _ in range(n+1)]
    for i in range(1,n+1): dp[i][0]=i; bt[i][0]="D"
    for j in range(1,m+1): dp[0][j]=j; bt[0][j]="I"
    for i in range(1,n+1):
        for j in range(1,m+1):
            if ref[i-1]==hyp[j-1]: dp[i][j]=dp[i-1][j-1]; bt[i][j]="E"
            else: dp[i][j],bt[i][j]=min((dp[i-1][j-1]+1,"S"),(dp[i-1][j]+1,"D"),(dp[i][j-1]+1,"I"),key=lambda c:c[0])
    i,j,ops=n,m,[]
    while i or j:
        o=bt[i][j]
        if o=="E": ops.append(("E",ref[i-1],hyp[j-1])); i-=1; j-=1
        elif o=="S": ops.append(("S",ref[i-1],hyp[j-1])); i-=1; j-=1
        elif o=="D": ops.append(("D",ref[i-1],"")); i-=1
        else: ops.append(("I","",hyp[j-1])); j-=1
    ops.reverse(); return ops
def main():
    mp3,script=sys.argv[1],sys.argv[2]
    hyp_text=transcribe(mp3); ref_text=open(script,encoding="utf-8").read()
    ref,hyp=tokenize(ref_text),tokenize(hyp_text); ops=align(ref,hyp)
    subs=[(a,b) for t,a,b in ops if t=="S"]; dels=[a for t,a,b in ops if t=="D"]; ins=[b for t,a,b in ops if t=="I"]
    err=len(subs)+len(dels)+len(ins); wer=round(err/len(ref)*100,1)
    nums_ref=re.findall(r"\d+(?:\.\d+)?",re.sub(r"(\d),(\d)",r"\1\2",ref_text)); nums_hyp=re.findall(r"\d+(?:\.\d+)?",re.sub(r"(\d),(\d)",r"\1\2",hyp_text))
    from collections import Counter
    miss=list((Counter(nums_ref)-Counter(nums_hyp)).elements()); extra=list((Counter(nums_hyp)-Counter(nums_ref)).elements())
    latin=re.findall(r"[A-Za-z][A-Za-z0-9]*",hyp_text)
    res={"wer_pct":wer,"ref_words":len(ref),"errors":err,"substitutions":subs,"deletions":dels,"insertions":ins,"numbers_in_script_not_heard_as_digits":miss,"digits_heard_not_in_script":extra,"latin_words_in_transcript":latin,"transcript":hyp_text}
    print(json.dumps(res,ensure_ascii=False,indent=1))
    if "--json" in sys.argv: json.dump(res,open(sys.argv[sys.argv.index("--json")+1],"w",encoding="utf-8"),ensure_ascii=False,indent=1)
if __name__=="__main__": main()
