#!/bin/bash
set -e

echo ""
echo "  Claude Code Hooks Demo"
echo "  ──────────────────────"
echo ""

echo "  Installing dependencies..."
pip3 install -r requirements.txt -q
echo "  ✓ Dependencies ready"
echo ""

echo "  Starting activity dashboard..."
python3 server/dashboard_server.py &
SERVER_PID=$!
sleep 0.5
echo "  ✓ Dashboard live at http://localhost:7777"
echo ""
echo "  Next steps:"
echo "    1. Open http://localhost:7777 in your browser"
echo "    2. Open Claude Code: claude"
echo "    3. Follow the prompts in README.md"
echo ""
echo "  Press Ctrl+C to stop."
echo ""

trap "kill $SERVER_PID 2>/dev/null; echo ''; echo '  Server stopped.'; echo ''" EXIT
wait $SERVER_PID
