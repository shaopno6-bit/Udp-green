# RuN____Me.py
import asyncio, json, os, re, sys, threading, time, hashlib, signal, traceback, shutil
from pathlib import Path
from flask import Flask, request, jsonify, session, redirect, render_template, render_template_string, url_for, Response
from datetime import timedelta
from jinja2 import DictLoader

from multi_match import main_loop as mm_main_loop

BASE               = Path(__file__).parent
DATA_DIR           = Path(os.environ.get("DATA_DIR", str(BASE)))
DATA_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES          = BASE
USERS_FILE         = DATA_DIR / "users.json"
ACCOUNTS_FILE      = DATA_DIR / "accounts.json"
USER_ACCOUNTS_FILE = DATA_DIR / "user_accounts.json"
STATE_FILE         = DATA_DIR / "state.json"

# Seed the bundled account library once when a Railway Volume is first mounted.
_BUNDLED_ACCOUNTS = BASE / "accounts.json"
if not ACCOUNTS_FILE.exists() and _BUNDLED_ACCOUNTS.exists() and ACCOUNTS_FILE != _BUNDLED_ACCOUNTS:
    shutil.copy2(_BUNDLED_ACCOUNTS, ACCOUNTS_FILE)

_USERS_LOCK = threading.Lock()
_STATE_LOCK = threading.Lock()
_UACC_LOCK  = threading.Lock()

app = Flask(__name__)
app.jinja_loader = DictLoader({'base.html': '<!doctype html>\n<html lang="en">\n<head>\n  <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n  <meta name="theme-color" content="#090d18">\n  <title>{% block title %}SHAPPNO{% endblock %}</title>\n  <link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap" rel="stylesheet">\n  <style>{{ embedded_css|safe }}</style>\n  {% block head %}{% endblock %}\n</head>\n<body>\n  <div class="ambient ambient-a"></div><div class="ambient ambient-b"></div>\n  <header class="topbar">\n    <a class="brand" href="{{ url_for(\'index\') }}"><span class="brand-mark">S</span><span>SHAPPNO<span class="brand-muted"> / CONTROL</span></span></a>\n    {% if session.get(\'user\') %}\n    <div class="top-actions"><span class="user-pill"><i></i>{{ session.get(\'user\') }}</span><a class="btn btn-quiet btn-small" href="{{ url_for(\'logout\') }}">Logout ↗</a></div>\n    {% else %}<a class="btn btn-quiet btn-small" href="{{ url_for(\'login\') }}">Sign in ↗</a>{% endif %}\n  </header>\n  <main class="page">{% block content %}{% endblock %}</main>\n  <footer class="footer"><span>SHAPPNO PANEL</span><span>SHAPPNO · CONTROL CENTER</span></footer>\n  {% block scripts %}{% endblock %}\n</body>\n</html>', 'landing.html': '{% extends "base.html" %}{% block title %}SHAPPNO · Home{% endblock %}\n{% block content %}\n<section class="hero">\n  <div class="hero-copy">\n    <div class="eyebrow"><span class="pulse"></span> MULTI-ACCOUNT CONTROL CENTER</div>\n    <h1>Control your<br><span class="gradient-text">workflow.</span></h1>\n    <p class="hero-lead">A clean command center to manage your account list, monitor sessions, and track activity from one place.</p>\n    <div class="hero-actions"><a class="btn btn-primary" href="{{ url_for(\'login\') }}">Open dashboard <span>→</span></a><a class="btn btn-outline" href="{{ url_for(\'register\') }}">Create account</a></div>\n    <div class="hero-note"><span class="mini-dot"></span> Secure sign-in · Personal workspace</div>\n  </div>\n  <div class="hero-visual">\n    <div class="visual-window">\n      <div class="window-top"><div class="window-dots"><b></b><b></b><b></b></div><span>LIVE OVERVIEW</span><span class="live-tag">● READY</span></div>\n      <div class="visual-content">\n        <div class="visual-label">SESSION SUMMARY</div>\n        <div class="visual-number">01<span> / CONTROL</span></div>\n        <div class="visual-bars"><i style="width:82%"></i><i style="width:56%"></i><i style="width:69%"></i></div>\n        <div class="visual-bottom"><span>ACCOUNT MANAGEMENT</span><span>ACTIVITY MONITOR</span></div>\n      </div>\n    </div>\n    <div class="float-card"><span class="float-icon">✦</span><div><b>One workspace</b><small>Everything in view</small></div></div>\n  </div>\n</section>\n<section class="feature-grid">\n  <article class="feature-card"><span class="feature-no">01</span><div class="feature-icon">⌘</div><h3>Central control</h3><p>Start, stop, and reset your configured workflow from one dashboard.</p></article>\n  <article class="feature-card"><span class="feature-no">02</span><div class="feature-icon">▤</div><h3>Account library</h3><p>Import account data from JSON or text and manage your own list.</p></article>\n  <article class="feature-card"><span class="feature-no">03</span><div class="feature-icon">⌁</div><h3>Live activity</h3><p>Keep an eye on session counters, account status, and recent events.</p></article>\n</section>\n{% endblock %}', 'login.html': '{% extends "base.html" %}{% block title %}Sign in · SHAPPNO{% endblock %}\n{% block content %}\n<section class="auth-layout">\n  <div class="auth-aside"><div class="eyebrow"><span class="pulse"></span> YOUR WORKSPACE</div><h1>Good to<br><span class="gradient-text">see you.</span></h1><p>Sign in to continue to your private control panel.</p><div class="aside-line"></div><small>SHAPPNO / ACCESS PORTAL</small></div>\n  <div class="auth-card"><div class="card-kicker">WELCOME BACK</div><h2>Sign in</h2><p class="muted">Enter your account details below.</p>\n    {% if error %}<div class="alert">{{ error }}</div>{% endif %}\n    <form method="post" class="form-stack"><label>Username<input name="username" autocomplete="username" placeholder="Your username" required></label><label>Password<input type="password" name="password" autocomplete="current-password" placeholder="Your password" required></label><button class="btn btn-primary btn-full" type="submit">Continue <span>→</span></button></form>\n    <div class="auth-switch">New here? <a href="{{ url_for(\'register\') }}">Create an account</a></div>\n  </div>\n</section>\n{% endblock %}', 'register.html': '{% extends "base.html" %}{% block title %}Create account · SHAPPNO{% endblock %}\n{% block content %}\n<section class="auth-layout">\n  <div class="auth-aside"><div class="eyebrow"><span class="pulse"></span> START HERE</div><h1>Your space.<br><span class="gradient-text">Your control.</span></h1><p>Create a login to access your personal workspace and account library.</p><div class="aside-line"></div><small>SHAPPNO / NEW ACCESS</small></div>\n  <div class="auth-card"><div class="card-kicker">GET STARTED</div><h2>Create account</h2><p class="muted">Choose a username and a strong password.</p>\n    {% if error %}<div class="alert">{{ error }}</div>{% endif %}\n    <form method="post" class="form-stack"><label>Username<input name="username" autocomplete="username" minlength="3" placeholder="At least 3 characters" required></label><label>Password<input type="password" name="password" autocomplete="new-password" minlength="6" placeholder="At least 6 characters" required></label><button class="btn btn-primary btn-full" type="submit">Create workspace <span>→</span></button></form>\n    <div class="auth-switch">Already registered? <a href="{{ url_for(\'login\') }}">Sign in</a></div>\n  </div>\n</section>\n{% endblock %}', 'dashboard.html': '{% extends "base.html" %}{% block title %}Dashboard · SHAPPNO{% endblock %}\n{% block head %}<meta name="description" content="SHAPPNO Control dashboard">{% endblock %}\n{% block content %}\n<div class="dash-head"><div><div class="eyebrow"><span class="pulse"></span> CONTROL CENTER</div><h1>Dashboard<span class="heading-period">.</span></h1><p class="muted">Welcome back, {{ username }}. Here\'s your workspace overview.</p></div><div class="dash-status" id="connection"><i></i> CONNECTING</div></div>\n<section class="stats-grid">\n  <article class="stat-card"><span class="stat-label">MATCHES STARTED</span><strong id="s-spawned">0</strong><span class="stat-foot">Total spawned</span><span class="stat-symbol">↗</span></article>\n  <article class="stat-card"><span class="stat-label">MATCHES JOINED</span><strong id="s-joined">0</strong><span class="stat-foot">Join events</span><span class="stat-symbol">⌁</span></article>\n  <article class="stat-card"><span class="stat-label">COMPLETED</span><strong id="s-completed">0</strong><span class="stat-foot">Finished sessions</span><span class="stat-symbol">✓</span></article>\n  <article class="stat-card"><span class="stat-label">ACCOUNTS</span><strong id="s-accounts">0</strong><span class="stat-foot">In this run</span><span class="stat-symbol">▤</span></article>\n</section>\n<div class="dash-grid">\n  <section class="panel control-panel">\n    <div class="panel-heading"><div><span class="card-kicker">01 / CONFIGURATION</span><h2>Run control</h2></div><span class="panel-icon">⌘</span></div>\n    <form id="run-form" class="form-stack">\n      <label>Map code<input id="map-code" placeholder="Paste 36-character map code" maxlength="80" required></label>\n      <div class="two-fields"><label>Completion target<input id="target" type="number" min="1" value="1000"></label><label>Follow target UID <span class="optional">OPTIONAL</span><input id="follow-uid" type="number" min="0" placeholder="0"></label></div>\n      <div class="button-row"><button class="btn btn-primary" id="start-btn" type="submit">▶ Start workflow</button><button class="btn btn-danger" id="stop-btn" type="button">■ Stop</button><button class="btn btn-quiet" id="reset-btn" type="button">↺ Reset</button></div>\n      <div class="notice" id="run-message">Ready when you are. Check your configuration before starting.</div>\n    </form>\n    <div class="run-summary"><span>RUN STATUS</span><b id="run-status"><i class="status-dot"></i> IDLE</b></div>\n  </section>\n  <section class="panel account-panel">\n    <div class="panel-heading"><div><span class="card-kicker">02 / ACCOUNT LIBRARY</span><h2>Accounts</h2></div><span class="count-pill" id="account-count">0 saved</span></div>\n    <div class="account-actions"><label class="upload-btn">↑ Upload JSON / TXT<input type="file" id="account-file" accept=".json,.jsonl,.txt"></label><button class="btn btn-outline btn-small" id="clear-accounts">Clear list</button></div>\n    <div class="inline-add"><input id="new-uid" placeholder="UID"><input id="new-password" type="password" placeholder="Password"><button class="btn btn-primary btn-small" id="add-account">Add</button></div>\n    <textarea id="bulk-accounts" rows="3" placeholder="Or paste UID:password lines, one account per line"></textarea>\n    <button class="btn btn-outline btn-small" id="import-accounts">Import pasted accounts</button>\n    <div class="account-list" id="account-list"><div class="empty-state">Loading account list…</div></div>\n    <p class="tiny-note">Passwords are masked in this list. Keep your account file private.</p>\n  </section>\n</div>\n<section class="panel activity-panel">\n  <div class="panel-heading"><div><span class="card-kicker">03 / LIVE MONITOR</span><h2>Activity stream</h2></div><span class="live-tag">● LIVE</span></div>\n  <div class="log-toolbar"><span>RECENT EVENTS</span><button class="text-button" id="clear-view">Clear view</button></div>\n  <div class="log-window" id="log-window"><div class="empty-state">Waiting for activity…</div></div>\n</section>\n{% endblock %}\n{% block scripts %}\n<script>\nconst $ = id => document.getElementById(id);\nconst fmt = n => Number(n || 0).toLocaleString();\nasync function api(url, options={}) {\n  const res = await fetch(url, {credentials:\'same-origin\', ...options});\n  const data = await res.json().catch(()=>({error:\'Invalid server response\'}));\n  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);\n  return data;\n}\nconst post = (url, body={}) => api(url,{method:\'POST\',headers:{\'Content-Type\':\'application/json\'},body:JSON.stringify(body)});\nfunction message(text, bad=false){ $(\'run-message\').textContent=text; $(\'run-message\').classList.toggle(\'error-text\',bad); }\nfunction setRun(running){ $(\'run-status\').innerHTML = running ? \'<i class="status-dot active"></i> RUNNING\' : \'<i class="status-dot"></i> IDLE\'; $(\'connection\').innerHTML = \'<i></i> CONNECTED\'; $(\'connection\').classList.add(\'connected\'); }\nasync function refreshStatus(){\n  try {\n    const d=await api(\'/api/status\'); setRun(d.running);\n    $(\'s-spawned\').textContent=fmt(d.total_spawned); $(\'s-joined\').textContent=fmt(d.total_joined);\n    $(\'s-completed\').textContent=fmt(d.total_completed); $(\'s-accounts\').textContent=fmt((d.accounts||[]).length);\n    $(\'target\').value = $(\'target\').value || d.target || 1000;\n  } catch(e){ $(\'connection\').textContent=\'● OFFLINE\'; $(\'connection\').classList.remove(\'connected\'); }\n}\nasync function refreshAccounts(){\n  try {\n    const d=await api(\'/api/accounts\'); const list=$(\'account-list\'); const arr=d.accounts||[];\n    $(\'account-count\').textContent=arr.length+\' saved\';\n    if(!arr.length){list.innerHTML=\'<div class="empty-state">No personal accounts yet. Upload a file or add one above.</div>\';return;}\n    list.innerHTML=arr.map(a=>`<div class="account-item"><span class="account-avatar">A</span><span class="account-uid">${escapeHtml(a.uid)}</span><span class="account-mask">${escapeHtml(a.password)}</span><button class="remove-account" data-uid="${encodeURIComponent(a.uid)}" aria-label="Remove account">×</button></div>`).join(\'\');\n    list.querySelectorAll(\'.remove-account\').forEach(b=>b.addEventListener(\'click\',async()=>{try{await api(\'/api/accounts/\'+b.dataset.uid,{method:\'DELETE\'});refreshAccounts();}catch(e){message(e.message,true);}}));\n  }catch(e){$(\'account-list\').textContent=e.message;}\n}\nfunction escapeHtml(s){return String(s).replace(/[&<>"\']/g,c=>({\'&\':\'&amp;\',\'<\':\'&lt;\',\'>\':\'&gt;\',\'"\':\'&quot;\',"\'":\'&#39;\'}[c]));}\n$(\'run-form\').addEventListener(\'submit\',async e=>{\n  e.preventDefault(); const map=$(\'map-code\').value.trim();\n  if(map.replace(/^#?FREEFIRE/i,\'\').split(\'/\')[0].trim().length!==36){message(\'Map code must contain exactly 36 characters.\',true);return;}\n  $(\'start-btn\').disabled=true; message(\'Starting workflow…\');\n  try{const d=await post(\'/api/start\',{map_code:map,target:Number($(\'target\').value)||1000,follow_target_uid:Number($(\'follow-uid\').value)||0});if(!d.ok)throw new Error(d.error);message(\'Start request accepted.\');await refreshStatus();}\n  catch(err){message(err.message,true);}finally{$(\'start-btn\').disabled=false;}\n});\n$(\'stop-btn\').onclick=async()=>{try{const d=await post(\'/api/stop\');if(!d.ok)throw new Error(d.error);message(\'Stop request sent.\');refreshStatus();}catch(e){message(e.message,true);}};\n$(\'reset-btn\').onclick=async()=>{if(!confirm(\'Reset counters and saved run state?\'))return;try{const d=await post(\'/api/reset\');if(!d.ok)throw new Error(d.error);message(\'Run state reset.\');refreshStatus();}catch(e){message(e.message,true);}};\n$(\'add-account\').onclick=async()=>{try{const d=await post(\'/api/accounts\',{uid:$(\'new-uid\').value,password:$(\'new-password\').value});if(!d.ok)throw new Error(d.error);$(\'new-uid\').value=\'\';$(\'new-password\').value=\'\';message(\'Account saved.\');refreshAccounts();}catch(e){message(e.message,true);}};\n$(\'import-accounts\').onclick=async()=>{try{const d=await post(\'/api/accounts/import\',{text:$(\'bulk-accounts\').value});$(\'bulk-accounts\').value=\'\';message(`Imported ${d.added} account(s).`);refreshAccounts();}catch(e){message(e.message,true);}};\n$(\'account-file\').onchange=async e=>{const f=e.target.files[0];if(!f)return;const fd=new FormData();fd.append(\'file\',f);try{const r=await fetch(\'/api/accounts/upload\',{method:\'POST\',body:fd,credentials:\'same-origin\'});const d=await r.json();if(!r.ok||!d.ok)throw new Error(d.error||\'Upload failed\');message(`Imported ${d.added} account(s) · ${d.total} total.`);refreshAccounts();}catch(err){message(err.message,true);}e.target.value=\'\';};\n$(\'clear-accounts\').onclick=async()=>{if(!confirm(\'Remove all accounts from your personal list?\'))return;try{await api(\'/api/accounts/all\',{method:\'DELETE\'});message(\'Personal account list cleared.\');refreshAccounts();}catch(e){message(e.message,true);}};\n$(\'clear-view\').onclick=()=>{$(\'log-window\').innerHTML=\'<div class="empty-state">View cleared. New events will appear here.</div>\';};\nlet logCursor=0;\nasync function refreshLogs(){try{const d=await api(\'/api/logs?after=\'+logCursor+\'&limit=100\');logCursor=d.cursor;const win=$(\'log-window\');if(d.logs&&d.logs.length){if(win.querySelector(\'.empty-state\'))win.innerHTML=\'\';d.logs.forEach(line=>{const div=document.createElement(\'div\');div.className=\'log-line\';div.textContent=line;win.appendChild(div);});win.scrollTop=win.scrollHeight;}}catch(e){}}\nrefreshStatus();refreshAccounts();refreshLogs();setInterval(refreshStatus,2500);setInterval(refreshLogs,1800);setInterval(refreshAccounts,10000);\n</script>\n{% endblock %}'})
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "ffbot-" + hashlib.sha256(str(BASE).encode()).hexdigest()[:32],
)
app.permanent_session_lifetime = timedelta(days=7)

EMBEDDED_CSS = '\n*{box-sizing:border-box}\n:root{--bg:#070b13;--panel:#101827;--panel2:#151f31;--line:#26344b;--text:#f4f7ff;--muted:#91a0b8;--cyan:#45e0c2;--blue:#7898ff;--danger:#ff7188}\nhtml{min-height:100%;background:var(--bg)}\nbody{margin:0;color:var(--text);font-family:"DM Sans",sans-serif;background:radial-gradient(ellipse at 8% 0%,#163b4b55,transparent 38%),radial-gradient(ellipse at 95% 25%,#293c7650,transparent 35%),var(--bg);min-height:100vh;overflow-x:hidden}\n.ambient{position:fixed;width:340px;height:340px;border-radius:50%;filter:blur(110px);opacity:.10;pointer-events:none;z-index:0}.ambient-a{background:#36e0c2;top:12%;left:-220px}.ambient-b{background:#627dff;right:-250px;bottom:5%}\n.topbar,.page,.footer{position:relative;z-index:1}.topbar{height:76px;max-width:1200px;margin:auto;padding:0 28px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line)}\n.brand{display:flex;align-items:center;gap:11px;color:var(--text);text-decoration:none;font:700 15px "Space Grotesk";letter-spacing:1.8px}.brand-mark{width:36px;height:36px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(135deg,var(--cyan),#7898ff);color:#07131c;font-size:21px;box-shadow:0 7px 24px #45e0c233}.brand-muted{color:#8b9ab3;font-weight:500}.top-actions{display:flex;align-items:center;gap:16px}.user-pill,.dash-status{font-size:11px;letter-spacing:1px;color:#b7c4d9}.user-pill i,.dash-status i,.pulse{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--cyan);margin-right:8px;box-shadow:0 0 12px #45e0c2}\n.page{max-width:1200px;margin:auto;padding:42px 28px 70px}.footer{max-width:1200px;margin:auto;padding:22px 28px 28px;border-top:1px solid var(--line);display:flex;justify-content:space-between;color:#65728a;font-size:10px;letter-spacing:1.2px}\nh1,h2,h3,p{margin-top:0}h1,h2,h3{font-family:"Space Grotesk",sans-serif}h1{font-size:clamp(42px,6vw,72px);line-height:1.02;letter-spacing:-3px;margin:20px 0}h2{font-size:25px;margin:7px 0 0}h3{font-size:18px;margin:0 0 9px}.gradient-text{background:linear-gradient(100deg,var(--cyan),#91aaff 58%,#c29aff);-webkit-background-clip:text;background-clip:text;color:transparent}.heading-period{color:var(--cyan)}.eyebrow,.card-kicker{font-size:10px;letter-spacing:1.8px;color:var(--cyan);font-weight:700}.eyebrow{display:flex;align-items:center}.pulse{width:6px;height:6px;animation:pulse 1.7s infinite}@keyframes pulse{50%{opacity:.35;box-shadow:0 0 2px var(--cyan)}}\n.btn{border:1px solid transparent;border-radius:12px;padding:13px 17px;display:inline-flex;align-items:center;justify-content:center;gap:18px;text-decoration:none;font:700 13px "DM Sans";cursor:pointer;transition:.18s}.btn:hover{transform:translateY(-2px);filter:brightness(1.08)}.btn:disabled{opacity:.55;cursor:wait;transform:none}.btn-primary{background:linear-gradient(110deg,var(--cyan),#91a4ff);color:#08121e;box-shadow:0 8px 26px #5fe0d31c}.btn-outline{border-color:#34435e;color:#dce6f8;background:#111a2a}.btn-quiet{color:#aab7cc;background:#101827;border-color:var(--line)}.btn-danger{color:#ff9aaa;background:#ff718814;border-color:#ff71883d}.btn-small{padding:9px 12px;font-size:11px}.btn-full{width:100%;margin-top:5px}\n.hero{display:grid;grid-template-columns:1fr 1fr;gap:55px;align-items:center;padding:70px 3px 80px}.hero-copy{max-width:550px}.hero-lead{color:var(--muted);font-size:16px;line-height:1.8;max-width:480px}.hero-actions{display:flex;gap:12px;margin-top:30px;flex-wrap:wrap}.hero-note{margin-top:28px;color:#7d8ba4;font-size:11px}.mini-dot{display:inline-block;width:5px;height:5px;background:var(--cyan);border-radius:50%;margin:0 8px 2px 0}\n.hero-visual{position:relative;padding:35px 10px}.visual-window{border:1px solid #52617c55;border-radius:24px;background:linear-gradient(145deg,#17263d,#0b1322);padding:18px;box-shadow:0 35px 90px #0008;transform:rotate(1deg)}.window-top{display:flex;align-items:center;justify-content:space-between;color:#8291aa;font-size:9px;letter-spacing:1.4px}.window-dots{display:flex;gap:5px}.window-dots b{width:6px;height:6px;border-radius:50%;background:#71829f}.live-tag{font-size:9px;letter-spacing:1px;color:var(--cyan);background:#62e5dc12;padding:7px 9px;border-radius:20px}.visual-content{padding:55px 24px 28px}.visual-label{font-size:10px;letter-spacing:2px;color:#8190aa}.visual-number{font:700 58px "Space Grotesk";margin:10px 0 30px}.visual-number span{font:500 12px "DM Sans";color:#8492aa;letter-spacing:1px}.visual-bars{display:grid;gap:10px}.visual-bars i{height:7px;border-radius:8px;background:linear-gradient(90deg,var(--cyan),#8d9dff);opacity:.85}.visual-bars i:nth-child(2){opacity:.45}.visual-bars i:nth-child(3){opacity:.65}.visual-bottom{display:flex;justify-content:space-between;margin-top:38px;color:#71819a;font-size:8px;letter-spacing:1px}.float-card{position:absolute;bottom:3px;left:-12px;display:flex;align-items:center;gap:12px;padding:14px 18px;border:1px solid var(--line);border-radius:14px;background:#121d2e;box-shadow:0 14px 40px #0006}.float-icon{color:var(--cyan);font-size:23px}.float-card small{display:block;color:var(--muted);margin-top:3px}\n.feature-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}.feature-card,.panel,.stat-card,.auth-card{border:1px solid var(--line);border-radius:19px;background:linear-gradient(145deg,#121d2d,#0d1523);box-shadow:0 16px 45px #0003}.feature-card{padding:24px;position:relative}.feature-no{color:#60718e;font-size:10px;letter-spacing:2px}.feature-icon{font-size:24px;color:var(--cyan);margin:18px 0}.feature-card p{color:var(--muted);font-size:13px;line-height:1.7;margin:0}\n.auth-layout{display:grid;grid-template-columns:1fr 430px;gap:70px;align-items:center;max-width:1000px;margin:35px auto}.auth-aside p{color:var(--muted);line-height:1.8;max-width:420px}.auth-aside small{color:#73829a;letter-spacing:1.5px;font-size:10px}.aside-line{width:80px;height:2px;background:linear-gradient(90deg,var(--cyan),transparent);margin:35px 0}.auth-card{padding:32px}.auth-card h2{font-size:30px;margin:10px 0}.muted{color:var(--muted)}.card-kicker{font-size:9px}.form-stack{display:grid;gap:17px}.form-stack label,.two-fields label{display:grid;gap:8px;color:#c7d2e5;font-size:12px;font-weight:600}.form-stack input,.two-fields input,.inline-add input,.control-panel input,.account-panel textarea{width:100%;border:1px solid #2b3b54;border-radius:10px;background:#0a1220;color:var(--text);padding:13px 14px;outline:none;font:13px "DM Sans"}.form-stack input:focus,.two-fields input:focus,.inline-add input:focus,.account-panel textarea:focus{border-color:var(--cyan);box-shadow:0 0 0 3px #45e0c21a}.auth-switch{margin-top:20px;color:var(--muted);font-size:12px}.auth-switch a{color:var(--cyan);text-decoration:none}.alert{padding:11px 13px;border:1px solid #ff718855;background:#ff718814;border-radius:10px;color:#ff9aaa;font-size:12px}\n.dash-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:28px}.dash-head h1{font-size:46px;margin:12px 0}.dash-status{border:1px solid var(--line);border-radius:30px;padding:10px 14px}.dash-status.connected{color:var(--cyan)}.stats-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:18px}.stat-card{padding:20px;position:relative;overflow:hidden}.stat-label,.stat-foot{display:block;color:var(--muted);font-size:9px;letter-spacing:1.2px}.stat-card strong{display:block;font:700 32px "Space Grotesk";margin:12px 0 5px}.stat-foot{letter-spacing:0;font-size:11px}.stat-symbol{position:absolute;right:18px;top:15px;color:#45e0c255;font-size:24px}.dash-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.panel{padding:23px;margin-bottom:18px}.panel-heading{display:flex;align-items:center;justify-content:space-between;margin-bottom:22px}.panel-icon{font-size:22px;color:var(--cyan)}.two-fields{display:grid;grid-template-columns:1fr 1fr;gap:12px}.optional{color:#71829d;font-size:9px}.button-row{display:flex;gap:8px;flex-wrap:wrap}.notice{padding:12px;border-radius:10px;background:#45e0c20c;border:1px solid #45e0c222;color:#a9c8c7;font-size:11px}.error-text{color:#ff9aaa}.run-summary{border-top:1px solid var(--line);margin-top:20px;padding-top:15px;display:flex;justify-content:space-between;color:#71829d;font-size:10px;letter-spacing:1px}.run-summary b{color:var(--cyan)}.status-dot{display:inline-block;width:6px;height:6px;border-radius:50%;background:#74829a;margin-right:6px}.status-dot.active{background:var(--cyan);box-shadow:0 0 10px var(--cyan)}.count-pill{font-size:10px;color:var(--cyan);background:#45e0c212;padding:7px 10px;border-radius:20px}.account-actions,.inline-add{display:flex;gap:8px;align-items:center;margin-bottom:12px}.upload-btn{cursor:pointer;border:1px dashed #415574;border-radius:10px;padding:10px 12px;color:#c4d1e5;font-size:11px}.upload-btn input{display:none}.inline-add input{min-width:0;padding:10px}.account-panel textarea{resize:vertical;margin-bottom:9px}.account-list{display:grid;gap:8px;margin-top:16px}.empty-state{color:#71829d;font-size:12px;padding:15px;text-align:center;border:1px dashed #2b3b54;border-radius:10px}.tiny-note{color:#71829d;font-size:10px}.activity-panel{margin-top:2px}.log-toolbar{display:flex;justify-content:space-between;color:#71829d;font-size:9px;letter-spacing:1.2px}.text-button{border:0;background:none;color:var(--cyan);cursor:pointer}.log-window{max-height:340px;overflow:auto;margin-top:12px;background:#080f1b;border:1px solid var(--line);border-radius:12px;padding:12px;font:11px/1.7 monospace;color:#a8b8ce}\n@media(max-width:850px){.hero{grid-template-columns:1fr;gap:20px;padding:45px 0}.hero-visual{max-width:600px;width:100%;margin:auto}.feature-grid{grid-template-columns:1fr}.auth-layout{grid-template-columns:1fr;gap:20px;max-width:520px}.auth-aside h1{font-size:48px}.dash-grid{grid-template-columns:1fr}.stats-grid{grid-template-columns:repeat(2,1fr)}}\n@media(max-width:560px){.topbar{padding:0 16px;height:66px}.page{padding:28px 16px 50px}.footer{padding:18px 16px;gap:12px;flex-direction:column}.brand{font-size:12px}.hero h1{font-size:48px}.dash-head{align-items:flex-start;gap:10px;flex-direction:column}.dash-head h1{font-size:38px}.stats-grid{gap:9px}.stat-card{padding:15px}.stat-card strong{font-size:27px}.panel{padding:17px}.two-fields{grid-template-columns:1fr}.auth-card{padding:23px}.button-row .btn{flex:1}.inline-add{flex-wrap:wrap}.inline-add input{flex:1 1 40%}}\n'

@app.context_processor
def inject_embedded_css():
    return {"embedded_css": EMBEDDED_CSS}



@app.errorhandler(404)
def not_found(e): return "", 404


@app.errorhandler(Exception)
def _err(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException): return e
    tb = traceback.format_exc()
    print("\n[500]", tb, file=sys.stderr, flush=True)
    return f"<pre style='color:red'>{tb}</pre>", 500


_loop = None
def get_loop():
    global _loop
    if _loop is None:
        _loop = asyncio.new_event_loop()
        threading.Thread(target=_loop.run_forever, daemon=True).start()
    return _loop


# ═════════ users.json ═════════
def load_users():
    with _USERS_LOCK:
        if not USERS_FILE.exists(): return {}
        try: return json.loads(USERS_FILE.read_text())
        except Exception: return {}


def save_users(u):
    with _USERS_LOCK:
        USERS_FILE.write_text(json.dumps(u, indent=2))


def hash_pw(p): return hashlib.sha256(p.encode()).hexdigest()


def _ensure_default_admin():
    users = load_users()
    if not users:
        users["admin"] = hash_pw("admin")
        save_users(users)
        print("[web] created default user admin / admin — change it!", flush=True)


# ═════════ account parsing ═════════
UID_KEYS = ("uid","user","username","account","id","user_id","userid","user-id","acc")
PW_KEYS  = ("password","pass","pw","passwd","pwd","pass_word")


def _extract_uid_pw(item):
    if isinstance(item, str):
        for sep in (":","|",",",";"):
            if sep in item:
                u,p = item.split(sep,1); u,p = u.strip(),p.strip()
                if u and p: return u,p
        return None
    if isinstance(item,(list,tuple)) and len(item) >= 2:
        u,p = str(item[0]).strip(), str(item[1]).strip()
        return (u,p) if u and p else None
    if isinstance(item, dict):
        uid = pw = None
        for k in item.keys():
            kl = str(k).lower().strip()
            if uid is None and kl in UID_KEYS: uid = str(item[k]).strip()
            if pw  is None and kl in PW_KEYS:  pw  = str(item[k]).strip()
        return (uid,pw) if uid and pw else None
    return None


def load_accounts_from_file(path: Path):
    if not path.exists(): return []
    try: data = json.loads(path.read_text())
    except Exception: return []
    if isinstance(data, dict):
        for key in ("accounts","users","data","list","userlist"):
            if key in data and isinstance(data[key],(list,dict)):
                data = data[key]; break
    out, seen = [], set()
    def _add(u,p):
        u,p = str(u).strip(), str(p).strip()
        if u and p and u not in seen: seen.add(u); out.append({"uid":u,"password":p})
    if isinstance(data, dict):
        for k,v in data.items():
            if isinstance(v,str): _add(k,v)
            elif isinstance(v,dict):
                ext = _extract_uid_pw({"uid":k,**v})
                if ext: _add(*ext)
            elif isinstance(v,(list,tuple)) and len(v) >= 1: _add(k,v[0])
    elif isinstance(data, list):
        for it in data:
            ext = _extract_uid_pw(it)
            if ext: _add(*ext)
    return out


def load_accounts(): return load_accounts_from_file(ACCOUNTS_FILE)


def load_user_accounts_all():
    with _UACC_LOCK:
        if not USER_ACCOUNTS_FILE.exists(): return {}
        try: return json.loads(USER_ACCOUNTS_FILE.read_text())
        except Exception: return {}


def save_user_accounts_all(d):
    with _UACC_LOCK: USER_ACCOUNTS_FILE.write_text(json.dumps(d, indent=2))


def get_accounts_for_user(username):
    if not username: return load_accounts()
    own = load_user_accounts_all().get(username) or []
    norm = []
    for a in own:
        ext = _extract_uid_pw(a)
        if ext: norm.append({"uid":ext[0],"password":ext[1]})
    return norm if norm else load_accounts()


# ═════════ state.json ═════════
def load_state():
    with _STATE_LOCK:
        if not STATE_FILE.exists(): return {}
        try: return json.loads(STATE_FILE.read_text())
        except Exception: return {}


def save_state(s):
    with _STATE_LOCK: STATE_FILE.write_text(json.dumps(s, indent=2))


# ═════════ AccountRunner ═════════
class AccountRunner:
    def __init__(self, uid, password, cfg, callbacks, log):
        self.uid       = uid
        self.password  = password
        self.cfg       = cfg
        self.cb        = callbacks
        self.log       = log
        self.stop_event = None
        self.task      = None
        self.status    = "queued"
        self.spawned   = 0
        self.joined    = 0        # CMD 99 / 176 — match playing
        self.completed = 0        # CMD 103 — match finished
        self.cmd103_closes = 0
        self.idle_closes   = 0
        self.likes_sent    = 0
        self.likes_ok      = 0
        self.follows_sent  = 0
        self.follows_ok    = 0

    def _call(self, name, *args):
        cb = self.cb.get(name)
        if cb:
            try: cb(*args)
            except Exception as e: self.log(f"{self.uid}: {name} cb err {e!r}")

    def _on_match(self):    self.spawned += 1;   self._call('match', self.uid)
    def _on_join(self):     self.joined  += 1;   self._call('join',  self.uid)
    def _on_cmd103(self):   self.cmd103_closes += 1; self.completed += 1; self._call('cmd103', self.uid)
    def _on_idle(self):     self.idle_closes += 1; self._call('idle', self.uid)

    def _on_like(self, status):
        self.likes_sent += 1
        if status == 200: self.likes_ok += 1
        self._call('like', self.uid, status)

    def _on_follow(self, status):
        self.follows_sent += 1
        if status == 200: self.follows_ok += 1
        self._call('follow', self.uid, status)

    async def run(self):
        self.stop_event = asyncio.Event()
        self.status = "running"
        self.log(f"{self.uid}: start")
        cfg = dict(self.cfg)
        cfg["stop_event"] = self.stop_event
        cfg["on_match"]   = self._on_match
        cfg["on_join"]    = self._on_join
        cfg["on_cmd103"]  = self._on_cmd103
        cfg["on_idle"]    = self._on_idle
        cfg["on_like"]    = self._on_like
        cfg["on_follow"]  = self._on_follow
        try:
            await mm_main_loop(self.uid, self.password, cfg)
            self.status = "done"
        except asyncio.CancelledError:
            self.status = "cancelled"; raise
        except Exception as e:
            self.status = f"error: {e!r}"
            self.log(f"{self.uid}: error {e!r}")
        finally:
            if self.status == "running": self.status = "done"
            self.log(
                f"{self.uid}: {self.status} "
                f"(spawned={self.spawned}, joined={self.joined}, "
                f"completed={self.completed}, cmd103={self.cmd103_closes}, "
                f"idle={self.idle_closes}, likes={self.likes_ok}/{self.likes_sent}, "
                f"follows={self.follows_ok}/{self.follows_sent})"
            )

    def stop(self):
        if self.stop_event is not None:
            try: self.stop_event.set()
            except Exception: pass
        if self.task is not None and not self.task.done():
            try: self.task.cancel()
            except Exception: pass


# ═════════ BotManager ═════════
class BotManager:
    def __init__(self):
        self.runners = {}
        self.tasks   = []
        self.map_code = ""
        self.target   = 1000
        self.follow_target_uid = 0
        self.total_spawned = 0
        self.total_joined  = 0
        self.total_completed = 0
        self.total_cmd103  = 0
        self.total_idle    = 0
        self.total_likes_sent = 0
        self.total_likes_ok   = 0
        self.total_follows_sent = 0
        self.total_follows_ok   = 0
        self.running = False
        self.logs    = []
        self.lock    = threading.Lock()
        self.started_by = None

    def log(self, msg):
        ts   = time.strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        with self.lock:
            self.logs.append(line)
            if len(self.logs) > 1000:
                self.logs = self.logs[-1000:]
        print(line, flush=True)

    def _on_match(self, uid):
        with self.lock: self.total_spawned += 1

    def _on_join(self, uid):
        with self.lock: self.total_joined += 1

    def _on_cmd103(self, uid):
        with self.lock:
            self.total_cmd103  += 1
            self.total_completed += 1
            total = self.total_completed
            target = self.target
            running = self.running
            should_save = (total % 5 == 0) or (total >= target)
            should_stop = (total >= target) and running
        self.log(f"✅ CMD 103 — match finished on {uid} (completed={total})")
        if should_save:
            try: st = load_state(); st["total_completed"] = total; save_state(st)
            except Exception: pass
        if should_stop:
            self.log(f"🎯 target {target} reached — stopping all accounts")
            with self.lock:
                self.running = False
                runners = list(self.runners.values())
            for r in runners: r.stop()

    def _on_idle(self, uid):
        with self.lock: self.total_idle += 1; n = self.total_idle
        self.log(f"⚠️  idle watchdog closed session on {uid} (total={n})")

    def _on_like(self, uid, status):
        with self.lock:
            self.total_likes_sent += 1
            if status == 200: self.total_likes_ok += 1
            ok = self.total_likes_ok; sent = self.total_likes_sent
        tag = "HTTP 200 ✅" if status == 200 else f"HTTP {status}"
        self.log(f"👍 LIKE sent ({uid}) · {tag} · total={ok}/{sent}")

    def _on_follow(self, uid, status):
        with self.lock:
            self.total_follows_sent += 1
            if status == 200: self.total_follows_ok += 1
            ok = self.total_follows_ok; sent = self.total_follows_sent
        tag = "HTTP 200 ✅" if status == 200 else f"HTTP {status}"
        self.log(f"➕ FOLLOW sent ({uid}) · {tag} · total={ok}/{sent}")

    def status(self):
        with self.lock:
            accounts = [{
                "uid": r.uid,
                "status": r.status,
                "spawned": r.spawned,
                "joined":  r.joined,
                "completed": r.completed,
                "cmd103_closes": r.cmd103_closes,
                "idle_closes":   r.idle_closes,
                "likes_sent":    r.likes_sent,
                "likes_ok":      r.likes_ok,
                "follows_sent":  r.follows_sent,
                "follows_ok":    r.follows_ok,
            } for r in self.runners.values()]
            return {
                "running": self.running,
                "map_code": self.map_code,
                "target": self.target,
                "follow_target_uid": self.follow_target_uid,
                "started_by": self.started_by,
                "total_spawned":   self.total_spawned,
                "total_joined":    self.total_joined,
                "total_completed": self.total_completed,
                "total_cmd103":    self.total_cmd103,
                "total_idle":      self.total_idle,
                "total_likes_sent": self.total_likes_sent,
                "total_likes_ok":   self.total_likes_ok,
                "total_follows_sent": self.total_follows_sent,
                "total_follows_ok":   self.total_follows_ok,
                "accounts": accounts,
                "logs": self.logs[-300:],
            }

    def start(self, map_code, target=1000, follow_target_uid=0, username=None):
        with self.lock:
            if self.running: return {"ok": False, "error": "Already running"}
            accounts = get_accounts_for_user(username)
            if not accounts:
                return {"ok": False,
                        "error": "No game accounts — upload a JSON file first"}
            if len(map_code) != 36:
                return {"ok": False, "error": "Map code must be 36 chars"}
            self.map_code = map_code
            self.target   = target
            self.follow_target_uid = int(follow_target_uid or 0)
            self.running  = True
            self.runners  = {}
            self.tasks    = []
            self.started_by = username
            self.total_spawned = 0
            self.total_joined  = 0
            self.total_completed = 0
            self.total_cmd103  = 0
            self.total_idle    = 0
            self.total_likes_sent = 0
            self.total_likes_ok   = 0
            self.total_follows_sent = 0
            self.total_follows_ok   = 0

        loop = get_loop()
        asyncio.run_coroutine_threadsafe(
            self._start_async(accounts, map_code, target), loop
        )
        self.log(f"START · user={username} · {len(accounts)} account(s) · "
                 f"target={target} · follow_uid={self.follow_target_uid or '-'}")
        return {"ok": True}

    async def _start_async(self, accounts, map_code, target):
        cfg = {
            "map_code":         map_code,
            "mode_override":    None,
            "match_override":   0,
            "num_matches":      0,       # infinite — global target handles stop
            "cycle_interval":   3.0,
            "join_wait":        8.0,
            "max_parallel":     20,
            "wait_0e00":        90.0,
            "shutdown_timeout": 5.0,
            "enable_cmd103":    True,
            "idle_timeout":     15.0,
            "target_uid":       self.follow_target_uid,
        }
        callbacks = {
            "match":  self._on_match,
            "join":   self._on_join,
            "cmd103": self._on_cmd103,
            "idle":   self._on_idle,
            "like":   self._on_like,
            "follow": self._on_follow,
        }
        for acc in accounts:
            runner = AccountRunner(acc["uid"], acc["password"], cfg, callbacks, self.log)
            self.runners[acc["uid"]] = runner
            runner.task = asyncio.create_task(runner.run())
            self.tasks.append(runner.task)

    def stop(self):
        with self.lock:
            if not self.running: return {"ok": False, "error": "Not running"}
            runners = list(self.runners.values())
            self.running = False
        loop = get_loop()
        loop.call_soon_threadsafe(lambda: [r.stop() for r in runners])
        self.log("STOP requested")
        return {"ok": True}

    def reset(self):
        with self.lock:
            if self.running: return {"ok": False, "error": "Stop first"}
            self.runners = {}
            self.tasks   = []
            for attr in ("total_spawned","total_joined","total_completed",
                         "total_cmd103","total_idle","total_likes_sent",
                         "total_likes_ok","total_follows_sent","total_follows_ok"):
                setattr(self, attr, 0)
            self.started_by = None
        save_state({})
        self.log("state reset")
        return {"ok": True}


manager = BotManager()


# ═════════ Routes ═════════
@app.route("/")
def index():
    if "user" in session: return redirect(url_for("dashboard"))
    return render_template("landing.html")


@app.route("/login", methods=["GET","POST"])
def login():
    if "user" in session: return redirect(url_for("dashboard"))
    if request.method == "POST":
        u = (request.form.get("username") or "").strip()
        p = request.form.get("password") or ""
        users = load_users()
        if u in users and users[u] == hash_pw(p):
            session.permanent = True
            session["user"] = u
            return redirect(url_for("dashboard"))
        return render_template("login.html", error="Invalid username or password")
    return render_template("login.html")


@app.route("/register", methods=["GET","POST"])
def register():
    if "user" in session: return redirect(url_for("dashboard"))
    if request.method == "POST":
        u = (request.form.get("username") or "").strip()
        p = request.form.get("password") or ""
        if not u or not p:
            return render_template("register.html", error="Both fields required")
        if len(u) < 3:
            return render_template("register.html", error="Username must be ≥ 3 chars")
        if len(p) < 6:
            return render_template("register.html", error="Password must be ≥ 6 chars")
        users = load_users()
        if u in users:
            return render_template("register.html", error="Username taken")
        users[u] = hash_pw(p); save_users(users)
        session.permanent = True
        session["user"] = u
        return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/favicon.ico")
def favicon(): return "", 204


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))


@app.route("/dashboard")
def dashboard():
    if "user" not in session: return redirect(url_for("login"))
    return render_template("dashboard.html", username=session["user"])


@app.route("/api/status")
def api_status():
    if "user" not in session:
        return jsonify({"error": "unauthorized"}), 401
    d = manager.status()
    d.pop("logs", None)          # ← keep status small; logs live on /api/logs
    return jsonify(d)
@app.route("/api/logs")
def api_logs():
    """Cursor-based log fetch.
       GET /api/logs?after=<cursor>&limit=500
       First call → omit `after` (defaults 0) → gets everything (capped by limit).
       Subsequent calls → send last returned `cursor` → gets only new lines.
       If logs were truncated while user was away, `after > total` resets to 0.
    """
    if "user" not in session:
        return jsonify({"error": "unauthorized"}), 401

    try:
        after = int(request.args.get("after", 0))
    except (TypeError, ValueError):
        after = 0
    try:
        limit = min(max(int(request.args.get("limit", 500)), 1), 2000)
    except (TypeError, ValueError):
        limit = 500

    with manager.lock:
        total = len(manager.logs)
        if after < 0 or after > total:
            after = 0                          # buffer was trimmed → restart
        chunk = manager.logs[after:]
        if len(chunk) > limit:
            chunk = chunk[-limit:]

    return jsonify({
        "ok":     True,
        "total":  total,
        "cursor": total,        # client passes this back as `after`
        "logs":   chunk,
    })

@app.route("/api/start", methods=["POST"])
def api_start():
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    map_code = re.sub(r"(?i)^#?FREEFIRE", "", (data.get("map_code") or "").strip()).split("/")[0].strip()
    try: target = int(data.get("target", 1000))
    except Exception: target = 1000
    try: follow_uid = int(data.get("follow_target_uid", 0) or 0)
    except Exception: follow_uid = 0
    return jsonify(manager.start(map_code, target, follow_uid, username=session["user"]))


@app.route("/api/stop", methods=["POST"])
def api_stop():
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    return jsonify(manager.stop())


@app.route("/api/reset", methods=["POST"])
def api_reset():
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    return jsonify(manager.reset())


# ═════════ Account management ═════════
def _mask(p):
    p = str(p)
    return "***" if len(p) <= 2 else "***" + p[-2:]


@app.route("/api/accounts", methods=["GET"])
def api_accounts_list():
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    own = load_user_accounts_all().get(session["user"], [])
    norm = []
    for a in own:
        ext = _extract_uid_pw(a)
        if ext: norm.append({"uid": ext[0], "password": _mask(ext[1])})
    return jsonify({"ok": True, "accounts": norm, "using_shared": len(norm) == 0})


@app.route("/api/accounts", methods=["POST"])
def api_accounts_add():
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    uid = str(data.get("uid","")).strip()
    pw  = str(data.get("password","")).strip()
    if not uid or not pw: return jsonify({"ok": False, "error": "uid and password required"})
    uname = session["user"]
    all_accs = load_user_accounts_all()
    own = [a for a in all_accs.get(uname, [])
           if _extract_uid_pw(a) and _extract_uid_pw(a)[0] != uid]
    own.append({"uid": uid, "password": pw})
    all_accs[uname] = own; save_user_accounts_all(all_accs)
    return jsonify({"ok": True, "count": len(own)})


@app.route("/api/accounts/<path:uid>", methods=["DELETE"])
def api_accounts_delete(uid):
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    uname = session["user"]
    all_accs = load_user_accounts_all()
    own = [a for a in all_accs.get(uname, [])
           if not (_extract_uid_pw(a) and _extract_uid_pw(a)[0] == uid)]
    all_accs[uname] = own; save_user_accounts_all(all_accs)
    return jsonify({"ok": True, "count": len(own)})


@app.route("/api/accounts/import", methods=["POST"])
def api_accounts_import():
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    text = str(data.get("text",""))
    uname = session["user"]
    all_accs = load_user_accounts_all()
    own = list(all_accs.get(uname, []))
    existing = set()
    for a in own:
        ext = _extract_uid_pw(a)
        if ext: existing.add(ext[0])
    added = 0
    for line in text.splitlines():
        ext = _extract_uid_pw(line.strip())
        if ext and ext[0] not in existing:
            own.append({"uid": ext[0], "password": ext[1]})
            existing.add(ext[0]); added += 1
    all_accs[uname] = own; save_user_accounts_all(all_accs)
    return jsonify({"ok": True, "added": added, "total": len(own)})


@app.route("/api/accounts/upload", methods=["POST"])
def api_accounts_upload():
    """Upload a JSON / JSONL / text file of game accounts."""
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "no file uploaded"})
    f = request.files["file"]
    try: raw = f.read().decode("utf-8", errors="replace")
    except Exception as e: return jsonify({"ok": False, "error": f"read failed: {e}"})

    accounts = []
    seen = set()
    def add(u,p):
        u,p = str(u).strip(), str(p).strip()
        if u and p and u not in seen: seen.add(u); accounts.append({"uid":u,"password":p})
    def walk(item, depth=0):
        if depth > 8: return
        if isinstance(item, str):
            ext = _extract_uid_pw(item)
            if ext: add(*ext)
            return
        if isinstance(item, dict):
            ext = _extract_uid_pw(item)
            if ext: add(*ext); return
            str_vals = [(k,v) for k,v in item.items() if isinstance(v,str)]
            if str_vals and len(str_vals) == len(item):
                for k,v in str_vals:
                    if k.strip() and v.strip(): add(k.strip(), v.strip())
                return
            for v in item.values():
                if isinstance(v,(list,dict)): walk(v, depth+1)
            return
        if isinstance(item, list):
            for sub in item: walk(sub, depth+1)

    try: walk(json.loads(raw))
    except json.JSONDecodeError:
        for line in raw.splitlines():
            line = line.strip()
            if not line: continue
            try: walk(json.loads(line))
            except json.JSONDecodeError: walk(line)

    if not accounts:
        return jsonify({"ok": False, "error": "no accounts found in file"})

    uname = session["user"]
    all_accs = load_user_accounts_all()
    own = list(all_accs.get(uname, []))
    existing = set()
    for a in own:
        ext = _extract_uid_pw(a)
        if ext: existing.add(ext[0])
    added = 0
    for a in accounts:
        if a["uid"] not in existing:
            own.append(a); existing.add(a["uid"]); added += 1
    all_accs[uname] = own; save_user_accounts_all(all_accs)
    return jsonify({"ok": True, "added": added, "total": len(own), "parsed": len(accounts)})


@app.route("/api/accounts/all", methods=["DELETE"])
def api_accounts_clear():
    if "user" not in session: return jsonify({"error": "unauthorized"}), 401
    all_accs = load_user_accounts_all()
    all_accs[session["user"]] = []
    save_user_accounts_all(all_accs)
    return jsonify({"ok": True})


_ensure_default_admin()

if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5090")), threaded=True)
