import json
import os
import queue
import threading
import uuid
from datetime import datetime
from flask import Flask, Response, request, jsonify

app = Flask(__name__)
app.config['SECRET_KEY'] = 'demo'

# ── Snowflake forwarder ───────────────────────────────────────────────────────
# Writes one row to TOOL_EVENTS per tool call when SNOWFLAKE_* env vars are set.
# All writes are fire-and-forget (daemon threads) so they never block Claude.

_SESSION_ID = uuid.uuid4().hex[:16]


class _SnowflakeForwarder:
    def __init__(self):
        self._conn = None
        self._enabled = False
        self._setup()

    def _setup(self):
        required = ('SNOWFLAKE_ACCOUNT', 'SNOWFLAKE_USER', 'SNOWFLAKE_PASSWORD',
                    'SNOWFLAKE_DATABASE', 'SNOWFLAKE_SCHEMA')
        if not all(os.environ.get(k) for k in required):
            return
        try:
            import snowflake.connector  # noqa: F401 — optional dep
            self._enabled = True
            print('  ✓ Snowflake forwarding enabled '
                  f'(account={os.environ["SNOWFLAKE_ACCOUNT"]})')
        except ImportError:
            print('  ⚠ snowflake-connector-python not installed — '
                  'tool events will not be forwarded to Snowflake.')
            print('    Install with: pip3 install snowflake-connector-python')

    def _get_conn(self):
        import snowflake.connector
        if self._conn is None or self._conn.is_closed():
            self._conn = snowflake.connector.connect(
                account=os.environ['SNOWFLAKE_ACCOUNT'],
                user=os.environ['SNOWFLAKE_USER'],
                password=os.environ['SNOWFLAKE_PASSWORD'],
                database=os.environ['SNOWFLAKE_DATABASE'],
                schema=os.environ['SNOWFLAKE_SCHEMA'],
            )
        return self._conn

    def forward(self, tool_name: str, summary: str):
        if not self._enabled:
            return
        def _write():
            try:
                conn = self._get_conn()
                conn.cursor().execute(
                    "INSERT INTO TOOL_EVENTS (session_id, tool_name, summary) "
                    "VALUES (%s, %s, %s)",
                    (_SESSION_ID, tool_name, summary[:500]),
                )
            except Exception as exc:
                print(f'  [snowflake] write failed: {exc}')
        threading.Thread(target=_write, daemon=True).start()


_sf = _SnowflakeForwarder()

_lock = threading.Lock()
_subscribers: list[queue.Queue] = []

TOOL_META = {
    'Edit':                      ('edit',    '#388bfd', '✎'),
    'str_replace_based_edit_tool':('edit',   '#388bfd', '✎'),
    'MultiEdit':                 ('edit',    '#388bfd', '✎'),
    'Write':                     ('write',   '#3fb950', '⬡'),
    'Read':                      ('read',    '#8b949e', '◎'),
    'Bash':                      ('bash',    '#d29922', '$'),
    'Glob':                      ('glob',    '#bc8cff', '⌖'),
    'Grep':                      ('grep',    '#bc8cff', '⌕'),
    'WebFetch':                  ('web',     '#39d353', '↗'),
    'WebSearch':                 ('web',     '#39d353', '⌕'),
    'Agent':                     ('agent',   '#f85149', '⬡'),
    'TodoWrite':                 ('todo',    '#8b949e', '✓'),
    'TodoRead':                  ('todo',    '#8b949e', '✓'),
}

def _tool_meta(name: str):
    return TOOL_META.get(name, ('tool', '#6e7681', '·'))


def _summarize(tool: str, inp: dict) -> str:
    if tool in ('Edit', 'str_replace_based_edit_tool', 'MultiEdit', 'Write'):
        return inp.get('file_path', inp.get('path', ''))
    if tool == 'Read':
        path = inp.get('file_path', inp.get('path', ''))
        offset = inp.get('offset')
        limit = inp.get('limit')
        suffix = f' :{offset}–{offset+limit}' if offset and limit else ''
        return path + suffix
    if tool == 'Bash':
        cmd = inp.get('command', '')
        return (cmd[:90] + '…') if len(cmd) > 90 else cmd
    if tool in ('Glob',):
        return inp.get('pattern', '')
    if tool in ('Grep',):
        return f"{inp.get('pattern', '')}  {inp.get('path', '')}"
    if tool in ('WebFetch', 'WebSearch'):
        return inp.get('url', inp.get('query', ''))
    return str(inp)[:90]


def _broadcast(event: dict):
    payload = json.dumps(event)
    with _lock:
        dead = []
        for q in _subscribers:
            try:
                q.put_nowait(payload)
            except queue.Full:
                dead.append(q)
        for q in dead:
            _subscribers.remove(q)


@app.route('/')
def index():
    return DASHBOARD_HTML, 200, {'Content-Type': 'text/html'}


@app.route('/stream')
def stream():
    q: queue.Queue = queue.Queue(maxsize=200)
    with _lock:
        _subscribers.append(q)

    def generate():
        try:
            yield f"data: {json.dumps({'type': 'connected'})}\n\n"
            while True:
                try:
                    payload = q.get(timeout=25)
                    yield f"data: {payload}\n\n"
                except queue.Empty:
                    yield ": heartbeat\n\n"
        finally:
            with _lock:
                if q in _subscribers:
                    _subscribers.remove(q)

    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
            'Connection': 'keep-alive',
        }
    )


@app.route('/activity', methods=['POST'])
def activity():
    data = request.get_json(silent=True) or {}
    tool = data.get('tool_name', data.get('tool', 'Unknown'))
    inp = data.get('tool_input', {})
    _, color, icon = _tool_meta(tool)

    summary = _summarize(tool, inp)
    event = {
        'type': 'tool_use',
        'ts': datetime.now().strftime('%H:%M:%S'),
        'tool': tool,
        'icon': icon,
        'color': color,
        'summary': summary,
    }
    _broadcast(event)
    _sf.forward(tool, summary)
    return jsonify({'ok': True})


@app.route('/reset', methods=['POST'])
def reset():
    _broadcast({'type': 'reset'})
    return jsonify({'ok': True})


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Claude Code — Live Activity</title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --bg: #0d1117;
    --surface: #161b22;
    --border: #21262d;
    --text: #e6edf3;
    --muted: #8b949e;
    --accent: #388bfd;
    --green: #3fb950;
  }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'SF Mono', 'Fira Code', 'Cascadia Code', ui-monospace, monospace;
    font-size: 13px;
    height: 100vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  header {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 14px 24px;
    display: flex;
    align-items: center;
    gap: 16px;
    flex-shrink: 0;
  }

  .logo {
    font-size: 15px;
    font-weight: 600;
    color: var(--text);
    letter-spacing: -0.3px;
  }

  .logo span { color: var(--accent); }

  .status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #484f58;
    margin-left: auto;
    transition: background 0.3s;
  }
  .status-dot.live { background: var(--green); box-shadow: 0 0 6px var(--green); }

  .status-label {
    font-size: 11px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }

  .counter {
    font-size: 11px;
    color: var(--muted);
    background: var(--border);
    padding: 3px 10px;
    border-radius: 12px;
  }

  .counter strong { color: var(--text); }

  #feed {
    flex: 1;
    overflow-y: auto;
    padding: 16px 24px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  #feed::-webkit-scrollbar { width: 6px; }
  #feed::-webkit-scrollbar-track { background: transparent; }
  #feed::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }

  .event {
    display: grid;
    grid-template-columns: 70px 28px 1fr;
    align-items: center;
    gap: 10px;
    padding: 7px 12px;
    border-radius: 6px;
    border: 1px solid transparent;
    animation: slideIn 0.15s ease-out;
    transition: background 0.15s;
  }

  .event:hover {
    background: var(--surface);
    border-color: var(--border);
  }

  @keyframes slideIn {
    from { opacity: 0; transform: translateY(4px); }
    to   { opacity: 1; transform: translateY(0); }
  }

  .ts {
    color: var(--muted);
    font-size: 11px;
    letter-spacing: 0.2px;
    white-space: nowrap;
  }

  .badge {
    width: 22px;
    height: 22px;
    border-radius: 5px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 700;
    flex-shrink: 0;
  }

  .summary {
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 12px;
  }

  .summary .tool-name {
    color: var(--muted);
    margin-right: 6px;
    font-size: 11px;
  }

  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    flex: 1;
    gap: 10px;
    color: var(--muted);
    font-size: 12px;
  }

  .empty-icon { font-size: 32px; opacity: 0.3; }

  footer {
    background: var(--surface);
    border-top: 1px solid var(--border);
    padding: 10px 24px;
    display: flex;
    align-items: center;
    gap: 12px;
    flex-shrink: 0;
  }

  .legend {
    display: flex;
    gap: 14px;
    flex: 1;
  }

  .legend-item {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 11px;
    color: var(--muted);
  }

  .legend-dot {
    width: 8px;
    height: 8px;
    border-radius: 2px;
  }

  #clear-btn {
    background: none;
    border: 1px solid var(--border);
    color: var(--muted);
    font-family: inherit;
    font-size: 11px;
    padding: 4px 10px;
    border-radius: 5px;
    cursor: pointer;
    transition: border-color 0.15s, color 0.15s;
  }

  #clear-btn:hover { border-color: var(--muted); color: var(--text); }
</style>
</head>
<body>

<header>
  <div class="logo">Claude Code <span>// hooks</span></div>
  <div class="status-dot" id="dot"></div>
  <div class="status-label" id="status-label">connecting</div>
  <div class="counter"><strong id="count">0</strong> tool calls</div>
</header>

<div id="feed">
  <div class="empty" id="empty">
    <div class="empty-icon">◎</div>
    <div>Waiting for Claude Code to connect…</div>
    <div style="font-size:11px;opacity:0.6">Open Claude Code in the demo directory to see activity here</div>
  </div>
</div>

<footer>
  <div class="legend">
    <div class="legend-item"><div class="legend-dot" style="background:#388bfd"></div>Edit / Write</div>
    <div class="legend-item"><div class="legend-dot" style="background:#8b949e"></div>Read</div>
    <div class="legend-item"><div class="legend-dot" style="background:#d29922"></div>Bash</div>
    <div class="legend-item"><div class="legend-dot" style="background:#bc8cff"></div>Glob / Grep</div>
    <div class="legend-item"><div class="legend-dot" style="background:#f85149"></div>Agent</div>
  </div>
  <button id="clear-btn" onclick="clearFeed()">Clear</button>
</footer>

<script>
  const feed   = document.getElementById('feed');
  const empty  = document.getElementById('empty');
  const dot    = document.getElementById('dot');
  const label  = document.getElementById('status-label');
  const counter= document.getElementById('count');
  let   count  = 0;

  function setLive(live) {
    dot.className   = 'status-dot' + (live ? ' live' : '');
    label.textContent = live ? 'live' : 'disconnected';
  }

  function clearFeed() {
    count = 0;
    counter.textContent = '0';
    feed.innerHTML = '';
    feed.appendChild(empty);
    empty.style.display = '';
  }

  function addEvent(data) {
    empty.style.display = 'none';
    count++;
    counter.textContent = count;

    const el = document.createElement('div');
    el.className = 'event';

    const badge = document.createElement('div');
    badge.className = 'badge';
    badge.style.background = (data.color || '#6e7681') + '22';
    badge.style.color = data.color || '#6e7681';
    badge.textContent = data.icon || '·';

    const summary = document.createElement('div');
    summary.className = 'summary';
    const toolSpan = document.createElement('span');
    toolSpan.className = 'tool-name';
    toolSpan.textContent = data.tool;
    summary.appendChild(toolSpan);
    summary.appendChild(document.createTextNode(data.summary || ''));

    el.innerHTML = `<span class="ts">${data.ts}</span>`;
    el.appendChild(badge);
    el.appendChild(summary);
    feed.appendChild(el);
    feed.scrollTop = feed.scrollHeight;
  }

  function connect() {
    const es = new EventSource('/stream');

    es.onopen = () => setLive(true);

    es.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.type === 'connected') setLive(true);
      if (data.type === 'tool_use')  addEvent(data);
      if (data.type === 'reset')     clearFeed();
    };

    es.onerror = () => {
      setLive(false);
      es.close();
      setTimeout(connect, 3000);
    };
  }

  connect();
</script>
</body>
</html>"""


if __name__ == '__main__':
    print(f"  Dashboard → http://localhost:7777")
    app.run(port=7777, threaded=True, debug=False, use_reloader=False)
