import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { InstanceRecord, JobRecord } from '../../core/models/uctp.models';
import { UctpApiService } from '../../core/services/uctp-api.service';

@Component({
  selector: 'app-instance-detail-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="page-header">
      <div>
        <h1>Instancia <span class="mono">{{ instance()?.id || id() }}</span></h1>
        <p>Configura y lanza trabajos de Línea Base voraz y Simulated Annealing sobre esta instancia.</p>
      </div>
      <a routerLink="/instances" class="btn btn-secondary">Volver a instancias</a>
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }

    @if (instance(); as inst) {
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Perfil</div>
          <div class="kpi-value">{{ inst.profile }}</div>
          <div class="kpi-sub">Semilla {{ inst.seed }}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Estudiantes</div>
          <div class="kpi-value">{{ inst.students_count }}</div>
          <div class="kpi-sub">{{ inst.sections_count }} secciones</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Docentes / Salas</div>
          <div class="kpi-value">{{ inst.teachers_count }} / {{ inst.rooms_count }}</div>
          <div class="kpi-sub">{{ inst.sessions_count }} sesiones</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Malla</div>
          <div class="kpi-value" style="font-size: 0.95rem; word-break: break-all;">{{ inst.grid }}</div>
          <div class="kpi-sub mono" *ngIf="inst.instance_sha256">
            SHA: {{ inst.instance_sha256.slice(0, 12) }}...
          </div>
        </div>
      </div>

      <div class="grid-2">
        <section class="card">
          <h2>1. Ejecutar Línea Base (voraz)</h2>
          <p style="font-size: 0.86rem; color: var(--text-muted); margin-top: 0;">
            Construye una solución inicial factible independiente para usar como referencia y punto de partida de SA.
          </p>
          <form (ngSubmit)="launchBaseline()" class="form-grid">
            <div class="field">
              <label for="baseSeed">Semilla línea base</label>
              <input id="baseSeed" type="number" [(ngModel)]="baselineSeed" name="baselineSeed" required />
            </div>
            <div class="field" style="justify-content: flex-end;">
              <button class="btn btn-primary" type="submit" [disabled]="launchingBaseline()">
                {{ launchingBaseline() ? 'Ejecutando...' : 'Ejecutar línea base' }}
              </button>
            </div>
          </form>
        </section>

        <section class="card">
          <h2>2. Ejecutar Simulated Annealing (SA)</h2>
          <form (ngSubmit)="launchSa()" class="form-grid">
            <div class="field">
              <label for="initialSol">Solución inicial (Línea base)</label>
              <select id="initialSol" [(ngModel)]="initialSolutionId" name="initialSolutionId">
                <option value="">Automática / testigo</option>
                @for (b of baselineJobs(); track b.id) {
                  <option [value]="b.id">{{ b.id }} (seed {{ b.seed }})</option>
                }
              </select>
            </div>
            <div class="field">
              <label for="saSeed">Semilla SA</label>
              <input id="saSeed" type="number" [(ngModel)]="saSeed" name="saSeed" required />
            </div>
            <div class="field">
              <label for="iterations">Iteraciones</label>
              <input id="iterations" type="number" min="1" [(ngModel)]="iterations" name="iterations" required />
            </div>
            <div class="field">
              <label for="seconds">Tope segundos</label>
              <input id="seconds" type="number" min="1" [(ngModel)]="maximumSeconds" name="maximumSeconds" required />
            </div>
            <div class="field">
              <label for="w">Peso U (w)</label>
              <input id="w" type="number" min="0" step="0.5" [(ngModel)]="w" name="w" required />
            </div>
            <div class="field">
              <label for="p">Peso E (p)</label>
              <input id="p" type="number" min="0" step="0.5" [(ngModel)]="p" name="p" required />
            </div>
            <div class="field">
              <label for="tope">Tope diario</label>
              <input id="tope" type="number" min="1" [(ngModel)]="topeDiario" name="topeDiario" required />
            </div>
            <div class="field">
              <label for="audit">Audit every</label>
              <input id="audit" type="number" min="0" [(ngModel)]="auditEvery" name="auditEvery" required />
            </div>
            <div class="field" style="grid-column: 1 / -1;">
              <button class="btn btn-primary" type="submit" [disabled]="launchingSa()">
                {{ launchingSa() ? 'Lanzando SA...' : 'Ejecutar SA' }}
              </button>
            </div>
          </form>
        </section>
      </div>

      <section class="card">
        <h2>Trabajos de esta instancia ({{ instanceJobs().length }})</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Job ID</th>
                <th>Tipo</th>
                <th>Estado</th>
                <th>Semilla</th>
                <th>Ventanas (V)</th>
                <th>Conflictos</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              @for (job of instanceJobs(); track job.id) {
                <tr>
                  <td class="mono">{{ job.id }}</td>
                  <td>{{ job.type }}</td>
                  <td>
                    <span class="badge" [ngClass]="stateBadge(job.state)">{{ job.state }}</span>
                  </td>
                  <td class="mono">{{ job.seed }}</td>
                  <td>{{ job.verifier_report?.windows?.total ?? '—' }}</td>
                  <td>{{ job.verifier_report?.hard_conflicts ?? '—' }}</td>
                  <td>
                    <a [routerLink]="['/jobs', job.id]" class="btn btn-secondary btn-sm">Ver detalle</a>
                  </td>
                </tr>
              } @empty {
                <tr>
                  <td colspan="7">Aún no hay trabajos ejecutados para esta instancia.</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    }
  `,
})
export class InstanceDetailPageComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(UctpApiService);

  id = signal<string>('');
  instance = signal<InstanceRecord | null>(null);
  allJobs = signal<JobRecord[]>([]);
  error = signal<string | null>(null);

  launchingBaseline = signal(false);
  launchingSa = signal(false);

  baselineSeed = 2027;
  initialSolutionId = '';
  saSeed = 101;
  iterations = 36000;
  maximumSeconds = 180;
  w = 2;
  p = 3;
  topeDiario = 4;
  auditEvery = 500;

  instanceJobs = computed(() =>
    this.allJobs().filter((j) => j.instance_id === this.id())
  );

  baselineJobs = computed(() =>
    this.instanceJobs().filter((j) => j.type === 'baseline' && j.state === 'finished')
  );

  ngOnInit(): void {
    const instanceId = this.route.snapshot.paramMap.get('id') || '';
    this.id.set(instanceId);
    this.loadData();
  }

  loadData(): void {
    this.api.getInstance(this.id()).subscribe({
      next: (inst) => {
        this.instance.set(inst);
        this.baselineSeed = inst.seed;
      },
      error: (err) => this.error.set(err?.message || 'Error al cargar la instancia'),
    });

    this.api.listJobs().subscribe({
      next: (jobs) => {
        this.allJobs.set(jobs);
        const firstBaseline = jobs.find(
          (j) => j.instance_id === this.id() && j.type === 'baseline' && j.state === 'finished'
        );
        if (firstBaseline && !this.initialSolutionId) {
          this.initialSolutionId = firstBaseline.id;
        }
      },
    });
  }

  launchBaseline(): void {
    this.error.set(null);
    this.launchingBaseline.set(true);
    this.api
      .createBaselineJob({
        instance_id: this.id(),
        seed: Number(this.baselineSeed),
      })
      .subscribe({
        next: (job) => {
          this.launchingBaseline.set(false);
          this.router.navigate(['/jobs', job.id]);
        },
        error: (err) => {
          this.launchingBaseline.set(false);
          this.error.set(err?.error?.message || err?.message || 'Error al lanzar línea base');
        },
      });
  }

  launchSa(): void {
    this.error.set(null);
    this.launchingSa.set(true);
    this.api
      .createSaJob({
        instance_id: this.id(),
        initial_solution_id: this.initialSolutionId || undefined,
        seed: Number(this.saSeed),
        iterations: Number(this.iterations),
        maximum_seconds: Number(this.maximumSeconds),
        w: Number(this.w),
        p: Number(this.p),
        tope_diario: Number(this.topeDiario),
        audit_every: Number(this.auditEvery),
      })
      .subscribe({
        next: (job) => {
          this.launchingSa.set(false);
          this.router.navigate(['/jobs', job.id]);
        },
        error: (err) => {
          this.launchingSa.set(false);
          this.error.set(err?.error?.message || err?.message || 'Error al lanzar SA');
        },
      });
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
