import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Root of uctp-sa repository (backend/src -> backend -> uctp-sa)
export const REPO_ROOT = path.resolve(__dirname, '..', '..');
export const DATA_ROOT = path.resolve(REPO_ROOT, 'backend', 'data');
export const INSTANCES_DIR = path.join(DATA_ROOT, 'instances');
export const JOBS_DIR = path.join(DATA_ROOT, 'jobs');
export const STORE_FILE = path.join(DATA_ROOT, 'store.json');

export function ensureDataDirs(): void {
  fs.mkdirSync(INSTANCES_DIR, { recursive: true });
  fs.mkdirSync(JOBS_DIR, { recursive: true });
}

export function resolvePythonExe(): string {
  if (process.env.UCTP_PYTHON) {
    return process.env.UCTP_PYTHON;
  }
  const winVenv = path.join(REPO_ROOT, '.venv', 'Scripts', 'python.exe');
  if (fs.existsSync(winVenv)) {
    return winVenv;
  }
  const unixVenv = path.join(REPO_ROOT, '.venv', 'bin', 'python');
  if (fs.existsSync(unixVenv)) {
    return unixVenv;
  }
  return 'python';
}

export interface CliResult {
  code: number;
  stdout: string;
  stderr: string;
}

export function runUctpCli(args: string[]): Promise<CliResult> {
  return new Promise((resolve) => {
    const pythonExe = resolvePythonExe();
    const child = spawn(pythonExe, ['-c', 'from uctp_sa.cli import main; main()', ...args], {
      cwd: REPO_ROOT,
      windowsHide: true,
    });

    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk) => {
      stdout += chunk.toString();
    });
    child.stderr.on('data', (chunk) => {
      stderr += chunk.toString();
    });

    child.on('close', (code) => {
      resolve({ code: code ?? 1, stdout, stderr });
    });

    child.on('error', (err) => {
      resolve({ code: 1, stdout, stderr: err.message });
    });
  });
}

export function spawnUctpCli(args: string[]) {
  const pythonExe = resolvePythonExe();
  return spawn(pythonExe, ['-c', 'from uctp_sa.cli import main; main()', ...args], {
    cwd: REPO_ROOT,
    windowsHide: true,
  });
}

export function safeReadJson<T>(filePath: string): T | null {
  try {
    if (!fs.existsSync(filePath)) return null;
    const raw = fs.readFileSync(filePath, 'utf-8');
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function parseJsonError(stderr: string): string | null {
  const lines = stderr
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  for (let i = lines.length - 1; i >= 0; i--) {
    try {
      const parsed = JSON.parse(lines[i]);
      if (parsed && typeof parsed.message === 'string') {
        return parsed.message;
      }
    } catch {
      // ignore non-json line
    }
  }
  return stderr.trim() || null;
}
