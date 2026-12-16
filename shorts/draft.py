"""Optional local Ollama integration. User-controlled model, no hosted API."""
from __future__ import annotations
import json, re, urllib.request, urllib.error

def draft_script(topic: str, model: str, duration: int=45, instructions: str="", language="en") -> str:
    topic=topic.strip()
    if not topic or len(topic)>400: raise ValueError("Provide a topic of 1–400 characters.")
    if not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,100}",model): raise ValueError("Enter a local Ollama model name.")
    duration=max(15,min(90,int(duration)))
    language={"en":"English","tr":"Turkish","auto":"the language of the topic"}.get(language,"the language of the topic")
    prompt=(f"Create a {duration}-second vertical-video script in {language} on this topic: {topic}. "
            "Begin with a concise hook, explain with specific concrete details, and finish with a clear takeaway. "
            "Use one spoken scene per line, no stage directions, headings, hashtags or markdown. "
            f"Target about {round(duration*2.2)} words. Do not invent research, quotes, or numerical facts. "
            "If uncertain, qualify your statement. Return only the script. Additional user preferences: "+instructions[:500])
    body=json.dumps({"model":model,"prompt":prompt,"stream":False,"options":{"temperature":.5,"num_predict":420}}).encode()
    request=urllib.request.Request("http://127.0.0.1:11434/api/generate",data=body,headers={"Content-Type":"application/json"})
    try:
        # Bypass system proxies and do not follow redirect responses.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl): return None
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with opener.open(request,timeout=180) as r:
            result=json.loads(r.read(1024*1024))
    except (urllib.error.URLError,TimeoutError) as e:
        raise RuntimeError("Local Ollama is unavailable or the selected model is not installed. Start Ollama and check the model name.") from e
    script=str(result.get("response","")).strip()
    if not script: raise RuntimeError("The model returned an empty script.")
    return script[:2400]
