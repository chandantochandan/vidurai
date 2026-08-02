import * as vscode from 'vscode';
import { ipcClient } from '../extension';

export class InspectorPanel {
    public static currentPanel: InspectorPanel | undefined;
    private readonly _panel: vscode.WebviewPanel;
    private _disposables: vscode.Disposable[] = [];

    private readonly _projectPath: string;
    private readonly _branch: string;

    private constructor(panel: vscode.WebviewPanel, extensionUri: vscode.Uri, projectPath: string, branch: string) {
        this._panel = panel;
        this._projectPath = projectPath;
        this._branch = branch;

        // Set the webview's initial html content
        this._update();

        // Listen for when the panel is disposed
        this._panel.onDidDispose(() => this.dispose(), null, this._disposables);

        // Handle messages from the webview
        this._panel.webview.onDidReceiveMessage(
            async (message) => {
                if (!message || typeof message.type !== 'string') return;
                
                // Validate params size to prevent oversized requests
                if (message.params && JSON.stringify(message.params).length > 8192) {
                    this._panel.webview.postMessage({ type: 'error', data: { error: 'Request too large' } });
                    return;
                }

                // Ensure params is an object
                const params = typeof message.params === 'object' && message.params !== null ? message.params : {};

                switch (message.type) {
                    case 'queryMemories':
                        // Enforce pagination bounds
                        params.limit = typeof params.limit === 'number' ? Math.min(Math.max(params.limit, 1), 100) : 50;
                        params.offset = typeof params.offset === 'number' ? Math.max(params.offset, 0) : 0;
                        
                        // Sanitize filters
                        if (params.filters) {
                            const validFilters: any = {};
                            if (typeof params.filters.category === 'string') validFilters.category = params.filters.category;
                            if (typeof params.filters.confirmation_status === 'string') validFilters.confirmation_status = params.filters.confirmation_status;
                            if (typeof params.filters.q === 'string') validFilters.q = params.filters.q.slice(0, 100);
                            params.filters = validFilters;
                        }
                        
                        const mRes = await this._sendIpc('inspector_query_memories', params);
                        this._panel.webview.postMessage({ type: 'memoriesResult', data: mRes });
                        break;
                    case 'queryCapsules':
                        const cRes = await this._sendIpc('inspector_query_capsules', params);
                        this._panel.webview.postMessage({ type: 'capsulesResult', data: cRes });
                        break;
                    case 'queryClients':
                        const clientsRes = await this._sendIpc('inspector_query_clients', params);
                        this._panel.webview.postMessage({ type: 'clientsResult', data: clientsRes });
                        break;
                    case 'updateMemory':
                        if (typeof params.memory_id !== 'number' || typeof params.status !== 'string') return;
                        const validStatuses = ['confirmed', 'rejected', 'contradictory', 'archive'];
                        if (!validStatuses.includes(params.status)) return;
                        if (typeof params.reason !== 'string') params.reason = '';
                        
                        const uRes = await this._sendIpc('inspector_update_memory', params);
                        this._panel.webview.postMessage({ type: 'updateResult', data: uRes });
                        break;
                    case 'addAnnotation':
                        if (typeof params.memory_id !== 'number' || typeof params.text !== 'string') return;
                        const aRes = await this._sendIpc('inspector_add_annotation', params);
                        this._panel.webview.postMessage({ type: 'annotationResult', data: aRes });
                        break;
                    case 'supersedeMemory':
                        if (typeof params.memory_id !== 'number' || typeof params.new_gist !== 'string') return;
                        const sRes = await this._sendIpc('inspector_supersede_memory', params);
                        this._panel.webview.postMessage({ type: 'supersedeResult', data: sRes });
                        break;
                    case 'manageClient':
                        if (typeof params.client_id !== 'string' || typeof params.action !== 'string') return;
                        const mcRes = await this._sendIpc('inspector_manage_client', params);
                        this._panel.webview.postMessage({ type: 'manageClientResult', data: mcRes });
                        break;
                    default:
                        // Unknown message type
                        break;
                }
            },
            null,
            this._disposables
        );
    }

    private async _sendIpc(method: string, params: any): Promise<any> {
        if (!ipcClient || !ipcClient.isConnected()) {
            return { error: 'Daemon not connected' };
        }
        
        // Add explicitly selected project and branch
        params.project_path = this._projectPath;
        params.branch = this._branch;

        try {
            const response = await ipcClient.send<{ method: string, params: any }, any>('request', {
                method,
                params
            });
            if (!response.ok) {
                return { error: response.error };
            }
            return response.data;
        } catch (e: any) {
            return { error: e.toString() };
        }
    }

    public static async createOrShow(extensionUri: vscode.Uri) {
        let projectPath = '';
        const workspaceFolders = vscode.workspace.workspaceFolders;
        if (!workspaceFolders || workspaceFolders.length === 0) {
            vscode.window.showErrorMessage('No active project found.');
            return;
        } else if (workspaceFolders.length === 1) {
            projectPath = workspaceFolders[0].uri.fsPath;
        } else {
            const selected = await vscode.window.showQuickPick(workspaceFolders.map(f => f.uri.fsPath), {
                placeHolder: 'Select project for Memory Inspector'
            });
            if (!selected) {
                return;
            }
            projectPath = selected;
        }

        // Detect branch
        let branch = 'main';
        try {
            const cp = require('child_process');
            branch = cp.execSync(`git -C "${projectPath}" rev-parse --abbrev-ref HEAD`).toString().trim();
        } catch (e) {
            // Fallback or not a git repo
        }
        
        // Optional: you could ask explicitly for branch if needed, but current branch is a safe explicit default for this worktree.
        const branchSelected = await vscode.window.showInputBox({
            prompt: 'Confirm branch for Memory Inspector',
            value: branch
        });
        if (!branchSelected) return;
        branch = branchSelected;

        const column = vscode.window.activeTextEditor
            ? vscode.window.activeTextEditor.viewColumn
            : undefined;

        if (InspectorPanel.currentPanel) {
            InspectorPanel.currentPanel._panel.reveal(column);
            return;
        }

        const panel = vscode.window.createWebviewPanel(
            'viduraiInspector',
            'Vidurai Memory Inspector',
            column || vscode.ViewColumn.One,
            {
                enableScripts: true,
                retainContextWhenHidden: true
            }
        );

        InspectorPanel.currentPanel = new InspectorPanel(panel, extensionUri, projectPath, branch);
    }

    public dispose() {
        InspectorPanel.currentPanel = undefined;
        this._panel.dispose();
        while (this._disposables.length) {
            const x = this._disposables.pop();
            if (x) {
                x.dispose();
            }
        }
    }

    private _update() {
        const webview = this._panel.webview;
        this._panel.webview.html = this._getHtmlForWebview(webview);
    }

    private _getHtmlForWebview(webview: vscode.Webview): string {
        const nonce = getNonce();
        return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'nonce-${nonce}'; script-src 'nonce-${nonce}';">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Vidurai Memory Inspector</title>
    <style nonce="${nonce}">
        body {
            font-family: var(--vscode-font-family);
            color: var(--vscode-editor-foreground);
            background-color: var(--vscode-editor-background);
            padding: 20px;
            margin: 0;
            display: flex;
            flex-direction: column;
            height: 100vh;
            box-sizing: border-box;
        }
        .tabs {
            display: flex;
            border-bottom: 1px solid var(--vscode-panel-border);
            margin-bottom: 20px;
        }
        .tab {
            padding: 10px 20px;
            cursor: pointer;
            border-bottom: 2px solid transparent;
        }
        .tab.active {
            border-bottom: 2px solid var(--vscode-focusBorder);
            color: var(--vscode-textLink-foreground);
            font-weight: bold;
        }
        .tab-content {
            display: none;
            flex-grow: 1;
            overflow-y: auto;
        }
        .tab-content.active {
            display: block;
        }
        .memory-card {
            border: 1px solid var(--vscode-panel-border);
            border-radius: 4px;
            padding: 15px;
            margin-bottom: 15px;
            background: var(--vscode-sideBar-background);
        }
        .memory-card pre {
            background: var(--vscode-textBlockQuote-background);
            padding: 10px;
            border-radius: 4px;
            overflow-x: auto;
        }
        .badge {
            display: inline-block;
            padding: 2px 6px;
            border-radius: 10px;
            font-size: 11px;
            font-weight: bold;
            text-transform: uppercase;
        }
        .badge.evidence { background: #3b82f6; color: white; }
        .badge.interpretation { background: #10b981; color: white; }
        .badge.recommendation { background: #f59e0b; color: white; }
        .badge.confirmed { background: #10b981; color: white; }
        .badge.unconfirmed { background: #6b7280; color: white; }
        .badge.rejected { background: #ef4444; color: white; }
        .badge.contradictory { background: #ef4444; color: white; }
        .badge.superseded { background: #6b7280; color: white; text-decoration: line-through; }
        .controls {
            margin-top: 10px;
            display: flex;
            gap: 10px;
        }
        button {
            background: var(--vscode-button-background);
            color: var(--vscode-button-foreground);
            border: none;
            padding: 6px 12px;
            border-radius: 2px;
            cursor: pointer;
        }
        button:hover { background: var(--vscode-button-hoverBackground); }
        button:disabled { opacity: 0.5; cursor: not-allowed; }
        .danger { background: var(--vscode-button-secondaryBackground); color: var(--vscode-button-secondaryForeground); }
        .danger:hover { background: var(--vscode-button-secondaryHoverBackground); }
        select, input {
            background: var(--vscode-dropdown-background);
            color: var(--vscode-dropdown-foreground);
            border: 1px solid var(--vscode-dropdown-border);
            padding: 6px;
        }
        .flex { display: flex; gap: 10px; align-items: center; }
        .justify-between { justify-content: space-between; }
        .mt-4 { margin-top: 1rem; }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 10px; text-align: left; border-bottom: 1px solid var(--vscode-panel-border); }
    </style>
</head>
<body>
    <div class="tabs">
        <div class="tab active" onclick="switchTab('memories')">Memories & Evidence</div>
        <div class="tab" onclick="switchTab('capsules')">Context Capsules</div>
        <div class="tab" onclick="switchTab('clients')">Client Administration</div>
    </div>

    <!-- MEMORIES TAB -->
    <div id="memories" class="tab-content active">
        <div class="flex mb-4" style="margin-bottom: 20px;">
            <input type="text" id="searchInput" placeholder="Search memories..." style="flex-grow:1;">
            <select id="categoryFilter">
                <option value="">All Categories</option>
                <option value="evidence">Evidence</option>
                <option value="interpretation">Interpretation</option>
                <option value="recommendation">Recommendation</option>
            </select>
            <select id="statusFilter">
                <option value="">All Statuses</option>
                <option value="unconfirmed">Unconfirmed</option>
                <option value="confirmed">Confirmed</option>
                <option value="rejected">Rejected</option>
                <option value="contradictory">Contradictory</option>
                <option value="superseded">Superseded</option>
            </select>
            <button onclick="loadMemories()">Search</button>
        </div>
        <div id="memoriesContainer">Loading...</div>
    </div>

    <!-- CAPSULES TAB -->
    <div id="capsules" class="tab-content">
        <div id="capsulesContainer">Loading...</div>
    </div>

    <!-- CLIENTS TAB -->
    <div id="clients" class="tab-content">
        <div id="clientsContainer">Loading...</div>
    </div>

    <script nonce="${nonce}">
        const vscode = acquireVsCodeApi();
        let currentMemories = [];

        function escapeHtml(unsafe) {
            return (unsafe || '').toString()
                 .replace(/&/g, "&amp;")
                 .replace(/</g, "&lt;")
                 .replace(/>/g, "&gt;")
                 .replace(/"/g, "&quot;")
                 .replace(/'/g, "&#039;");
        }

        function switchTab(tabId) {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
            event.target.classList.add('active');
            document.getElementById(tabId).classList.add('active');

            if (tabId === 'memories') loadMemories();
            if (tabId === 'capsules') loadCapsules();
            if (tabId === 'clients') loadClients();
        }

        function loadMemories() {
            const q = document.getElementById('searchInput').value;
            const category = document.getElementById('categoryFilter').value;
            const status = document.getElementById('statusFilter').value;
            vscode.postMessage({
                type: 'queryMemories',
                params: { offset: 0, limit: 100, filters: { q, category, confirmation_status: status } }
            });
        }

        function loadCapsules() {
            vscode.postMessage({ type: 'queryCapsules', params: {} });
        }

        function loadClients() {
            vscode.postMessage({ type: 'queryClients', params: {} });
        }

        function renderMemories(data) {
            const container = document.getElementById('memoriesContainer');
            if (data.error) {
                container.innerHTML = \`<div class="error">\${data.error}</div>\`;
                return;
            }
            if (!data.items || data.items.length === 0) {
                container.innerHTML = '<div>No memories found.</div>';
                return;
            }
            
            container.innerHTML = data.items.map(m => \`
                <div class="memory-card">
                    <div class="flex justify-between">
                        <div>
                            <span class="badge \${escapeHtml(m.category)}">\${escapeHtml(m.category)}</span>
                            <span class="badge \${escapeHtml(m.confirmation_status)}">\${escapeHtml(m.confirmation_status)}</span>
                            <strong>ID: \${escapeHtml(m.id)}</strong> - \${escapeHtml(new Date(m.created_at).toLocaleString())}
                        </div>
                    </div>
                    <p><strong>Gist:</strong> \${escapeHtml(m.gist)}</p>
                    \${m.verbatim ? \`<pre>\${escapeHtml(m.verbatim)}</pre>\` : ''}
                    <div class="controls">
                        <button onclick="updateStatus(\${m.id}, 'confirmed')" \${m.category==='evidence'?'disabled':''}>Confirm</button>
                        <button class="danger" onclick="updateStatus(\${m.id}, 'rejected')" \${m.category==='evidence'?'disabled':''}>Reject</button>
                        <button class="danger" onclick="updateStatus(\${m.id}, 'contradictory')" \${m.category==='evidence'?'disabled':''}>Mark Contradictory</button>
                        <button onclick="promptSupersede(\${m.id})" \${m.category==='evidence'?'disabled':''}>Supersede...</button>
                        <button onclick="promptAnnotate(\${m.id})">Add Annotation (\${escapeHtml(m.annotation_count) || 0})</button>
                    </div>
                </div>
            \`).join('');
        }

        function renderCapsules(data) {
            const container = document.getElementById('capsulesContainer');
            if (data.error) {
                container.innerHTML = \`<div class="error">\${escapeHtml(data.error)}</div>\`;
                return;
            }
            if (!data.items || data.items.length === 0) {
                container.innerHTML = '<div>No context capsules found.</div>';
                return;
            }
            container.innerHTML = '<table><tr><th>ID</th><th>Created</th><th>Token Size</th></tr>' + 
                data.items.map(c => \`
                <tr>
                    <td>\${escapeHtml(c.capsule_id)}</td>
                    <td>\${escapeHtml(new Date(c.created_at).toLocaleString())}</td>
                    <td>\${escapeHtml(c.total_tokens)}</td>
                </tr>
            \`).join('') + '</table>';
        }

        function renderClients(data) {
            const container = document.getElementById('clientsContainer');
            if (data.error) {
                container.innerHTML = \`<div class="error">\${escapeHtml(data.error)}</div>\`;
                return;
            }
            if (!data.items || data.items.length === 0) {
                container.innerHTML = '<div>No paired clients found.</div>';
                return;
            }
            container.innerHTML = '<table><tr><th>Client ID</th><th>Permissions</th><th>Actions</th></tr>' + 
                data.items.map(c => \`
                <tr>
                    <td>\${escapeHtml(c.client_id)}</td>
                    <td>\${escapeHtml(c.permissions.join(', '))}</td>
                    <td>
                        <button class="danger" onclick="revokeClient('\${escapeHtml(c.client_id)}')">Revoke Access</button>
                    </td>
                </tr>
            \`).join('') + '</table>';
        }

        function updateStatus(id, status) {
            const reason = prompt('Reason for status change:');
            if (reason !== null) {
                vscode.postMessage({ type: 'updateMemory', params: { memory_id: id, status, reason } });
            }
        }

        function promptAnnotate(id) {
            const text = prompt('Enter annotation:');
            if (text) {
                vscode.postMessage({ type: 'addAnnotation', params: { memory_id: id, text } });
            }
        }

        function promptSupersede(id) {
            const new_gist = prompt('Enter new interpretation/gist:');
            if (new_gist) {
                vscode.postMessage({ type: 'supersedeMemory', params: { memory_id: id, new_gist } });
            }
        }

        function revokeClient(client_id) {
            if (confirm('Revoke all access for ' + client_id + '? This will immediately block the client.')) {
                vscode.postMessage({ type: 'manageClient', params: { client_id, action: 'revoke' } });
            }
        }

        window.addEventListener('message', event => {
            const message = event.data;
            switch (message.type) {
                case 'memoriesResult':
                    renderMemories(message.data);
                    break;
                case 'capsulesResult':
                    renderCapsules(message.data);
                    break;
                case 'clientsResult':
                    renderClients(message.data);
                    break;
                case 'updateResult':
                case 'annotationResult':
                case 'supersedeResult':
                    if (message.data.success) {
                        loadMemories();
                    } else {
                        alert('Operation failed: ' + (message.data.error || 'Unknown error'));
                    }
                    break;
                case 'manageClientResult':
                    if (message.data.success) {
                        loadClients();
                    } else {
                        alert('Operation failed: ' + (message.data.error || 'Unknown error'));
                    }
                    break;
            }
        });

        // Initial load
        loadMemories();
    </script>
</body>
</html>`;
    }
}

function getNonce() {
    let text = '';
    const possible = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    for (let i = 0; i < 32; i++) {
        text += possible.charAt(Math.floor(Math.random() * possible.length));
    }
    return text;
}
