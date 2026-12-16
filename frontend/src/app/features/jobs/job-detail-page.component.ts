import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { EXIT_CODE_MEANINGS, JobRecord } from '../../core/models/uctp.models';
import { UctpApiService } from '../../core/services/uctp-api.service';

@Component({
  selector: 'app-job-detail-page',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <div class="page-header">
      <div>
        <h1>Trabajo <span class="mono">{{ job()?.id || jobId() }}</span></h1>
        <p>Monitoreo de progreso, verificación independiente, métricas agregadas y descarga de artefactos JSON.</p>
      </div>
      <div class="actions-row">
        <a routerLink="/jobs" class="btn btn-secondary">Historial</a>
        @if (job()?.state === 'running' || job()?.state === 'queued') {
          <button class="btn btn-danger" (click)="cancel()" [disabled]="cancelling()">
            {{ cancelling() ? 'Cancelando...' : 'Cancelar ejecución' }}
          </button>
        }
        @if (job() && (job()?.state === 'finished' || job()?.state === 'cancelled' || job()?.state === 'time_limit')) {
          <button class="btn btn-primary" (click)="verify()" [disabled]="verifying()">
            {{ verifying() ? 'Verificando...' : 'Verificar solución' }}
          </button>
        }
      </div>
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }

    @if (successMessage()) {
      <div class="alert alert-success">{{ successMessage() }}</div>
    }

    @if (job(); as current) {
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Estado</div>
          <div class="kpi-value">
            <span class="badge" [ngClass]="stateBadge(current.state)">{{ current.state }}</span>
          </div>
          <div class="kpi-sub">Tipo: {{ current.type }} | Seed: {{ current.seed }}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Código de salida</div>
          <div class="kpi-value mono">
            {{ current.exit_code !== null && current.exit_code !== undefined ? current.exit_code : '—' }}
          </div>
          <div class="kpi-sub">{{ exitMeaning(current.exit_code) }}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Instancia</div>
          <div class="kpi-value" style="font-size: 1rem;">
            <a [routerLink]="['/instances', current.instance_id]" class="mono">{{ current.instance_id }}</a>
          </div>
          <div class="kpi-sub">Inicio: {{ current.created_at | date:'short' }}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Factibilidad</div>
          <div class="kpi-value">
            @if (current.verifier_report) {
              <span class="badge" [ngClass]="current.verifier_report.feasible ? 'badge-success' : 'badge-danger'">
                {{ current.verifier_report.feasible ? 'FACTIBLE (0 conflictos)' : 'INFACTIBLE' }}
              </span>
            } @else {
              <span>Pendiente</span>
            }
          </div>
          <div class="kpi-sub">Conflictos duros: {{ current.verifier_report?.hard_conflicts ?? '—' }}</div>
        </div>
      </div>

      @if (current.error_message) {
        <div class="alert alert-error">
          <strong>Error del proceso:</strong> {{ current.error_message }}
        </div>
      }

      @if (current.progress; as prog) {
        <section class="card">
          <h2>Progreso en vivo (EstadoProgreso)</h2>
          <div style="margin-bottom: 0.9rem;">
            <div style="display: flex; justify-content: space-between; font-size: 0.86rem; margin-bottom: 0.35rem;">
              <span>Iteración {{ prog.iteration | number }} / {{ prog.total_iteraciones | number }}</span>
              <span class="mono">{{ progressPercent() }}%</span>
            </div>
            <div style="height: 12px; background: #e2e8f0; border-radius: 999px; overflow: hidden;">
              <div
                style="height: 100%; background: var(--primary); transition: width 0.25s ease;"
                [style.width.%]="progressPercent()"
              ></div>
            </div>
          </div>

          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Iteración</th>
                  <th>Costo actual</th>
                  <th>Mejor costo</th>
                  <th>Temperatura</th>
                  <th>Segundos</th>
                  <th>Última actualización</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td class="mono">{{ prog.iteration | number }} / {{ prog.total_iteraciones | number }}</td>
                  <td class="mono">{{ prog.costo_actual | number:'1.1-2' }}</td>
                  <td class="mono"><strong>{{ prog.mejor_costo | number:'1.1-2' }}</strong></td>
                  <td class="mono">{{ prog.temperatura | number:'1.2-4' }}</td>
                  <td class="mono">{{ prog.segundos_transcurridos | number:'1.1-1' }} s</td>
                  <td>{{ prog.updated_at | date:'mediumTime' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      }

      @if (current.verifier_report; as rep) {
        <section class="card">
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 1rem; margin-bottom: 0.75rem;">
            <h2 style="margin: 0;">Resultado agregado del verificador</h2>
            <a [routerLink]="['/students']" [queryParams]="{ jobId: current.id }" class="btn btn-secondary btn-sm">
              Ver calendario por estudiante
            </a>
          </div>

          <div class="kpi-grid" style="margin-bottom: 0.75rem;">
            <div class="kpi-card">
              <div class="kpi-label">Ventanas totales (V)</div>
              <div class="kpi-value">{{ rep.windows.total }}</div>
              <div class="kpi-sub">Promedio diario: {{ rep.windows.daily_average_per_student | number:'1.2-2' }}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Días con 1 clase (U)</div>
              <div class="kpi-value">{{ rep.daily_load?.U ?? '—' }}</div>
              <div class="kpi-sub">Est. con 1 bloque: {{ rep.windows.students_with_one_block_on_at_least_one_day }}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Exceso sobre tope (E)</div>
              <div class="kpi-value">{{ rep.daily_load?.E ?? '—' }}</div>
              <div class="kpi-sub">Tope diario: {{ rep.daily_load?.tope_diario ?? 4 }}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-label">Máx. clases/día</div>
              <div class="kpi-value">{{ rep.daily_load?.maximum_classes_per_student_day ?? '—' }}</div>
              <div class="kpi-sub">Conflictos duros: {{ rep.hard_conflicts }}</div>
            </div>
          </div>

          @if (rep.issues.length) {
            <div class="alert alert-warning">
              <strong>Observaciones:</strong> {{ rep.issues.join(' | ') }}
            </div>
          }
        </section>
      }

      <section class="card">
        <h2>Artefactos JSON descargables</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Archivo</th>
                <th>Tamaño</th>
                <th>Acción</th>
              </tr>
            </thead>
            <tbody>
              @for (art of current.artifacts || []; track art.name) {
                <tr>
                  <td class="mono">{{ art.name }}</td>
                  <td>{{ art.size_bytes ? (art.size_bytes / 1024 | number:'1.1-1') + ' KB' : '—' }}</td>
                  <td>
                    <button class="btn btn-secondary btn-sm" (click)="download(art.name)">
                      Descargar JSON
                    </button>
                  </td>
                </tr>
              } @empty {
                <tr>
                  <td colspan="3">No hay artefactos generados aún.</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    }
  `,
})
export class JobDetailPageComponent implements OnInit, OnDestroy {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(UctpApiService);

  jobId = signal<string>('');
  job = signal<JobRecord | null>(null);
  error = signal<string | null>(null);
  successMessage = signal<string | null>(null);
  cancelling = signal(false);
  verifying = signal(false);

  private pollHandle: ReturnType<typeof setInterval> | null = null;

  progressPercent = computed(() => {
    const p = this.job()?.progress;
    if (!p || !p.total_iteraciones) return 0;
    return Math.min(100, Math.round((p.iteration / p.total_iteraciones) * 100));
  });

  ngOnInit(): void {
    this.jobId.set(this.route.snapshot.paramMap.get('id') || '');
    this.refreshJob();
    this.pollHandle = setInterval(() => {
      const state = this.job()?.state;
      if (state === 'queued' || state === 'running') {
        this.refreshJob();
      }
    }, 800);
  }

  ngOnDestroy(): void {
    if (this.pollHandle) {
      clearInterval(this.pollHandle);
      this.pollHandle = null;
    }
  }

  refreshJob(): void {
    this.api.getJob(this.jobId()).subscribe({
      next: (record) => this.job.set(record),
      error: (err) => this.error.set(err?.message || 'No se pudo cargar el trabajo'),
    });
  }

  cancel(): void {
    this.error.set(null);
    this.successMessage.set(null);
    this.cancelling.set(true);
    this.api.cancelJob(this.jobId()).subscribe({
      next: (updated) => {
        this.cancelling.set(false);
        this.job.set(updated);
        this.successMessage.set('Ejecución cancelada (código 5). Se conservó la mejor solución válida.');
      },
      error: (err) => {
        this.cancelling.set(false);
        this.error.set(err?.error?.message || err?.message || 'Error al cancelar');
      },
    });
  }

  verify(): void {
    this.error.set(null);
    this.successMessage.set(null);
    this.verifying.set(true);
    this.api.verifyJob(this.jobId()).subscribe({
      next: (rep) => {
        this.verifying.set(false);
        this.refreshJob();
        const statusText = rep.feasible ? 'FACTIBLE' : 'INFACTIBLE';
        this.successMessage.set(
          `Verificación ejecutada (${new Date().toLocaleTimeString()}): ${statusText} — ` +
            `${rep.hard_conflicts} conflictos duros, V=${rep.windows.total}, ` +
            `U=${rep.daily_load?.U ?? '—'}, E=${rep.daily_load?.E ?? '—'}.`
        );
      },
      error: (err) => {
        this.verifying.set(false);
        this.error.set(err?.error?.message || err?.message || 'Error al verificar');
      },
    });
  }

  download(name: string): void {
    this.api.downloadArtifact(this.jobId(), name);
  }

  exitMeaning(code?: number | null): string {
    if (code === null || code === undefined) return 'En ejecución';
    return EXIT_CODE_MEANINGS[code] ?? 'Código desconocido';
  }

  stateBadge(state: string): string {
    switch (state) {
      case 'finished':
        return 'badge-success';
      case 'running':
      case 'queued':
        return 'badge-info';
      case 'cancelled':
      case 'time_limit':
        return 'badge-warning';
      case 'failed':
        return 'badge-danger';
      default:
        return 'badge-neutral';
    }
  }
}
