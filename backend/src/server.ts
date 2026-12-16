import cors from 'cors';
import crypto from 'node:crypto';
import express, { Request, Response } from 'express';
import { experimentsRouter } from './experiments.js';
import fs from 'node:fs';
import path from 'node:path';
import {
  INSTANCES_DIR,
  JOBS_DIR,
  REPO_ROOT,
  STORE_FILE,
  ensureDataDirs,
  parseJsonError,
  resolvePythonExe,
  runUctpCli,
  safeReadJson,
  spawnUctpCli,
} from './runner.js';


type JobState = 'queued' | 'running' | 'finished' | 'cancelled' | 'failed' | 'time_limit';

interface InstanceRecord {
  id: string;
  profile: string;
  seed: number;
  grid: string;
  created_at: string;
  sections_count: number;
  students_count: number;
  teachers_count: number;
  rooms_count: number;
  sessions_count: number;
  instance_sha256?: string;
}

interface JobRecord {
  id: string;
  type: 'baseline' | 'sa';
  state: JobState;
  instance_id: string;
  initial_solution_id?: string;
  profile?: string;
  seed: number;
  params: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  finished_at?: string;
  exit_code?: number | null;
  error_message?: string | null;
}

interface StoreData {
  instances: InstanceRecord[];
  jobs: JobRecord[];
}

ensureDataDirs();

function loadStore(): StoreData {
  const existing = safeReadJson<StoreData>(STORE_FILE);
  if (existing && Array.isArray(existing.instances) && Array.isArray(existing.jobs)) {
    return existing;
  }
  return { instances: [], jobs: [] };
}

function saveStore(data: StoreData): void {
  const tmp = `${STORE_FILE}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(data, null, 2), 'utf-8');
  fs.renameSync(tmp, STORE_FILE);
}

const store: StoreData = loadStore();

function instanceDir(instanceId: string): string {
  return path.join(INSTANCES_DIR, instanceId);
}

function jobDir(jobId: string): string {
  return path.join(JOBS_DIR, jobId);
}

function listJobArtifacts(jobId: string) {
  const dir = jobDir(jobId);
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((name) => name.endsWith('.json') && name !== 'cancel.flag')
    .map((name) => {
      const stat = fs.statSync(path.join(dir, name));
      return {
        name,
        size_bytes: stat.size,
        content_type: 'application/json',
      };
    });
}

function enrichJob(job: JobRecord) {
  const dir = jobDir(job.id);
  const progress = safeReadJson<Record<string, unknown>>(path.join(dir, 'progress.json'));
  const reportName = job.type === 'baseline' ? 'baseline_report.json' : 'sa_report.json';
  const studentsName =
    job.type === 'baseline' ? 'baseline_report_students.json' : 'sa_report_students.json';

  const verifier_report = safeReadJson<Record<string, unknown>>(path.join(dir, reportName));
  const student_report = safeReadJson<Record<string, unknown>>(path.join(dir, studentsName));

  return {
    ...job,
    progress: progress ?? undefined,
    verifier_report: verifier_report ?? undefined,
    student_report: student_report ?? undefined,
    artifacts: listJobArtifacts(job.id),
  };
}

function validateSafeGridPath(grid: string): string | null {
  if (!grid || typeof grid !== 'string') return null;
  const resolved = path.resolve(REPO_ROOT, grid);
  const configDir = path.resolve(REPO_ROOT, 'config');
  if (!resolved.startsWith(configDir) || !fs.existsSync(resolved)) {
    return null;
  }
  return resolved;
}

function solutionPathForJob(job: JobRecord): string {
  const filename = job.type === 'baseline' ? 'baseline_solution.json' : 'sa_solution.json';
  return path.join(jobDir(job.id), filename);
}

function reportPathForJob(job: JobRecord): string {
  const filename = job.type === 'baseline' ? 'baseline_report.json' : 'sa_report.json';
  return path.join(jobDir(job.id), filename);
}

function studentsReportPathForJob(job: JobRecord): string {
  const filename =
    job.type === 'baseline' ? 'baseline_report_students.json' : 'sa_report_students.json';
  return path.join(jobDir(job.id), filename);
}

async function verifyJobFiles(job: JobRecord): Promise<{ ok: boolean; report?: unknown; error?: string }> {
  const instPath = path.join(instanceDir(job.instance_id), 'instance.json');
  const solPath = solutionPathForJob(job);
  const repPath = reportPathForJob(job);

  if (!fs.existsSync(instPath) || !fs.existsSync(solPath)) {
    return { ok: false, error: 'Falta instance.json o el archivo de solución del trabajo' };
  }

  const res = await runUctpCli([
    '--json-errors',
    'verify',
    '--instance',
    instPath,
    '--solution',
    solPath,
    '--output',
    repPath,
  ]);

  const report = safeReadJson(repPath);
  if (res.code !== 0 && !report) {
    return { ok: false, error: parseJsonError(res.stderr) || 'Error al verificar solución' };
  }
  return { ok: true, report };
}

const app = express();
app.use(cors());
app.use(express.json());
app.use('/api/v1', experimentsRouter);

app.get('/api/v1/health', (_req: Request, res: Response) => {
  res.json({
    ok: true,
    python: resolvePythonExe(),
    instances: store.instances.length,
    jobs: store.jobs.length,
  });
});

app.get('/api/v1/instances', (_req: Request, res: Response) => {
  res.json(store.instances);
});

app.get('/api/v1/instances/:id', (req: Request, res: Response) => {
  const found = store.instances.find((i) => i.id === req.params.id);
  if (!found) {
    res.status(404).json({ message: 'Instancia no encontrada' });
    return;
  }
  res.json(found);
});

app.post('/api/v1/instances', async (req: Request, res: Response) => {
  const { profile = 'low', seed, grid = 'config/grids/uctm-reference.json', sections, students, teachers, rooms } =
    req.body ?? {};

  if (!['low', 'medium', 'high', 'custom'].includes(profile)) {
    res.status(400).json({ message: 'Perfil inválido (usa low, medium, high o custom)' });
    return;
  }
  if (!Number.isInteger(Number(seed))) {
    res.status(400).json({ message: 'La semilla debe ser un entero' });
    return;
  }

  const safeGrid = validateSafeGridPath(grid);
  if (!safeGrid) {
    res.status(400).json({ message: 'Ruta de malla (grid) inválida o inexistente en config/' });
    return;
  }

  const id = `inst-${profile}-${Number(seed)}-${crypto.randomBytes(2).toString('hex')}`;
  const outDir = instanceDir(id);
  fs.mkdirSync(outDir, { recursive: true });

  const args = [
    '--json-errors',
    'generate',
    '--profile',
    profile,
    '--seed',
    String(Number(seed)),
    '--grid',
    safeGrid,
    '--output',
    outDir,
  ];

  if (profile === 'custom') {
    for (const [key, val] of [
      ['sections', sections],
      ['students', students],
      ['teachers', teachers],
      ['rooms', rooms],
    ] as const) {
      if (!Number.isInteger(Number(val)) || Number(val) < 1) {
        res.status(400).json({ message: `Para perfil custom, ${key} debe ser entero >= 1` });
        return;
      }
      args.push(`--${key}`, String(Number(val)));
    }
  }

  const cli = await runUctpCli(args);
  if (cli.code !== 0) {
    fs.rmSync(outDir, { recursive: true, force: true });
    res.status(500).json({ message: parseJsonError(cli.stderr) || 'Error al generar instancia' });
    return;
  }

  const instJson = safeReadJson<{
    metadata?: { instance_id?: string };
    sections?: unknown[];
    students?: unknown[];
    teachers?: unknown[];
    rooms?: unknown[];
    sessions?: unknown[];
  }>(path.join(outDir, 'instance.json'));

  const refSol = safeReadJson<{ instance_sha256?: string }>(
    path.join(outDir, 'reference_solution.json')
  );

  if (!instJson) {
    res.status(500).json({ message: 'No se pudo leer instance.json generado' });
    return;
  }

  const record: InstanceRecord = {
    id,
    profile,
    seed: Number(seed),
    grid,
    created_at: new Date().toISOString(),
    sections_count: instJson.sections?.length ?? 0,
    students_count: instJson.students?.length ?? 0,
    teachers_count: instJson.teachers?.length ?? 0,
    rooms_count: instJson.rooms?.length ?? 0,
    sessions_count: instJson.sessions?.length ?? 0,
    instance_sha256: refSol?.instance_sha256,
  };

  store.instances.unshift(record);
  saveStore(store);
  res.status(201).json(record);
});

app.get('/api/v1/jobs', (_req: Request, res: Response) => {
  res.json(store.jobs.map(enrichJob));
});

app.get('/api/v1/jobs/:jobId', (req: Request, res: Response) => {
  const job = store.jobs.find((j) => j.id === req.params.jobId);
  if (!job) {
    res.status(404).json({ message: 'Trabajo no encontrado' });
    return;
  }
  res.json(enrichJob(job));
});

app.post('/api/v1/jobs/baseline', async (req: Request, res: Response) => {
  const { instance_id, seed } = req.body ?? {};
  const inst = store.instances.find((i) => i.id === instance_id);
  if (!inst) {
    res.status(404).json({ message: 'Instancia no encontrada' });
    return;
  }
  if (!Number.isInteger(Number(seed))) {
    res.status(400).json({ message: 'La semilla debe ser un entero' });
    return;
  }

  const id = `job-base-${Number(seed)}-${crypto.randomBytes(2).toString('hex')}`;
  const dir = jobDir(id);
  fs.mkdirSync(dir, { recursive: true });

  const now = new Date().toISOString();
  const job: JobRecord = {
    id,
    type: 'baseline',
    state: 'running',
    instance_id,
    profile: inst.profile,
    seed: Number(seed),
    params: { seed: Number(seed) },
    created_at: now,
    updated_at: now,
    exit_code: null,
    error_message: null,
  };
  store.jobs.unshift(job);
  saveStore(store);

  const instPath = path.join(instanceDir(instance_id), 'instance.json');
  const solPath = solutionPathForJob(job);

  const cli = await runUctpCli([
    '--json-errors',
    'baseline',
    '--instance',
    instPath,
    '--output',
    solPath,
    '--seed',
    String(Number(seed)),
  ]);

  const finishedAt = new Date().toISOString();
  job.updated_at = finishedAt;
  job.finished_at = finishedAt;
  job.exit_code = cli.code;

  if (cli.code !== 0) {
    job.state = 'failed';
    job.error_message = parseJsonError(cli.stderr) || 'Error al construir línea base';
    saveStore(store);
    res.status(500).json(enrichJob(job));
    return;
  }

  await verifyJobFiles(job);
  job.state = 'finished';
  saveStore(store);
  res.status(201).json(enrichJob(job));
});

app.post('/api/v1/jobs/sa', (req: Request, res: Response) => {
  const {
    instance_id,
    initial_solution_id,
    seed = 101,
    iterations = 36000,
    maximum_seconds = 3600,
    w = 2,
    p = 3,
    tope_diario = 4,
    audit_every = 500,
  } = req.body ?? {};

  const inst = store.instances.find((i) => i.id === instance_id);
  if (!inst) {
    res.status(404).json({ message: 'Instancia no encontrada' });
    return;
  }

  if (
    !Number.isInteger(Number(seed)) ||
    Number(iterations) <= 0 ||
    Number(maximum_seconds) <= 0 ||
    Number(w) < 0 ||
    Number(p) < 0 ||
    Number(tope_diario) < 1
  ) {
    res.status(400).json({ message: 'Parámetros de SA inválidos' });
    return;
  }

  let initialPath: string | null = null;
  if (initial_solution_id) {
    const initialJob = store.jobs.find((j) => j.id === initial_solution_id);
    if (!initialJob || initialJob.instance_id !== instance_id) {
      res.status(400).json({ message: 'Solución inicial inválida para esta instancia' });
      return;
    }
    initialPath = solutionPathForJob(initialJob);
    if (!fs.existsSync(initialPath)) {
      res.status(400).json({ message: 'El archivo de solución inicial no existe' });
      return;
    }
  }

  const id = `job-sa-${Number(seed)}-${crypto.randomBytes(2).toString('hex')}`;
  const dir = jobDir(id);
  fs.mkdirSync(dir, { recursive: true });

  const now = new Date().toISOString();
  const job: JobRecord = {
    id,
    type: 'sa',
    state: 'running',
    instance_id,
    initial_solution_id: initial_solution_id || undefined,
    profile: inst.profile,
    seed: Number(seed),
    params: {
      seed: Number(seed),
      iterations: Number(iterations),
      maximum_seconds: Number(maximum_seconds),
      w: Number(w),
      p: Number(p),
      tope_diario: Number(tope_diario),
      audit_every: Number(audit_every),
    },
    created_at: now,
    updated_at: now,
    exit_code: null,
    error_message: null,
  };
  store.jobs.unshift(job);
  saveStore(store);

  const instPath = path.join(instanceDir(instance_id), 'instance.json');
  const solPath = solutionPathForJob(job);
  const progressPath = path.join(dir, 'progress.json');
  const cancelPath = path.join(dir, 'cancel.flag');

  const args = [
    '--json-errors',
    'sa',
    '--instance',
    instPath,
    '--output',
    solPath,
    '--seed',
    String(Number(seed)),
    '--iterations',
    String(Number(iterations)),
    '--seconds',
    String(Number(maximum_seconds)),
    '--w',
    String(Number(w)),
    '--p',
    String(Number(p)),
    '--audit-every',
    String(Number(audit_every)),
    '--progress-file',
    progressPath,
    '--progress-every',
    '250',
    '--cancel-file',
    cancelPath,
  ];

  if (initialPath) {
    args.push('--initial', initialPath);
  } else {
    args.push('--init', 'witness');
  }

  const child = spawnUctpCli(args);
  let stderr = '';
  child.stderr.on('data', (chunk) => {
    stderr += chunk.toString();
  });

  child.on('close', async (code) => {
    const exitCode = code ?? 1;
    const finishedAt = new Date().toISOString();
    job.exit_code = exitCode;
    job.updated_at = finishedAt;
    job.finished_at = finishedAt;

    if (exitCode === 0) {
      job.state = 'finished';
    } else if (exitCode === 4) {
      job.state = 'time_limit';
    } else if (exitCode === 5) {
      job.state = 'cancelled';
    } else {
      job.state = 'failed';
      job.error_message = parseJsonError(stderr) || `SA finalizó con código ${exitCode}`;
    }

    if (exitCode === 0 || exitCode === 4 || exitCode === 5) {
      await verifyJobFiles(job);
    }
    saveStore(store);
  });

  res.status(202).json(enrichJob(job));
});

app.delete('/api/v1/jobs/:jobId', (req: Request, res: Response) => {
  const job = store.jobs.find((j) => j.id === req.params.jobId);
  if (!job) {
    res.status(404).json({ message: 'Trabajo no encontrado' });
    return;
  }
  const cancelPath = path.join(jobDir(job.id), 'cancel.flag');
  fs.writeFileSync(cancelPath, 'cancel', 'utf-8');
  job.updated_at = new Date().toISOString();
  saveStore(store);
  res.json(enrichJob(job));
});

app.post('/api/v1/jobs/:jobId/verify', async (req: Request, res: Response) => {
  const job = store.jobs.find((j) => j.id === req.params.jobId);
  if (!job) {
    res.status(404).json({ message: 'Trabajo no encontrado' });
    return;
  }
  const result = await verifyJobFiles(job);
  if (!result.ok) {
    res.status(400).json({ message: result.error });
    return;
  }
  job.updated_at = new Date().toISOString();
  saveStore(store);
  res.json(result.report);
});

app.post('/api/v1/compare', async (req: Request, res: Response) => {
  const { instance_id, baseline_job_id, optimized_job_id } = req.body ?? {};
  const baseJob = store.jobs.find((j) => j.id === baseline_job_id);
  const optJob = store.jobs.find((j) => j.id === optimized_job_id);

  if (!baseJob || !optJob) {
    res.status(404).json({ message: 'Trabajo baseline o SA no encontrado' });
    return;
  }
  if (baseJob.instance_id !== instance_id || optJob.instance_id !== instance_id) {
    res.status(400).json({ message: 'Ambos trabajos deben pertenecer a la instancia seleccionada' });
    return;
  }

  const instPath = path.join(instanceDir(instance_id), 'instance.json');
  const outPath = path.join(jobDir(optJob.id), `comparison_${baseJob.id}.json`);

  if (!fs.existsSync(reportPathForJob(baseJob))) {
    await verifyJobFiles(baseJob);
  }
  if (!fs.existsSync(reportPathForJob(optJob))) {
    await verifyJobFiles(optJob);
  }

  const w = Number(optJob.params?.w ?? 2);
  const p = Number(optJob.params?.p ?? 3);
  const topeDiario = Number(optJob.params?.tope_diario ?? 4);

  const cli = await runUctpCli([
    '--json-errors',
    'compare',
    '--instance',
    instPath,
    '--baseline',
    reportPathForJob(baseJob),
    '--optimized',
    reportPathForJob(optJob),
    '--baseline-solution',
    solutionPathForJob(baseJob),
    '--optimized-solution',
    solutionPathForJob(optJob),
    '--baseline-students',
    studentsReportPathForJob(baseJob),
    '--optimized-students',
    studentsReportPathForJob(optJob),
    '--output',
    outPath,
    '--w',
    String(w),
    '--p',
    String(p),
    '--tope-diario',
    String(topeDiario),
  ]);

  if (cli.code !== 0) {
    res.status(500).json({ message: parseJsonError(cli.stderr) || 'Error al comparar soluciones' });
    return;
  }

  const comparison = safeReadJson(outPath);
  res.json(comparison);
});

app.get('/api/v1/jobs/:jobId/artifacts', (req: Request, res: Response) => {
  const job = store.jobs.find((j) => j.id === req.params.jobId);
  if (!job) {
    res.status(404).json({ message: 'Trabajo no encontrado' });
    return;
  }
  res.json(listJobArtifacts(job.id));
});

app.get('/api/v1/jobs/:jobId/artifacts/:name', (req: Request, res: Response) => {
  const job = store.jobs.find((j) => j.id === req.params.jobId);
  if (!job) {
    res.status(404).json({ message: 'Trabajo no encontrado' });
    return;
  }
  const rawName = Array.isArray(req.params.name) ? req.params.name[0] : req.params.name;
  const safeName = path.basename(rawName);
  if (safeName !== rawName || safeName === 'cancel.flag') {
    res.status(400).json({ message: 'Nombre de artefacto inválido' });
    return;
  }
  const filePath = path.join(jobDir(job.id), safeName);
  if (!fs.existsSync(filePath)) {
    res.status(404).json({ message: 'Artefacto no encontrado' });
    return;
  }
  res.download(filePath, safeName);
});

const PORT = Number(process.env.PORT || 3000);
app.listen(PORT, () => {
  console.log(`UCTP-SA Express API escuchando en http://localhost:${PORT}/api/v1`);
});
