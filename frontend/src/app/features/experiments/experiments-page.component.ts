import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';

interface ExperimentItem {
  path: string;
  run: string;
  profile: string;
  seeds: number[];
  iterations: number;
  verdict: boolean | null;
  complete: boolean | null;
  updated_at: string;
}

const BUCKETS = ['0', '1', '2', '3', '4', '5+'];

@Component({
  selector: 'app-experiments-page',
  standalone: true,
  template: `
    <section class="page">
      <h2>Experimentos</h2>
      <p class="muted">Resultados con varias semillas guardados en <code>output/experiments</code>.</p>

      @if (error()) {
        <p class="error">{{ error() }}</p>
      }

      <label class="picker">
        Experimento
        <select (change)="select($any($event.target).value)">
          @for (e of experiments(); track e.path) {
            <option [value]="e.path" [selected]="e.path === selected()">
              {{ e.run }} · {{ e.profile }} · {{ e.seeds.length }} semillas · {{ e.iterations }} it.{{ isTest(e) ? ' (prueba)' : '' }}
            </option>
          }
        </select>
      </label>

      @if (loading()) {
        <p class="muted">Cargando…</p>
      }

      @if (compare(); as c) {
        <div class="cards">
          @for (s of stats(); track s.name) {
            <div class="card">
              <div class="card-title">{{ label(s.name) }}</div>
              <div class="big">{{ fmt(s.mean) }} %</div>
              <div class="muted">promedio de reducción de ventanas</div>
              <div class="muted">mín {{ fmt(s.min) }} % · máx {{ fmt(s.max) }} %</div>
              <div class="muted">semillas bajo 10 %: {{ s.below10 }} de {{ rows().length }}</div>
            </div>
          }
          <div class="card">
            <div class="card-title">Línea base vs SA (Wilcoxon)</div>
            <div class="big">p = {{ fmt(pBase(), 5) }}</div>
            <div class="muted">{{ sigText(pBase()) }}</div>
          </div>
          <div class="card">
            <div class="card-title">Entre configuraciones (Wilcoxon)</div>
            <div class="big">p = {{ fmt(pAD(), 3) }}</div>
            <div class="muted">{{ sigText(pAD()) }}</div>
          </div>
        </div>

        <h3>Reducción de ventanas por semilla</h3>
        <div class="legend">
          @for (n of configs(); track n; let i = $index) {
            <span><i [class]="'dot c' + (i % 4)"></i>{{ label(n) }}</span>
          }
        </div>
        <div class="chart">
          @for (r of rows(); track r.seed) {
            <div class="chart-row">
              <span class="seed">{{ r.seed }}</span>
              <div class="bars">
                @for (n of configs(); track n; let i = $index) {
                  <div [class]="'bar c' + (i % 4)" [style.width.%]="barWidth(r.configurations[n]?.reduction_percent)">
                    {{ fmt(r.configurations[n]?.reduction_percent, 1) }} %
                  </div>
                }
              </div>
            </div>
          }
        </div>

        @for (n of configs(); track n) {
          <h3>Detalle por semilla: {{ label(n) }}</h3>
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th>Semilla</th>
                  <th>V base</th><th>V SA</th><th>Reducción</th>
                  <th>U base</th><th>U SA</th>
                  <th>E base</th><th>E SA</th>
                  <th>Máx. base</th><th>Máx. SA</th>
                  <th>Conflictos duros</th><th>Terminó por</th>
                </tr>
              </thead>
              <tbody>
                @for (r of rows(); track r.seed) {
                  <tr>
                    <td>{{ r.seed }}</td>
                    <td>{{ r.baseline.windows }}</td>
                    <td>{{ r.configurations[n]?.windows }}</td>
                    <td>{{ fmt(r.configurations[n]?.reduction_percent) }} %</td>
                    <td>{{ r.baseline.U }}</td>
                    <td>{{ r.configurations[n]?.U }}</td>
                    <td>{{ r.baseline.E }}</td>
                    <td>{{ r.configurations[n]?.E }}</td>
                    <td>{{ r.baseline.max_classes }}</td>
                    <td>{{ r.configurations[n]?.max_classes }}</td>
                    <td>{{ r.configurations[n]?.hard_conflicts }}</td>
                    <td>{{ r.configurations[n]?.stopped_by }}</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }

        <h3>Carga diaria promedio por semilla</h3>
        <p class="muted">Estudiante-día según la cantidad de clases que tienen ese día (300 estudiantes × 5 días).</p>
        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th></th>
                @for (b of buckets; track b) {
                  <th>{{ b }} clases</th>
                }
              </tr>
            </thead>
            <tbody>
              @for (k of histKeys(); track k) {
                <tr>
                  <td>{{ k === 'baseline' ? 'Línea base' : label(k) }}</td>
                  @for (b of buckets; track b) {
                    <td>{{ fmt(c.mean_histogram[k][b], 1) }}</td>
                  }
                </tr>
              }
            </tbody>
          </table>
        </div>

        <h3>Semillas donde el SA queda peor que la línea base</h3>
        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th>Configuración</th><th>Ventanas</th><th>Días de una clase</th>
                <th>Exceso E</th><th>Máx. clases/día</th>
              </tr>
            </thead>
            <tbody>
              @for (w of worseRows(); track w[0]) {
                <tr>
                  <td>{{ label(w[0]) }}</td>
                  <td>{{ w[1].windows }} de {{ rows().length }}</td>
                  <td>{{ w[1].U }} de {{ rows().length }}</td>
                  <td>{{ w[1].E }} de {{ rows().length }}</td>
                  <td>{{ w[1].max_classes }} de {{ rows().length }}</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
        <p class="muted">
          Un valor distinto de 0 en E o en el máximo indica que, en esas semillas, el SA concentra más
          clases en un solo día que la línea base. V y U miden lo que el SA optimiza.
        </p>
      }
    </section>
  `,
  styles: [
    `
      .page { padding: 1rem; max-width: 1100px; margin: 0 auto; }
      .muted { opacity: 0.7; font-size: 0.9rem; }
      .error { color: #dc2626; }
      .picker { display: flex; flex-direction: column; gap: 0.25rem; max-width: 560px; margin: 1rem 0; }
      .picker select { padding: 0.4rem; }
      .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.75rem; margin: 1rem 0; }
      .card { border: 1px solid rgba(128, 128, 128, 0.4); border-radius: 8px; padding: 0.75rem; }
      .card-title { font-weight: 600; margin-bottom: 0.25rem; }
      .big { font-size: 1.7rem; font-weight: 700; }
      .legend { display: flex; gap: 1rem; flex-wrap: wrap; margin: 0.25rem 0 0.5rem; font-size: 0.9rem; }
      .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 0.3rem; }
      .chart-row { display: flex; align-items: center; gap: 0.5rem; margin: 0.25rem 0; }
      .seed { width: 48px; font-variant-numeric: tabular-nums; }
      .bars { flex: 1; display: flex; flex-direction: column; gap: 2px; }
      .bar { color: #fff; font-size: 0.75rem; padding: 1px 6px; border-radius: 3px; min-width: 56px; white-space: nowrap; }
      .c0 { background: #3b82f6; }
      .c1 { background: #f59e0b; }
      .c2 { background: #10b981; }
      .c3 { background: #a855f7; }
      .scroll { overflow-x: auto; }
      table { border-collapse: collapse; width: 100%; font-size: 0.85rem; }
      th, td { border: 1px solid rgba(128, 128, 128, 0.35); padding: 0.3rem 0.5rem; text-align: right; }
      th:first-child, td:first-child { text-align: left; }
      thead th { font-weight: 600; }
    `,
  ],
})
export class ExperimentsPageComponent implements OnInit {
  private http = inject(HttpClient);
  private base = localStorage.getItem('uctp_api_url') || 'http://localhost:3000/api/v1';

  buckets = BUCKETS;
  experiments = signal<ExperimentItem[]>([]);
  selected = signal('');
  compare = signal<any | null>(null);
  summary = signal<any | null>(null);
  loading = signal(false);
  error = signal('');

  rows = computed<any[]>(() => this.compare()?.rows ?? []);
  configs = computed<string[]>(() => Object.keys(this.rows()[0]?.configurations ?? {}));
  histKeys = computed<string[]>(() => Object.keys(this.compare()?.mean_histogram ?? {}));
  worseRows = computed(() => Object.entries<any>(this.compare()?.seeds_worse_than_baseline ?? {}));
  pBase = computed<number | null>(() => this.summary()?.wilcoxon?.baseline_vs_best?.p_value ?? null);
  pAD = computed<number | null>(() => this.summary()?.wilcoxon?.a_vs_d?.p_value ?? null);
  stats = computed(() =>
    this.configs().map((name) => {
      const vals: number[] = this.rows()
        .map((r) => r.configurations[name]?.reduction_percent)
        .filter((v: unknown): v is number => typeof v === 'number');
      const n = vals.length || 1;
      return {
        name,
        mean: vals.reduce((a, b) => a + b, 0) / n,
        min: vals.length ? Math.min(...vals) : NaN,
        max: vals.length ? Math.max(...vals) : NaN,
        below10: vals.filter((v) => v < 10).length,
      };
    }),
  );

  ngOnInit(): void {
    this.http.get<{ experiments: ExperimentItem[] }>(`${this.base}/experiments`).subscribe({
      next: (r) => {
        const list = r.experiments ?? [];
        this.experiments.set(list);
        const main = list.find((e) => e.seeds.length >= 10 && e.iterations >= 36000 && e.complete) ?? list[0];
        if (main) this.select(main.path);
      },
      error: () => this.error.set(`No se pudo contactar al backend (${this.base}). ¿Está corriendo?`),
    });
  }

  select(path: string): void {
    this.selected.set(path);
    this.loading.set(true);
    this.error.set('');
    this.compare.set(null);
    this.summary.set(null);
    const params = { path };
    this.http.get<any>(`${this.base}/experiments/summary`, { params }).subscribe({
      next: (s) => this.summary.set(s),
      error: () => this.error.set('No se pudo leer el resumen del experimento.'),
    });
    this.http.get<any>(`${this.base}/experiments/compare`, { params }).subscribe({
      next: (c) => {
        this.compare.set(c);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('No se pudo leer la comparación del experimento.');
        this.loading.set(false);
      },
    });
  }

  isTest(e: ExperimentItem): boolean {
    return e.seeds.length < 5 || e.iterations < 10000;
  }

  fmt(n: number | null | undefined, d = 2): string {
    return typeof n === 'number' && Number.isFinite(n) ? n.toFixed(d).replace('.', ',') : '–';
  }

  barWidth(v: number | null | undefined): number {
    return Math.max(0, Math.min(100, ((v ?? 0) / 60) * 100));
  }

  sigText(p: number | null | undefined): string {
    if (typeof p !== 'number') return 'sin datos';
    return p < 0.05 ? 'diferencia significativa (p < 0,05)' : 'sin diferencia significativa';
  }

  label(name: string): string {
    const known: Record<string, string> = {
      a_original: 'a · T0 = 100',
      b_calibrated: 'b · T0 calibrada',
      c_calibrated_l: 'c · T0 calibrada, L = 50×sesiones',
      d_calibrated_l10: 'd · T0 calibrada, L = 10×sesiones',
    };
    return known[name] ?? name;
  }
}