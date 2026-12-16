import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { EXIT_CODE_MEANINGS, JobRecord } from '../../core/models/uctp.models';
import { UctpApiService } from '../../core/services/uctp-api.service';

@Component({
  selector: 'app-jobs-list-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="page-header">
      <div>
        <h1>Historial de ejecuciones</h1>
        <p>Consulta todos los trabajos de Línea Base y Simulated Annealing, su estado y sus códigos de salida.</p>
      </div>
      <button class="btn btn-secondary" (click)="loadJobs()">Actualizar</button>
    </div>

    <section class="card">
      <div class="form-grid" style="margin-bottom: 1rem;">
        <div class="field">
          <label for="typeFilter">Filtrar por tipo</label>
          <select id="typeFilter" [(ngModel)]="typeFilter" name="typeFilter">
            <option value="all">Todos</option>
            <option value="baseline">baseline</option>
            <option value="sa">sa</option>
          </select>
        </div>
        <div class="field">
          <label for="stateFilter">Filtrar por estado</label>
          <select id="stateFilter" [(ngModel)]="stateFilter" name="stateFilter">
            <option value="all">Todos</option>
            <option value="queued">queued</option>
            <option value="running">running</option>
            <option value="finished">finished</option>
            <option value="cancelled">cancelled</option>
            <option value="time_limit">time_limit</option>
            <option value="failed">failed</option>
          </select>
        </div>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Job ID</th>
              <th>Tipo</th>
              <th>Instancia</th>
              <th>Estado</th>
              <th>Código salida</th>
              <th>Semilla</th>
              <th>V (ventanas)</th>
              <th>Conflictos</th>
              <th>Actualizado</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            @for (job of filteredJobs(); track job.id) {
              <tr>
                <td class="mono">{{ job.id }}</td>
                <td><span class="badge badge-neutral">{{ job.type }}</span></td>
                <td class="mono">
                  <a [routerLink]="['/instances', job.instance_id]">{{ job.instance_id }}</a>
                </td>
                <td>
                  <span class="badge" [ngClass]="stateBadge(job.state)">{{ job.state }}</span>
                </td>
                <td class="mono" [title]="exitMeaning(job.exit_code)">
                  {{ job.exit_code !== null && job.exit_code !== undefined ? job.exit_code : '—' }}
                </td>
                <td class="mono">{{ job.seed }}</td>
                <td>{{ job.verifier_report?.windows?.total ?? '—' }}</td>
                <td>{{ job.verifier_report?.hard_conflicts ?? '—' }}</td>
                <td>{{ job.updated_at | date:'short' }}</td>
                <td class="actions-row">
                  <a [routerLink]="['/jobs', job.id]" class="btn btn-secondary btn-sm">Detalle</a>
                  @if (job.student_report) {
                    <a [routerLink]="['/students']" [queryParams]="{ jobId: job.id }" class="btn btn-secondary btn-sm">
                      Estudiantes
                    </a>
                  }
                </td>
              </tr>
            } @empty {
              <tr>
                <td colspan="10">No hay trabajos que coincidan con el filtro.</td>
              </tr>
            }
          </tbody>
        </table>
      </div>
    </section>
  `,
})
export class JobsListPageComponent implements OnInit {
  private readonly api = inject(UctpApiService);

  jobs = signal<JobRecord[]>([]);
  typeFilter = 'all';
  stateFilter = 'all';

  filteredJobs = computed(() =>
    this.jobs().filter((job) => {
      const okType = this.typeFilter === 'all' || job.type === this.typeFilter;
      const okState = this.stateFilter === 'all' || job.state === this.stateFilter;
      return okType && okState;
    })
  );

  ngOnInit(): void {
    this.loadJobs();
  }

  loadJobs(): void {
    this.api.listJobs().subscribe({
      next: (list) => this.jobs.set(list),
    });
  }

  exitMeaning(code?: number | null): string {
    if (code === null || code === undefined) return 'En curso o pendiente';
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
