"""本机授权结果页面，仅负责展示，不参与授权状态和凭证处理。"""
from __future__ import annotations

import json
from html import escape
from importlib.resources import files
from string import Template


_BRAND_ICON = json.loads(
    files("scripts").joinpath("qinghui-icon.json").read_text(encoding="utf-8")
)["dataUri"]


_PAGES = {
    "success": {
        "label": "授权已完成", "title": "授权成功",
        "next_title": "返回 WorkBuddy，继续创作",
        "next_copy": "切回 WorkBuddy，继续刚才的任务。",
        "footer": "此标签页可以直接关闭，不影响已完成的授权。",
        "icon": '<path d="m14 25 8 8 15-17"/>',
    },
    "canceled": {
        "label": "本次授权已结束", "title": "已取消授权",
        "next_title": "返回 WorkBuddy",
        "next_copy": "如需继续，请在 WorkBuddy 中重新发起授权。",
        "footer": "此标签页可以直接关闭。",
        "icon": '<path d="m17 17 16 16m0-16L17 33"/>',
    },
    "expired": {
        "label": "请重新发起授权", "title": "授权链接已过期",
        "next_title": "回到 WorkBuddy，重新授权",
        "next_copy": "请重新发起授权，并使用最新打开的授权页面。",
        "footer": "旧链接已失效，此标签页可以直接关闭。",
        "icon": '<circle cx="25" cy="25" r="14"/><path d="M25 17v9l6 4"/>',
    },
    "error": {
        "label": "授权尚未完成", "title": "授权暂未完成",
        "next_title": "返回 WorkBuddy 查看提示",
        "next_copy": "请查看授权状态和错误提示，再决定是否重新尝试。",
        "footer": "请以 WorkBuddy 中的授权状态为准。",
        "icon": '<path d="M25 15v13m0 7h.01"/>',
    },
}


_TEMPLATE = Template('''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>$title · 清绘</title>
  <style>
    * { box-sizing: border-box; }
    :root { color-scheme: light; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; }
    body {
      --accent: #15805a; --soft: #e9f7ef; --ring: #f4fbf7;
      margin: 0; min-height: 100vh; min-height: 100svh;
      display: grid; place-items: center; padding: 40px 20px;
      color: #182b3b; background: radial-gradient(ellipse at 18% 10%, #eaf5f2 0, transparent 48%),
        radial-gradient(ellipse at 88% 92%, #edf3fc 0, transparent 46%), #f5f7fa;
    }
    body[data-state="canceled"] { --accent: #617486; --soft: #edf2f6; --ring: #f6f8fa; }
    body[data-state="expired"] { --accent: #a96b14; --soft: #fff5e3; --ring: #fffbf3; }
    body[data-state="error"] { --accent: #bc4d43; --soft: #fff0ec; --ring: #fff8f5; }
    .card {
      width: 100%; max-width: 560px; padding: 32px 40px 26px;
      background: #fff; border: 1px solid #e5ebf0; border-radius: 28px;
      box-shadow: 0 18px 60px rgba(28, 57, 72, .07), 0 3px 12px rgba(28, 57, 72, .025);
    }
    .header { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand-mark { display: block; width: 36px; height: 36px; flex: 0 0 36px; object-fit: contain; }
    .brand-name { font-size: 19px; font-weight: 650; letter-spacing: 1px; }
    .context { font-size: 12px; color: #637180; background: #f5f7f9; padding: 7px 10px; border: 1px solid #edf0f3; border-radius: 8px; white-space: nowrap; }
    .result { text-align: center; padding: 42px 0 30px; }
    .icon-wrap { display: grid; place-items: center; width: 102px; height: 102px; margin: 0 auto 23px; background: var(--ring); border-radius: 50%; }
    .icon { display: grid; place-items: center; width: 78px; height: 78px; color: var(--accent); background: var(--soft); border: 1px solid color-mix(in srgb, var(--accent) 13%, transparent); border-radius: 50%; }
    .icon svg { width: 48px; height: 48px; fill: none; stroke: currentColor; stroke-width: 3; stroke-linecap: round; stroke-linejoin: round; }
    .state { color: var(--accent); font-size: 13px; font-weight: 600; letter-spacing: 1px; margin: 0 0 9px; }
    h1 { font-size: 32px; line-height: 1.4; letter-spacing: 1px; margin: 0; font-weight: 650; }
    .message { color: #657584; font-size: 15px; line-height: 1.9; margin: 13px auto 0; max-width: 400px; overflow-wrap: anywhere; }
    .next { display: flex; align-items: flex-start; gap: 13px; padding: 19px 20px; background: #f7f9fb; border: 1px solid #eaf0f4; border-radius: 15px; }
    .next-icon { display: grid; place-items: center; flex: 0 0 30px; height: 30px; margin-top: 2px; background: #fff; border: 1px solid #e5ebf1; border-radius: 9px; color: #526a80; }
    .next-icon svg { width: 17px; height: 17px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
    .next-label { font-size: 11px; letter-spacing: 1px; color: #637584; margin: 0 0 4px; }
    h2 { margin: 0; font-size: 16px; font-weight: 600; line-height: 1.6; }
    .next-copy { margin: 5px 0 0; color: #61717e; font-size: 13px; line-height: 1.8; }
    .footer { margin: 22px 0 0; text-align: center; color: #657584; font-size: 12px; line-height: 1.8; }
    .signature { margin: 23px 0 0; padding-top: 18px; border-top: 1px solid #f0f3f5; text-align: center; color: #687888; font-size: 11px; letter-spacing: 1.2px; }
    @media (max-width: 480px) {
      body { padding: 24px 16px; }
      .card { padding: 26px 24px 22px; border-radius: 23px; }
      .result { padding-top: 34px; padding-bottom: 26px; }
      h1 { font-size: 28px; }
      .message { font-size: 14px; }
      .next { padding: 16px 14px; gap: 10px; }
      h2 { font-size: 15px; }
      .context { font-size: 11px; padding: 6px 8px; }
    }
  </style>
</head>
<body data-state="$variant">
  <main class="card" aria-labelledby="result-title">
    <header class="header">
      <div class="brand"><img class="brand-mark" src="$brand_icon" alt="" aria-hidden="true" width="36" height="36"><span class="brand-name">清绘</span></div>
      <span class="context">WorkBuddy 账号授权</span>
    </header>
    <section class="result">
      <div class="icon-wrap" aria-hidden="true"><div class="icon"><svg viewBox="0 0 50 50">$icon</svg></div></div>
      <p class="state">$label</p>
      <h1 id="result-title">$title</h1>
      <p class="message">$message</p>
    </section>
    <aside class="next" aria-label="下一步">
      <div class="next-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 12h14m-5-5 5 5-5 5"/></svg></div>
      <div><p class="next-label">下一步</p><h2>$next_title</h2><p class="next-copy">$next_copy</p></div>
    </aside>
    <p class="footer">$footer</p>
    <p class="signature">QINGHUI · 清绘 AI 创意平台</p>
  </main>
</body>
</html>
''')


def render_auth_page(message: str, *, variant: str = "error") -> bytes:
    """授权处理器明确指定展示状态；页面不请求网络，不展示回调参数。"""
    content = _PAGES[variant]
    values = {key: escape(value) for key, value in content.items() if key != "icon"}
    return _TEMPLATE.substitute(**values, variant=variant, brand_icon=_BRAND_ICON, icon=content["icon"], message=escape(message)).encode("utf-8")
