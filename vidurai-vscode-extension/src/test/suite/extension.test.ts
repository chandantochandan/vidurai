import * as assert from 'assert';
import * as vscode from 'vscode';

suite('Extension Test Suite', () => {
    vscode.window.showInformationMessage('Start all tests.');

    test('Extension should be present', () => {
        assert.ok(vscode.extensions.getExtension('vidurai.vidurai'));
    });

    test('Should activate and send Class 1 event', async () => {
        const ext = vscode.extensions.getExtension('vidurai.vidurai');
        if (!ext) {
            assert.fail('Extension not found');
        }
        
        if (!process.env.VIDURAI_PAIRING_CODE) {
            assert.fail('VIDURAI_PAIRING_CODE is not set in extension host environment');
        }
        if (!process.env.VIDURAI_PIPE_PATH) {
            assert.fail('VIDURAI_PIPE_PATH is not set in extension host environment');
        }

        await ext.activate();
        assert.strictEqual(ext.isActive, true);

        // Explicit pair command
        await vscode.commands.executeCommand('vidurai.pair');
        
        // Wait a little for connection
        await new Promise(resolve => setTimeout(resolve, 2000));
        
        // Ensure we have a workspace folder
        const workspaceFolders = vscode.workspace.workspaceFolders;
        assert.ok(workspaceFolders && workspaceFolders.length > 0, 'No workspace folder opened');
        const workspacePath = workspaceFolders[0].uri.fsPath;
        const testFileUri = vscode.Uri.file(workspacePath + '/test.py');
        
        // Write the file to disk first
        const fs = require('fs');
        fs.writeFileSync(testFileUri.fsPath, 'print("hello")\n');
        
        // Open the file and edit
        console.log('Test: Editing document...');
        const doc = await vscode.workspace.openTextDocument(testFileUri);
        const editor = await vscode.window.showTextDocument(doc);
        const editSuccess = await editor.edit(editBuilder => {
            editBuilder.insert(new vscode.Position(1, 0), 'print("hello macos journey")\n');
        });
        console.log(`Test: Edit applied: ${editSuccess}`);
        
        console.log('Test: Waiting 4 seconds for debounce event to travel over IPC...');
        // Wait to allow event to travel over IPC (debounce is 2s)
        await new Promise(resolve => setTimeout(resolve, 4000));
        console.log('Test: Finished test successfully.');
    });
});
