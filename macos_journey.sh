#!/usr/bin/env bash
set -e

# Export a clean HOME so the journey runs completely isolated
export HOME=$(mktemp -d)
export VIDURAI_HOME="$HOME/.vidurai"
export VIDURAI_PIPE_PATH="$VIDURAI_HOME/vidurai.sock"
echo "Isolated HOME for macOS Journey: $HOME"

# Kill any existing daemons on the machine to free up ports
pkill -f vidurai || true
sleep 1

# 1. Install wheel into clean env
echo "1. Installing wheel into clean env..."
python3.12 -m venv $HOME/.venv
source $HOME/.venv/bin/activate
pip install /Users/chandan/Developer/vidurai/dist/vidurai-*.whl

# 2. Start the daemon (from installed package)
echo "2. Starting daemon..."
vidurai start
sleep 4 # Wait for daemon to fully initialize database and socket

# 3. Create real temporary Git project
echo "3. Opening real project..."
PROJECT_DIR=$HOME/test-project
mkdir -p $PROJECT_DIR
cd $PROJECT_DIR
git init
git commit --allow-empty -m "Initial commit"

# 4. Generate Class 1 event via real VS Code Extension Test (no mocks!)
echo "4. Generating Class 1 event via real VS Code Extension Host..."

# Extract VSIX to test the actual package
unzip -q /Users/chandan/Developer/vidurai/vidurai-vscode-extension/*.vsix -d $HOME/vsix-extracted

# Get pairing code
export VIDURAI_PAIRING_CODE=$(cat $VIDURAI_HOME/pairing.json | grep -o '"code": "[^"]*' | cut -d'"' -f4)
echo "Pairing code from daemon: $VIDURAI_PAIRING_CODE"

# Run the extension test which does pairing and sends the event
cd /Users/chandan/Developer/vidurai/vidurai-vscode-extension
export EXTENSION_DIR="$HOME/vsix-extracted/extension"
export TEST_PROJECT_DIR="$PROJECT_DIR"
npm run test

# 5. Verify receipt, Project UUID, etc.
echo "5. Verifying database receipt..."
vidurai diagnose
python -c "
import sqlite3
import os
db = os.path.join(os.environ['VIDURAI_HOME'], 'memory.db')
conn = sqlite3.connect(db)
print('Projects:', conn.execute('SELECT * FROM projects').fetchall())
"

# 6. Register and authorise MCP client
echo "6. Registering MCP Client..."
export MCP_CLIENT_TOKEN=$(vidurai mcp-grant vscode-client admin | grep "Generated new credential" | awk '{print $NF}')
echo "Granted token: $MCP_CLIENT_TOKEN"

# 7. Request capsule preview (using CLI)
echo "7. Capsule Preview..."
vidurai capsule list-pending || true

# Pin a memory (Administration action)
echo "8. Administration Action..."
vidurai pin 1 || true

# 9. Revoke client
echo "9. Revoking MCP client..."
vidurai mcp-revoke vscode-client

# 10. Restart Daemon to prove persistence
echo "10. Restarting Daemon..."
vidurai stop || true
sleep 1
vidurai start
sleep 2

# Verify persistence
echo "11. Verifying persistence..."
vidurai diagnose
python -c "
import sqlite3
import os
db = os.path.join(os.environ['VIDURAI_HOME'], 'memory.db')
conn = sqlite3.connect(db)
print('Projects after restart:', conn.execute('SELECT * FROM projects').fetchall())
"

# Upgrade installation
echo "12. Upgrading installation..."
pip install --upgrade /Users/chandan/Developer/vidurai/dist/vidurai-*.whl

vidurai stop || true

echo "13. Uninstalling Python package..."
pip uninstall -y vidurai

echo "MAC OS JOURNEY COMPLETE."
