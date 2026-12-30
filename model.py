"""One declared model, using PLE's OpenAI-compatible gateway."""
import asyncio
import os
import random
import re

import httpx

class Repack(Exception):
    """The next request must have fewer input tokens."""


class NoVision(Exception):
    """The endpoint rejected image inputs."""


class Model:
    def __init__(self, session, client):
        self.s = session
        self.client = client
        self.name = os.environ["MODEL_NAME"]
        self.base = os.environ["MODEL_BASE_URL"].rstrip("/")
        self.key = os.environ["MODEL_API_KEY"]
        self.token_param = "max_completion_tokens"
        self.limit = max(1024, min(32000, int(os.getenv("DATUM_MAX_OUTPUT","28000"))))
        self.usage = [0,0,0]
        self.calls = 0

    def marked(self, messages):
        if "claude" not in self.name.lower():
            return messages
        marked = messages[:]
        for i in (0,-1):
            c = messages[i].get("content")
            if isinstance(c,str) and c:
                data = [{"type":"text","text":c, "cache_control":{"type":"ephemeral"}}]
                marked[i] = dict(messages[i],content=data)
        return marked

    async def ask(self, messages, tools):
        for attempt in range(6):
            request = dict(model=self.name, messages=self.marked(messages))
            if tools:
                request.update(tools=tools, tool_choice="auto")
            request[self.token_param] = self.limit
            delay = min(90, 3*(2**attempt))+random.random()
            self.calls += 1
            try:
                r = await self.client.post(self.base+"/chat/completions", json=request,
                        headers={"Authorization":"Bearer "+self.key})
                if r.status_code==200:
                    obj = r.json()
                    usage = obj.get("usage") or {}
                    if usage:
                        n = int(usage.get("prompt_tokens") or 0)
                        m = int(usage.get("completion_tokens") or 0)
                        cache = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
                        await self.s.usage(self.name,n,m,cache)
                        self.usage = [a+b for a,b in zip(self.usage,[n,m,cache])]
                    choice = obj["choices"][0]
                    if not choice.get("finish_reason"):
                        raise ValueError("incomplete generation")
                    # Keep the gateway's thought signatures on complete assistant turns.
                    msg = {k:v for k,v in choice["message"].items() if v is not None}
                    msg["role"] = "assistant"
                    return msg,choice["finish_reason"]
                if r.status_code in (400,413,422):
                    detail = r.text[:4000].lower()
                    if "max_completion_tokens" in detail and self.token_param=="max_completion_tokens" and re.search(
                            "unsupported|unrecognized|unexpected|not allowed|unknown|not permitted",detail):
                        self.token_param = "max_tokens"
                        continue
                    if "image" in detail and any(isinstance(m.get("content"),list) for m in messages):
                        raise NoVision()
                    if r.status_code==413 or re.search(
                            r"context.?length|context.?window|too long|too many tokens|exceed.{0,50}(token|context)|input token limit",detail):
                        raise Repack()
                if r.status_code not in (408,409,429) and r.status_code<500:
                    raise RuntimeError(f"model endpoint HTTP {r.status_code}, request not retried")
                retry = r.headers.get("Retry-After","")
                if retry.isdigit():
                    delay = min(150,max(delay,int(retry)))
                reason = str(r.status_code)
            except (httpx.TransportError,ValueError,KeyError,TypeError,IndexError) as exc:
                reason = type(exc).__name__
            if attempt<5:
                await self.s.log(f"datum model retry {attempt+1} reason={reason} wait={int(delay)}")
                await asyncio.sleep(delay)
        raise RuntimeError("model endpoint failed after bounded retries")
