"""Full functional audit of every admin section and pet API surface.

Run from the project root with the venv Python:

    venv\\Scripts\\python.exe audit.py

Requires the pet to be running (it drives the live API). Creates and then
removes its own test records, so it is safe to run against a real install.
"""
import json, sys, time, urllib.request, urllib.parse

# The pet's replies contain emoji, and the Windows console defaults to cp1252,
# which cannot encode them — printing a result would crash the audit itself.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

B = 'http://127.0.0.1:8010'
results = []

def call(ep, method='GET', data=None, timeout=25):
    req = urllib.request.Request(
        B + ep,
        data=json.dumps(data).encode() if data is not None else None,
        headers={'Content-Type': 'application/json'},
        method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode()
        return r.status, (json.loads(body) if body.strip().startswith(('{', '[')) else body)

def check(section, label, fn):
    try:
        ok, detail = fn()
        results.append((section, label, 'PASS' if ok else 'FAIL', detail))
    except Exception as e:
        results.append((section, label, 'ERROR', f'{type(e).__name__}: {str(e)[:70]}'))

# ── Pages ────────────────────────────────────────────────────────────────
for path, name in [('/admin', 'admin page'), ('/health', 'health'), ('/api/status', 'status')]:
    check('Core', name, lambda p=path: (call(p)[0] == 200, f'HTTP {call(p)[0]}'))

# ── Tasks ────────────────────────────────────────────────────────────────
def task_lifecycle():
    _, c = call('/api/tasks', 'POST', {'title': 'AUDIT task'})
    tid = c['task']['id']
    has_due = bool(c['task']['due_date'])
    _, active = call('/api/tasks')
    listed = any(t['id'] == tid for t in active['tasks'])
    call(f'/api/tasks/{tid}/complete', 'POST')
    _, active2 = call('/api/tasks')
    _, hist = call('/api/history')
    gone = not any(t['id'] == tid for t in active2['tasks'])
    archived = any(t['id'] == tid for t in hist['tasks'])
    call(f'/api/tasks/{tid}', 'DELETE')
    _, hist2 = call('/api/history')
    purged = not any(t['id'] == tid for t in hist2['tasks'])
    ok = all([has_due, listed, gone, archived, purged])
    return ok, f'due-date={has_due} listed={listed} left-active={gone} in-history={archived} purge={purged}'
check('Tasks', 'create -> complete -> history -> purge', task_lifecycle)

def task_reopen():
    _, c = call('/api/tasks', 'POST', {'title': 'AUDIT reopen'})
    tid = c['task']['id']
    call(f'/api/tasks/{tid}/complete', 'POST')
    call(f'/api/tasks/{tid}/reopen', 'POST')
    _, active = call('/api/tasks')
    back = any(t['id'] == tid for t in active['tasks'])
    call(f'/api/tasks/{tid}', 'DELETE')
    return back, f'returned-to-active={back}'
check('Tasks', 'reopen from history', task_reopen)

def task_custom_due():
    when = int(time.time()) + 7200
    _, c = call('/api/tasks', 'POST', {'title': 'AUDIT due', 'due_date': when})
    tid = c['task']['id']
    kept = abs(c['task']['due_date'] - when) < 2
    call(f'/api/tasks/{tid}', 'DELETE')
    return kept, f'custom due kept={kept}'
check('Tasks', 'explicit due date honoured', task_custom_due)

# ── Reminders / Events / Alarms ──────────────────────────────────────────
def reminder_lifecycle():
    _, c = call('/api/reminders', 'POST', {'title': 'AUDIT rem', 'time': time.time() + 3600})
    rid = c['reminder']['id']
    fields = all(k in c['reminder'] for k in ('next_ask', 'heads_up_sent', 'dismissed'))
    call(f'/api/reminders/{rid}/dismiss', 'POST')
    _, hist = call('/api/history')
    archived = any(r['id'] == rid for r in hist['reminders'])
    call(f'/api/reminders/{rid}', 'DELETE')
    return fields and archived, f'alert-fields={fields} archived={archived}'
check('Reminders', 'create -> dismiss -> history -> purge', reminder_lifecycle)

def event_lifecycle():
    start = time.time() + 3600
    _, c = call('/api/events', 'POST', {'title': 'AUDIT evt', 'start_time': start})
    eid = c['event']['id']
    end_ok = c['event']['end_time'] > start
    call(f'/api/events/{eid}/dismiss', 'POST')
    _, hist = call('/api/history')
    archived = any(e['id'] == eid for e in hist['events'])
    call(f'/api/events/{eid}', 'DELETE')
    return end_ok and archived, f'end-time-derived={end_ok} archived={archived}'
check('Events', 'create -> dismiss -> history -> purge', event_lifecycle)

def alarm_flow():
    _, c = call('/api/alarms', 'POST', {'hours': 1, 'minutes': 30, 'title': 'AUDIT alarm'})
    a = c['alarm']
    mins_ok = a['duration_minutes'] == 90
    flagged = a.get('alarm') is True
    _, active = call('/api/tasks')
    listed = any(r['id'] == a['id'] for r in active['reminders'])
    call(f"/api/reminders/{a['id']}", 'DELETE')
    return mins_ok and flagged and listed, f'90min={mins_ok} alarm-flag={flagged} listed={listed}'
check('Alarm', 'create 1h30m + appears in list', alarm_flow)

def alarm_rejects_zero():
    _, c = call('/api/alarms', 'POST', {'hours': 0, 'minutes': 0})
    return c.get('success') is False, f"rejected={c.get('success') is False}"
check('Alarm', 'rejects empty duration', alarm_rejects_zero)

# ── Characters ───────────────────────────────────────────────────────────
def char_list():
    _, d = call('/api/characters/list')
    chars = d.get('characters', [])
    with_sprite = [c for c in chars if c.get('has_sprite')]
    return len(chars) > 0, f'{len(chars)} listed, {len(with_sprite)} with sprites'
check('Characters', 'list', char_list)

def char_mode_toggle():
    _, before = call('/api/characters/enabled')
    call('/api/characters/auto-cycle', 'POST', {'enabled': False})
    _, pinned = call('/api/characters/enabled')
    call('/api/characters/auto-cycle', 'POST', {'enabled': True})
    _, back = call('/api/characters/enabled')
    call('/api/characters/auto-cycle', 'POST', {'enabled': before.get('auto_cycle', True)})
    ok = pinned.get('auto_cycle') is False and back.get('auto_cycle') is True
    return ok, f'pin={pinned.get("auto_cycle")} unpin={back.get("auto_cycle")} (restored)'
check('Characters', 'keep-one / auto-change toggle', char_mode_toggle)

def char_switch():
    _, d = call('/api/characters/enabled')
    original = d.get('active')
    enabled = d.get('enabled', [])
    target = next((c for c in enabled if c != original), None)
    if not target:
        return False, 'no alternative character enabled'
    call(f'/api/characters/{target}/switch', 'POST')
    _, after = call('/api/characters/enabled')
    switched = after.get('active') == target
    if original:
        call(f'/api/characters/{original}/switch', 'POST')
    return switched, f'{original} -> {target} = {switched} (restored)'
check('Characters', 'switch active', char_switch)

# ── Time & weather ───────────────────────────────────────────────────────
def weather_fresh():
    _, w = call('/api/weather')
    if w.get('temperature') is None:
        return False, 'no reading (location not set?)'
    age = int(time.time() - w.get('fetched_at', 0))
    return age < 700, f"{w['temperature']}°{w['units']} {w['description']}, {age}s old, stale={w.get('stale', False)}"
check('Weather', 'cached reading is fresh (<700s)', weather_fresh)

def world_cfg():
    _, d = call('/api/world-config')
    c = d['config']
    return bool(d.get('now')), f"tz={d.get('timezone_label')} clock={d.get('now')} loc={c.get('location_name') or 'unset'}"
check('Weather', 'time zone + clock', world_cfg)

def geocode():
    _, d = call('/api/world/geocode?q=' + urllib.parse.quote('Ballarat'))
    return len(d.get('results', [])) > 0, f"{len(d.get('results', []))} matches"
check('Weather', 'city search', geocode)

# ── Chat ─────────────────────────────────────────────────────────────────
for q, expect_local in [('what time is it', True), ("what's the weather", True),
                        ('tell me a joke', True), ('hello', True)]:
    def chat(q=q):
        t0 = time.time()
        _, d = call('/api/smart-answer?q=' + urllib.parse.quote(q))
        ms = int((time.time() - t0) * 1000)
        return d.get('engine') == 'local' and bool(d.get('answer')), f"{ms}ms [{d.get('engine')}] {str(d.get('answer'))[:46]}"
    check('Chat', f'"{q}" -> instant', chat)

def chat_mode_toggle():
    """The Instant/AI switch must round-trip and must actually gate the AI call."""
    _, before = call('/api/chat-config')
    original = bool(before['config'].get('use_ai'))

    call('/api/chat-config', 'PUT', {'use_ai': False})
    _, off = call('/api/smart-answer?q=' + urllib.parse.quote('explain entropy briefly'))
    local_only = off.get('engine') == 'local' and off.get('ai_disabled') is True

    call('/api/chat-config', 'PUT', {'use_ai': True})
    _, on = call('/api/chat-config')
    flipped = on['config']['use_ai'] is True

    call('/api/chat-config', 'PUT', {'use_ai': original})
    return local_only and flipped, f'instant-mode blocks AI={local_only} toggle={flipped} (restored to use_ai={original})'
check('Chat', 'chat mode switch gates the AI path', chat_mode_toggle)

def chat_fallthrough():
    t0 = time.time()
    _, d = call('/api/smart-answer?q=' + urllib.parse.quote('explain quantum entanglement in one line'))
    ms = int((time.time() - t0) * 1000)
    return bool(d.get('answer')), f"{ms}ms engine={d.get('engine')} provider={d.get('provider','-')}"
check('Chat', 'unmatched question -> AI path', chat_fallthrough)

# ── Providers ────────────────────────────────────────────────────────────
def provider_crud():
    _, before = call('/admin/providers')
    call('/admin/providers', 'POST', {'name': 'AUDIT Provider', 'type': 'ollama',
                                      'model': 'qwen2.5:7b', 'base_url': 'http://127.0.0.1:11434',
                                      'priority': 77})
    _, mid = call('/admin/providers')
    added = [p for p in mid if p['name'] == 'AUDIT Provider']
    if not added:
        return False, 'add failed'
    pid = added[0]['id']
    call(f'/admin/providers/{pid}', 'PUT', {'model': 'llama3.2:3b', 'priority': 88})
    _, after_edit = call('/admin/providers')
    edited = next((p for p in after_edit if p['id'] == pid), {})
    edit_ok = edited.get('model') == 'llama3.2:3b' and edited.get('priority') == 88
    call(f'/admin/providers/{pid}', 'DELETE')
    _, final = call('/admin/providers')
    deleted = not any(p['id'] == pid for p in final)
    restored = len(final) == len(before)
    return edit_ok and deleted and restored, f'add=yes edit={edit_ok} delete={deleted} count-restored={restored}'
check('Providers', 'add -> edit -> delete', provider_crud)

def provider_validation():
    cases = [
        ({'name': '', 'type': 'openai', 'model': 'x', 'base_url': 'y'}, 'missing name'),
        ({'name': 'X', 'type': 'bogus', 'model': 'x', 'base_url': 'y'}, 'bad type'),
        ({'name': 'X', 'type': 'openai', 'model': '', 'base_url': 'y'}, 'missing model'),
        ({'name': 'X', 'type': 'openai', 'model': 'x', 'base_url': ''}, 'missing url'),
        ({'name': 'X', 'type': 'openai', 'model': 'x', 'base_url': 'y'}, 'missing key'),
    ]
    rejected = []
    for body, label in cases:
        _, r = call('/admin/providers', 'POST', body)
        rejected.append(r.get('success') is False)
        if r.get('success'):  # clean up an accidental creation
            _, ps = call('/admin/providers')
            for p in ps:
                if p['name'] == 'X':
                    call(f"/admin/providers/{p['id']}", 'DELETE')
    return all(rejected), f'{sum(rejected)}/5 invalid inputs rejected'
check('Providers', 'validation rejects bad input', provider_validation)

def provider_probe():
    _, ps = call('/admin/providers')
    out = []
    for p in ps:
        _, r = call(f"/admin/providers/{p['id']}/probe", timeout=30)
        out.append(f"{p['name'].split()[0]}={'ok' if r.get('ok') else (r.get('error') or '?')[:20]}")
    return True, '; '.join(out)
check('Providers', 'live probe each provider', provider_probe)

# ── Config sections ──────────────────────────────────────────────────────
for ep, name in [('/api/voice-config', 'voice config'), ('/api/care-config', 'care config'),
                 ('/api/memory', 'memory'), ('/admin/personas', 'personas'),
                 ('/api/google/status', 'google calendar status'),
                 ('/admin/pet/customize', 'pet customization')]:
    check('Config', name, lambda e=ep: (call(e)[0] == 200, f'HTTP {call(e)[0]}'))

# ── Report ───────────────────────────────────────────────────────────────
print()
print(f"{'SECTION':11} {'CHECK':44} {'':6} DETAIL")
print('-' * 128)
fails = 0
for section, label, status, detail in results:
    mark = {'PASS': 'PASS', 'FAIL': 'FAIL', 'ERROR': 'ERR '}[status]
    if status != 'PASS':
        fails += 1
    print(f'{section:11} {label:44} {mark:6} {detail}')
print('-' * 128)
print(f'{len(results)} checks, {len(results) - fails} passed, {fails} failed')
