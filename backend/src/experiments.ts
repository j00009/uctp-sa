import express, { Request, Response } from 'express';
import fs from 'node:fs';
import path from 'node:path';
import { REPO_ROOT, safeReadJson } from './runner.js';

export const experimentsRouter = express.Router();

const BUCKETS = ['0', '1', '2', '3', '4', '5+'];

function experimentsRoot(): string {
  return process.env.EXPERIMENTS_DIR
    ? path.resolve(process.env.EXPERIMENTS_DIR)
    : path.join(REPO_ROOT, 'output', 'experiments');
}

function resolveInside(rel: unknown): string | null {
  if (typeof rel !== 'string' || !rel) return null;
  const root = experimentsRoot();
  const full = path.resolve(root, rel);
  return full.startsWith(root + path.sep) ? full : null;
}

// Lista de experimentos grandes guardados en output/experiments
experimentsRouter.get('/experiments', (_req: Request, res: Response) => {
  const root = experimentsRoot();
  if (!fs.existsSync(root)) {
    res.json({ root, experiments: [] });
    return;
  }
  const found: Record<string, unknown>[] = [];
  for (const run of fs.readdirSync(root, { withFileTypes: true })) {
    if (!run.isDirectory()) continue;
    const subdirs = fs
      .readdirSync(path.join(root, run.name), { withFileTypes: true })
      .filter((d) => d.isDirectory())
      .map((d) => `${run.name}/${d.name}`);
    for (const rel of [run.name, ...subdirs]) {
      const file = path.join(root, rel, 'experiment_summary.json');
      if (!fs.existsSync(file)) continue;
      const s = safeReadJson<any>(file);
      if (!s) continue;
      found.push({
        path: rel,
        run: run.name,
        profile: s.profile,
        seeds: s.seeds,
        iterations: s.iterations,
        verdict: s.verdict_10_percent,
        best_configuration: s.best_configuration,
        complete: s.complete ?? null,
        updated_at: fs.statSync(file).mtime.toISOString(),
      });
    }
  }
  found.sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)));
  res.json({ root, experiments: found });
});

// Resumen completo: filas por semilla, estadísticas, Wilcoxon y veredicto
experimentsRouter.get('/experiments/summary', (req: Request, res: Response) => {
  const dir = resolveInside(req.query.path);
  const file = dir ? path.join(dir, 'experiment_summary.json') : null;
  if (!file || !fs.existsSync(file)) {
    res.status(404).json({ message: 'Resumen de experimento no encontrado' });
    return;
  }
  res.json(safeReadJson(file));
});

// Línea base contra SA en cada semilla: ventanas, U, E, máximo de clases por día e histograma
experimentsRouter.get('/experiments/compare', (req: Request, res: Response) => {
  const dir = resolveInside(req.query.path);
  if (!dir || !fs.existsSync(dir)) {
    res.status(404).json({ message: 'Carpeta de experimento no encontrada' });
    return;
  }
  const seedDirs = fs
    .readdirSync(dir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && d.name.startsWith('seed-'))
    .map((d) => d.name)
    .sort();

  const rows: unknown[] = [];
  const histSum: Record<string, Record<string, number>> = {};
  const worse: Record<string, Record<string, number>> = {};
  const addHist = (key: string, h?: Record<string, number>) => {
    histSum[key] ??= Object.fromEntries(BUCKETS.map((b) => [b, 0]));
    for (const b of BUCKETS) histSum[key][b] += h?.[b] ?? 0;
  };

  for (const d of seedDirs) {
    const base = safeReadJson<any>(path.join(dir, d, 'baseline_report.json'));
    const ss = safeReadJson<any>(path.join(dir, d, 'seed_summary.json'));
    if (!base || !ss) continue;
    const baseline = {
      windows: base.windows?.total,
      U: base.U,
      E: base.E,
      max_classes: base.maximum_classes,
      histogram: base.histogram,
    };
    addHist('baseline', baseline.histogram);
    const configurations: Record<string, unknown> = {};
    for (const [name, c] of Object.entries<any>(ss.configurations ?? {})) {
      configurations[name] = {
        windows: c.windows,
        reduction_percent: c.reduction_percent,
        U: c.U,
        E: c.E,
        max_classes: c.maximum_classes_per_day,
        hard_conflicts: c.hard_conflicts,
        histogram: c.histogram,
        stopped_by: c.metadata?.stopped_by,
      };
      addHist(name, c.histogram);
      worse[name] ??= { windows: 0, U: 0, E: 0, max_classes: 0 };
      if (c.windows > baseline.windows) worse[name].windows++;
      if (c.U > baseline.U) worse[name].U++;
      if (c.E > baseline.E) worse[name].E++;
      if (c.maximum_classes_per_day > baseline.max_classes) worse[name].max_classes++;
    }
    rows.push({ seed: ss.seed ?? Number(d.slice(5)), baseline, configurations });
  }

  const n = rows.length || 1;
  const mean_histogram = Object.fromEntries(
    Object.entries(histSum).map(([k, h]) => [
      k,
      Object.fromEntries(BUCKETS.map((b) => [b, h[b] / n])),
    ]),
  );
  res.json({ seeds: rows.length, rows, mean_histogram, seeds_worse_than_baseline: worse });
});