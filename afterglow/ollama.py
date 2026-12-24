"""Client for a local Ollama server, standard library only."""
import json
import os
import time
import urllib.request

HOST = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")
BASE = HOST if HOST.startswith("http") else f"http://{HOST}"


def _call(path, body=None, timeout=1800):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return json.load(answer)


def model_info(model):
    """Name, digest and server version, for the log."""
    found = [m for m in _call("/api/tags")["models"] if m["name"] == model]
    if not found:
        raise SystemExit(f"{model} is not installed")
    return {"model": model, "digest": found[0]["digest"], "server": _call("/api/version")["version"]}


def chat(model, prompt, options, think=False):
    """One user message with an empty system message, so no built-in system prompt applies."""
    start = time.time()
    body = {"model": model, "stream": False, "think": think, "options": options, "keep_alive": "10m",
            "messages": [{"role": "system", "content": ""}, {"role": "user", "content": prompt}]}
    d = _call("/api/chat", body)
    return {"text": d["message"]["content"], "thinking": d["message"].get("thinking", ""),
            "prompt_tokens": d.get("prompt_eval_count"), "output_tokens": d.get("eval_count"),
            "done_reason": d.get("done_reason"), "seconds": round(time.time() - start, 2)}
