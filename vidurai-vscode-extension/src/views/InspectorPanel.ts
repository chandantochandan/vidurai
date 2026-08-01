import * as vscode from 'vscode';
import { ipcClient } from '../extension';

export class InspectorPanel {
    public static currentPanel: InspectorPanel | undefined;
    private readonly _panel: vscode.WebviewPanel;
    private _disposables: vscode.Disposable[] = [];

    private constructor(panel: vscode.WebviewPanel, extensionUri: vscode.Uri) {
        this._panel = panel;

        // Set the webview's initial html content
        this._update();

        // Listen for when the panel is disposed
        this._panel.onDidDispose(() => this.dispose(), null, this._disposables);

        // Handle messages from the webview
        this._panel.webview.onDidReceiveMessage(
            async (message) => {
                switch (message.type) {
                    case 'queryMemories':
                        const mRes = await this._sendIpc('inspector_query_memories', message.params);
                        this._panel.webview.postMessage({ type: 'memoriesResult', data: mRes });
                        break;
                    case 'queryCapsules':
                        const cRes = await this._sendIpc('inspector_query_capsules', message.params);
                        this._panel.webview.postMessage({ type: 'capsulesResult', data: cRes });
                        break;
                    case 'queryClients':
                        const clientsRes = await this._sendIpc('inspector_query_clients', message.params);
                        this._panel.webview.postMessage({ type: 'clientsResult', data: clientsRes });
                        break;
                    case 'updateMemory':
                        const uRes = await this._sendIpc('inspector_update_memory', message.params);
                        this._panel.webview.postMessage({ type: 'updateResult', data: uRes });
                        break;
                    case 'addAnnotation':
                        const aRes = await this._sendIpc('inspector_add_annotation', message.params);
                        this._panel.webview.postMessage({ type: 'annotationResult', data: aRes });
                        break;
                    case 'supersedeMemory':
                        const sRes = await this._sendIpc('inspector_supersede_memory', message.params);
                        this._panel.webview.postMessage({ type: 'supersedeResult', data: sRes });
                        break;
                    case 'manageClient':
                        const mcRes = await this._sendIpc('inspector_manage_client', message.params);
                        this._panel.webview.postMessage({ type: 'manageClientResult', data: mcRes });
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
        
        // Add project path implicitly if needed
        const workspaceFolders = vscode.workspace.workspaceFolders;
        if (workspaceFolders && workspaceFolders.length > 0) {
            params.project_path = workspaceFolders[0].uri.fsPath;
        }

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

        InspectorPanel.currentPanel = new InspectorPanel(panel, extensionUri);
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
        return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Vidurai Memory Inspector</title>
    <style>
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

    <script>
        const vscode = acquireVsCodeApi();
        let currentMemories = [];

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
                            <span class="badge \${m.category}">\${m.category}</span>
                            <span class="badge \${m.confirmation_status}">\${m.confirmation_status}</span>
                            <strong>ID: \${m.id}</strong> - \${new Date(m.created_at).toLocaleString()}
                        </div>
                    </div>
                    <p><strong>Gist:</strong> \${m.gist}</p>
                    \${m.verbatim ? \`<pre>\${m.verbatim}</pre>\` : ''}
                    <div class="controls">
                        <button onclick="updateStatus(\${m.id}, 'confirmed')" \${m.category==='evidence'?'disabled':''}>Confirm</button>
                        <button class="danger" onclick="updateStatus(\${m.id}, 'rejected')" \${m.category==='evidence'?'disabled':''}>Reject</button>
                        <button class="danger" onclick="updateStatus(\${m.id}, 'contradictory')" \${m.category==='evidence'?'disabled':''}>Mark Contradictory</button>
                        <button onclick="promptSupersede(\${m.id})" \${m.category==='evidence'?'disabled':''}>Supersede...</button>
                        <button onclick="promptAnnotate(\${m.id})">Add Annotation (\${m.annotation_count || 0})</button>
                    </div>
                </div>
            \`).join('');
        }

        function renderCapsules(data) {
            const container = document.getElementById('capsulesContainer');
            if (data.error) {
                container.innerHTML = \`<div class="error">\${data.error}</div>\`;
                return;
            }
            if (!data.items || data.items.length === 0) {
                container.innerHTML = '<div>No context capsules found.</div>';
                return;
            }
            container.innerHTML = '<table><tr><th>ID</th><th>Created</th><th>Token Size</th></tr>' + 
                data.items.map(c => \`
                <tr>
                    <td>\${c.capsule_id}</td>
                    <td>\${new Date(c.created_at).toLocaleString()}</td>
                    <td>\${c.total_tokens}</td>
                </tr>
            \`).join('') + '</table>';
        }

        function renderClients(data) {
            const container = document.getElementById('clientsContainer');
            if (data.error) {
                container.innerHTML = \`<div class="error">\${data.error}</div>\`;
                return;
            }
            if (!data.items || data.items.length === 0) {
                container.innerHTML = '<div>No paired clients found.</div>';
                return;
            }
            container.innerHTML = '<table><tr><th>Client ID</th><th>Permissions</th><th>Actions</th></tr>' + 
                data.items.map(c => \`
                <tr>
                    <td>\${c.client_id}</td>
                    <td>\${c.permissions.join(', ')}</td>
                    <td>
                        <button class="danger" onclick="revokeClient('\${c.client_id}')">Revoke Access</button>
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
