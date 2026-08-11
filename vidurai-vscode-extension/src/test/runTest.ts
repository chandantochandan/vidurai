import * as path from 'path';
import { runTests } from '@vscode/test-electron';

async function main() {
    try {
        const extensionDevelopmentPath = process.env.EXTENSION_DIR || path.resolve(__dirname, '../../');
        const extensionTestsPath = path.resolve(__dirname, './suite/index');

        const vscodeExecutablePath = '/Applications/Visual Studio Code.app/Contents/MacOS/Electron';
        
        const launchArgs = [
            process.env.TEST_PROJECT_DIR || path.resolve(__dirname, '../../test-project'),
            '--disable-workspace-trust'
        ];
        console.log('launchArgs:', launchArgs);

        const runOptions: any = {
            vscodeExecutablePath,
            extensionDevelopmentPath,
            extensionTestsPath,
            launchArgs,
        };
        const envArgs: any = { NODE_ENV: 'test' };
        if (process.env.VIDURAI_PAIRING_CODE) {
            envArgs.VIDURAI_PAIRING_CODE = process.env.VIDURAI_PAIRING_CODE;
        }
        if (process.env.VIDURAI_PIPE_PATH) {
            envArgs.VIDURAI_PIPE_PATH = process.env.VIDURAI_PIPE_PATH;
        }
        
        if (Object.keys(envArgs).length > 0) {
            runOptions.extensionTestsEnv = envArgs;
        }

        await runTests(runOptions);
    } catch (err) {
        console.error('Failed to run tests');
        process.exit(1);
    }
}

main();
