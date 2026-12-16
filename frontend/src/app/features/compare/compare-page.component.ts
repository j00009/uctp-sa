import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Comparacion, InstanceRecord, JobRecord } from '../../core/models/uctp.models';
import { UctpApiService } from '../../core/services/uctp-api.service';

@Component({
  selector: 'app-compare-page',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="page-header">
      <div>
        <h1>Comparación antes / después</h1>
        <p>Compara Línea Base vs Simulated Annealing usando los reportes verificados (sin recalcular métricas en Angular).</p>
      </div>
      @if (result(); as res) {
        <button class="btn btn-secondary" (click)="downloadComparison(res)">
          Descargar comparison.json
        </button>
      }
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }

    <section class="card">
      <h2>Seleccionar trabajos a comparar</h2>
      <form (ngSubmit)="runCompare()" class="form-grid">
        <div class="field">
          <label for="cmpInst">Instancia</label>
          <select
            id="cmpInst"
            [ngModel]="instanceId()"
            name="instanceId"
            (ngModelChange)="onInstanceChange($event)"
          >
            @for (inst of instances(); track inst.id) {
              <option [value]="inst.id">{{ inst.id }} ({{ inst.profile }}, seed {{ inst.seed }})</option>
            }
          </select>
        </div>

        <div class="field">
          <label for="cmpBase">Trabajo Línea Base</label>
          <select
            id="cmpBase"
            [ngModel]="baselineJobId()"
            name="baselineJobId"
            (ngModelChange)="baselineJobId.set($event)"
          >
            @if (!baselineOptions().length) {
              <option value="">Sin trabajos baseline en esta instancia</option>
            }
            @for (b of baselineOptions(); track b.id) {
              <option [value]="b.id">{{ b.id }} (V={{ b.verifier_report?.windows?.total ?? '?' }})</option>
            }
          </select>
        </div>

        <div class="field">
          <label for="cmpSa">Trabajo SA optimizado</label>
          <select
            id="cmpSa"
            [ngModel]="optimizedJobId()"
            name="optimizedJobId"
            (ngModelChange)="optimizedJobId.set($event)"
          >
            @if (!saOptions().length) {
              <option value="">Sin trabajos SA en esta instancia</option>
            }
            @for (s of saOptions(); track s.id) {
              <option [value]="s.id">{{ s.id }} ({{ s.state }}, V={{ s.verifier_report?.windows?.total ?? '?' }})</option>
            }
          </select>
        </div>

        <div class="field" style="justify-content: flex-end;">
          <button
            class="btn btn-primary"
            type="submit"
            [disabled]="loading() || !baselineJobId() || !optimizedJobId()"
          >
            {{ loading() ? 'Comparando...' : 'Comparar soluciones' }}
          </button>
        </div>
      </form>
      @if (instanceId() && (!baselineOptions().length || !saOptions().length)) {
        <div class="alert alert-warning" style="margin-top: 0.9rem; margin-bottom: 0;">
          Esta instancia necesita al menos un trabajo <strong>baseline</strong> y un trabajo <strong>sa</strong> para poder compararlos.
        </div>
      }
    </section>

    @if (result(); as r) {
      @if (r.comparison.warning) {
        <div class="alert alert-warning">
          <strong>Advertencia:</strong> {{ r.comparison.warning }}
        </div>
      }

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Reducción de ventanas</div>
          <div class="kpi-value" style="color: var(--success);">
            -{{ r.comparison.reduccion_absoluta }} ({{ r.comparison.porcentaje_reduccion | number:'1.2-2' }}%)
          </div>
          <div class="kpi-sub">
            <span class="badge" [ngClass]="r.comparison.veredicto_10_por_ciento ? 'badge-success' : 'badge-warning'">
              {{ r.comparison.veredicto_10_por_ciento ? 'Cumple meta >= 10%' : 'Bajo meta 10%' }}
            </span>
          </div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Ventanas (V)</div>
          <div class="kpi-value">{{ r.comparison.V }} -> {{ r.comparison.V_optimized }}</div>
          <div class="kpi-sub">Promedio diario base: {{ r.comparison.promedio_diario | number:'1.2-2' }}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Días con 1 clase (U)</div>
          <div class="kpi-value">{{ r.comparison.U }} -> {{ r.comparison.U_optimized }}</div>
          <div class="kpi-sub">Peso w = {{ r.comparison.parametros.w }}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Exceso sobre tope (E)</div>
          <div class="kpi-value">{{ r.comparison.E }} -> {{ r.comparison.E_optimized }}</div>
          <div class="kpi-sub">Tope diario: {{ r.comparison.parametros.tope_diario }} (p = {{ r.comparison.parametros.p }})</div>
        </div>
      </div>

      <div class="grid-2">
        <section class="card">
          <h2>Gráfico comparativo: Línea Base vs SA</h2>
          <div style="display: flex; flex-direction: column; gap: 1rem;">
            @for (bar of chartBars(); track bar.label) {
              <div>
                <div style="display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 0.25rem;">
                  <strong>{{ bar.label }}</strong>
                  <span class="mono">Base: {{ bar.before }} | SA: {{ bar.after }}</span>
                </div>
                <div style="display: flex; flex-direction: column; gap: 0.3rem;">
                  <div style="display: flex; align-items: center; gap: 0.5rem;">
                    <span style="width: 44px; font-size: 0.75rem; color: var(--text-muted);">Base</span>
                    <div style="flex: 1; background: #e2e8f0; border-radius: 4px; height: 14px; overflow: hidden;">
                      <div style="height: 100%; background: #64748b;" [style.width.%]="bar.beforePct"></div>
                    </div>
                  </div>
                  <div style="display: flex; align-items: center; gap: 0.5rem;">
                    <span style="width: 44px; font-size: 0.75rem; color: var(--primary); font-weight: 600;">SA</span>
                    <div style="flex: 1; background: #e2e8f0; border-radius: 4px; height: 14px; overflow: hidden;">
                      <div style="height: 100%; background: var(--primary);" [style.width.%]="bar.afterPct"></div>
                    </div>
                  </div>
                </div>
              </div>
            }
          </div>
        </section>

        <section class="card">
          <h2>Impacto por estudiante ({{ r.comparison.students }} estudiantes)</h2>
          <div class="kpi-grid" style="grid-template-columns: repeat(3, 1fr); margin-bottom: 1rem;">
            <div class="kpi-card" style="box-shadow: none; background: var(--success-soft);">
              <div class="kpi-label" style="color: var(--success);">Mejoran</div>
              <div class="kpi-value" style="color: var(--success);">{{ r.comparison.students_improved }}</div>
            </div>
            <div class="kpi-card" style="box-shadow: none; background: var(--surface-muted);">
              <div class="kpi-label">Iguales</div>
              <div class="kpi-value">{{ r.comparison.students_equal }}</div>
            </div>
            <div class="kpi-card" style="box-shadow: none; background: var(--danger-soft);">
              <div class="kpi-label" style="color: var(--danger);">Empeoran</div>
              <div class="kpi-value" style="color: var(--danger);">{{ r.comparison.students_worsened }}</div>
            </div>
          </div>

          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Métrica</th>
                  <th>Línea Base</th>
                  <th>SA Optimizado</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Conflictos duros</td>
                  <td>{{ r.baseline.hard_conflicts }}</td>
                  <td>{{ r.optimized.hard_conflicts }}</td>
                </tr>
                <tr>
                  <td>Promedio diario ventanas/est.</td>
                  <td>{{ r.baseline.daily_average_per_student | number:'1.2-2' }}</td>
                  <td>{{ r.optimized.daily_average_per_student | number:'1.2-2' }}</td>
                </tr>
                <tr>
                  <td>Máximo clases en un día</td>
                  <td>{{ r.baseline.maximum_classes_per_day }}</td>
                  <td>{{ r.optimized.maximum_classes_per_day }}</td>
                </tr>
                <tr>
                  <td>Delta promedio ventanas</td>
                  <td colspan="2" class="mono">{{ r.comparison.estudiantes.ventanas.delta_promedio | number:'1.2-2' }} (mediana {{ r.comparison.estudiantes.ventanas.mediana }})</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section class="card">
        <h2>Top estudiantes más perjudicados (costo individual)</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Estudiante</th>
                <th>Ventanas antes</th>
                <th>Ventanas después</th>
                <th>Costo antes</th>
                <th>Costo después</th>
                <th>Delta costo</th>
              </tr>
            </thead>
            <tbody>
              @for (row of r.comparison.estudiantes['10_mas_perjudicados']; track row.id) {
                <tr>
                  <td class="mono">{{ row.id }}</td>
                  <td>{{ row.ventanas_antes }}</td>
                  <td>{{ row.ventanas_despues }}</td>
                  <td>{{ row.costo_antes }}</td>
                  <td>{{ row.costo_despues }}</td>
                  <td>
                    <span class="badge" [ngClass]="row.delta_costo > 0 ? 'badge-danger' : 'badge-neutral'">
                      {{ row.delta_costo > 0 ? '+' + row.delta_costo : row.delta_costo }}
                    </span>
                  </td>
                </tr>
              } @empty {
                <tr>
                  <td colspan="6">Sin datos por estudiante en esta comparación.</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    }
  `,
})
export class ComparePageComponent implements OnInit {
  private readonly api = inject(UctpApiService);

  instances = signal<InstanceRecord[]>([]);
  jobs = signal<JobRecord[]>([]);
  result = signal<Comparacion | null>(null);
  loading = signal(false);
  error = signal<string | null>(null);

  instanceId = signal('');
  baselineJobId = signal('');
  optimizedJobId = signal('');

  baselineOptions = computed(() =>
    this.jobs().filter((j) => j.instance_id === this.instanceId() && j.type === 'baseline')
  );

  saOptions = computed(() =>
    this.jobs().filter((j) => j.instance_id === this.instanceId() && j.type === 'sa')
  );

  chartBars = computed(() => {
    const r = this.result();
    if (!r) return [];
    const items = [
      { label: 'Ventanas totales (V)', before: r.comparison.V, after: r.comparison.V_optimized },
      { label: 'Días con 1 clase (U)', before: r.comparison.U, after: r.comparison.U_optimized },
      { label: 'Exceso sobre tope (E)', before: r.comparison.E, after: r.comparison.E_optimized },
    ];
    return items.map((item) => {
      const maxVal = Math.max(1, item.before, item.after);
      return {
        ...item,
        beforePct: Math.round((item.before / maxVal) * 100),
        afterPct: Math.round((item.after / maxVal) * 100),
      };
    });
  });

  ngOnInit(): void {
    this.api.listInstances().subscribe((insts) => {
      this.instances.set(insts);
      if (insts.length && !this.instanceId()) {
        this.instanceId.set(insts[0].id);
      }
      this.api.listJobs().subscribe((jobs) => {
        this.jobs.set(jobs);
        this.onInstanceChange(this.instanceId());
      });
    });
  }

  onInstanceChange(newInstanceId: string): void {
    this.instanceId.set(newInstanceId);
    const base = this.baselineOptions()[0];
    const sa = this.saOptions()[0];
    this.baselineJobId.set(base?.id ?? '');
    this.optimizedJobId.set(sa?.id ?? '');
    if (this.baselineJobId() && this.optimizedJobId()) {
      this.runCompare();
    } else {
      this.result.set(null);
    }
  }

  runCompare(): void {
    const inst = this.instanceId();
    const base = this.baselineJobId();
    const opt = this.optimizedJobId();
    if (!inst || !base || !opt) return;
    this.error.set(null);
    this.loading.set(true);
    this.api
      .compareJobs({
        instance_id: inst,
        baseline_job_id: base,
        optimized_job_id: opt,
      })
      .subscribe({
        next: (cmp) => {
          this.loading.set(false);
          this.result.set(cmp);
        },
        error: (err) => {
          this.loading.set(false);
          this.error.set(err?.error?.message || err?.message || 'Error al comparar trabajos');
        },
      });
  }

  downloadComparison(res: Comparacion): void {
    this.api.triggerJsonDownload('comparison.json', res);
  }
}
