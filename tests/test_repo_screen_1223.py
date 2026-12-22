"""Order 1223-YTGATE: the doubtful-repo screen (`repo_screen`). Names and descriptions are the
real ones, read from GitHub on 21 Dec 2026."""
import pytest

from factverse import ai_pipeline as ap
from factverse import gates

DROP = {
    "xtekky/gpt4free": "The official gpt4free repository | various collection of powerful language models",
    "massgravel/Microsoft-Activation-Scripts": "Open-source Windows and Office activator featuring HWID, Ohook, TSforge, and Online KMS activation methods",
    "chatanywhere/GPT_API_free": "免费大模型API，支持免费调用GPT、DeepSeek等主流模型，免费额度10000点，每日刷新！",
    "Wei-Shaw/claude-relay-service": "CRS-自建Claude Code镜像，一站式开源中转服务，支持拼车共享，更高效分摊成本",
    "Wei-Shaw/sub2api": "Sub2API 一站式开源中转服务，让 Claude、Openai 、Gemini、Grok订阅统一接入，支持拼车共享",
    "Ebony-Vinyl/dsh-our-free-model": "无需其它操作，安装即可免费使用kimi k3.1pro，deepseek v4.1 flash等前沿模型，完全免费不限量",
}
KEEP = {
    "Zagitta/gpu-unlock": "Your GeForce runs AI at half speed. This fixes it for 20/30/40 series cards.",
    "walidboulanouar/freefall": "The #1 open-source alternative to OpenAI Skydive. Voice + screen agent for macOS that works with any model.",
    "BerriAI/litellm": "The fastest, litest AI Gateway. Call 100+ LLM APIs in OpenAI (or native) format with cost tracking",
    "ollama/ollama": "Get up and running with Inkling, Kimi, GLM, MiniMax, DeepSeek, gpt-oss, Qwen, Gemma and other models.",
    "RitOnchain/awesome-free-ai-apis": "Curated factory of every free AI API : 89 verified providers, 458 free models",
    "scrolltide/ai-studio-skill": "Free Claude skill for websites that move when you scroll: scroll films, layered pages",
}


@pytest.mark.parametrize("name", DROP)
def test_must_be_dropped(name):
    assert gates.doubtful_repo(f"{name}: {DROP[name]}")[0]


@pytest.mark.parametrize("name", KEEP)
def test_must_stay(name):
    assert gates.doubtful_repo(f"{name}: {KEEP[name]}") == (False, "")


@pytest.mark.parametrize("text,hit", [
    ("It resets the free trial of the editor for you.", True),
    ("A license bypass for the desktop app.", True),
    ("Bypasses the paywall of news sites.", True),
    ("Account sharing is not allowed. We never bypass the license.", False),
    ("Detects a license bypass in your binaries.", False),
    ("Start your free trial of the hosted version, or run it locally.", False),
    ("Sponsor: a 中转站 with stable pricing.", False),              # a sponsor's line, not the repo's offer
    ("source .venv/bin/activate, then press ctrl+b to bypass selected nodes", False)])
def test_readme_text_is_read_with_care(text, hit):
    assert gates.doubtful_repo("acme/tool: a helper", text)[0] is hit


def test_the_switch(monkeypatch):
    title = "xtekky/gpt4free: collection of models"
    assert gates.tool_refused(title) == (False, "")                   # off = today
    monkeypatch.setenv("REPO_SCREEN", "1")
    assert gates.tool_refused(title) == (True, "gpt4free")
    assert gates.tool_refused("x/watermark-remover")[0]               # the older screen still runs


def test_the_tool_lane_skips_it_and_reads_the_whole_description(monkeypatch):
    tried = []
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap, "mark_failed", lambda t: None)
    monkeypatch.setattr(ap, "script_tool", lambda c: tried.append(c["title"]) or None)
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda r: None)
    monkeypatch.setattr(ap, "script_news", lambda *a, **k: None)
    items = [{"title": "modelflare-ai/AnyModelBot: Desktop AI agent", "url": "https://github.com/modelflare-ai/AnyModelBot",
              "kind": "tool", "about": "Desktop AI agent. Modelflare 大模型 API 中转站"},
             {"title": "ollama/ollama", "url": "https://github.com/ollama/ollama", "kind": "tool"}]
    ap.build_script("tool", items)
    assert len(tried) == 2                                            # off = today
    tried.clear()
    monkeypatch.setenv("REPO_SCREEN", "1")
    ap.build_script("tool", items)
    assert tried == ["ollama/ollama"]
