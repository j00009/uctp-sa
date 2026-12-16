import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { UCTM_BLOCKS, UCTM_DAYS } from '../../core/constants/uctm-grid';
import {
  JobRecord,
  ReporteEstudiantes,
  StudentBlockEntry,
  StudentDay,
  StudentReport,
} from '../../core/models/uctp.models';
import { UctpApiService } from '../../core/services/uctp-api.service';

@Component({
  selector: 'app-students-page',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="page-header">
      <div>
        <h1>Visualización por estudiante</h1>
        <p>Horario semanal de lunes a viernes, bloques ocupados, sección, sala y ventanas por estudiante.</p>
      </div>
      @if (report(); as rep) {
        <button class="btn btn-secondary" (click)="downloadReport(rep)">
          Descargar reporte estudiantes JSON
        </button>
      }
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }

    <section class="card">
      <form (ngSubmit)="searchAndLoad()" class="form-grid">
        <div class="field">
          <label for="jobSel">Trabajo / Solución</label>
          <select
            id="jobSel"
            [ngModel]="selectedJobId()"
            name="selectedJobId"
            (ngModelChange)="onJobChange($event)"
          >
            @for (j of jobs(); track j.id) {
              <option [value]="j.id">{{ j.id }} ({{ j.type }}, seed {{ j.seed }})</option>
            }
          </select>
        </div>

        <div class="field">
          <label for="searchStu">Buscar estudiante</label>
          <input
            id="searchStu"
            type="text"
            [ngModel]="searchTerm()"
            name="searchTerm"
            (ngModelChange)="searchTerm.set($event)"
            placeholder="Ej: EST0001"
          />
        </div>

        <div class="field" style="justify-content: flex-end;">
          <div class="actions-row">
            <button class="btn btn-primary" type="submit">Buscar y cargar</button>
            @if (searchTerm()) {
              <button class="btn btn-secondary" type="button" (click)="clearSearch()">Limpiar</button>
            }
          </div>
        </div>
      </form>
    </section>

    @if (selectedStudent(); as stu) {
      <section class="card">
        <div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.75rem; margin-bottom: 1rem;">
          <h2 style="margin: 0;">Horario semanal — <span class="mono">{{ stu.id }}</span></h2>
          <div class="actions-row">
            <span class="badge badge-info">Ventanas totales: {{ stu.ventanas_total }}</span>
            <span class="badge badge-neutral">Días con 1 clase: {{ stu.dias_con_una_clase }}</span>
            <span class="badge" [ngClass]="stu.exceso_sobre_tope > 0 ? 'badge-warning' : 'badge-success'">
              Exceso sobre tope: {{ stu.exceso_sobre_tope }}
            </span>
            <span class="badge badge-neutral">Máx. clases/día: {{ stu.max_clases_dia }}</span>
          </div>
        </div>

        <div class="table-wrap" style="margin-bottom: 1rem;">
          <table>
            <thead>
              <tr>
                <th>Bloque</th>
                @for (day of days; track day) {
                  <th>
                    {{ day }}
                    <div style="font-weight: 400; text-transform: none; font-size: 0.72rem;">
                      {{ dayData(stu, day)?.n_clases ?? 0 }} clases · {{ dayData(stu, day)?.ventanas ?? 0 }} vent.
                    </div>
                  </th>
                }
              </tr>
            </thead>
            <tbody>
              @for (blk of blocks; track blk.id) {
                <tr>
                  <td class="mono">
                    <strong>{{ blk.id }}</strong>
                    <div style="font-size: 0.72rem; color: var(--text-muted);">{{ blk.start }}–{{ blk.end }}</div>
                  </td>
                  @for (day of days; track day) {
                    <td>
                      @if (findEntry(stu, day, blk.id); as entry) {
                        <div style="background: var(--primary-soft); border-left: 3px solid var(--primary); padding: 0.35rem 0.5rem; border-radius: 4px;">
                          <div class="mono" style="font-weight: 700; color: var(--primary);">
                            {{ entrySection(entry) }}
                          </div>
                          <div style="font-size: 0.76rem; color: var(--text-muted);">
                            Sala: {{ entryRoom(entry) }}
                          </div>
                        </div>
                      } @else {
                        <span style="color: #cbd5e1;">—</span>
                      }
                    </td>
                  }
                </tr>
              }
            </tbody>
          </table>
        </div>

        <h3>Detalle diario</h3>
        <div class="grid-2" style="grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0.75rem;">
          @for (day of days; track day) {
            <div style="border: 1px solid var(--border); border-radius: 8px; padding: 0.75rem; background: var(--surface-muted);">
              <div style="display: flex; justify-content: space-between; margin-bottom: 0.4rem;">
                <strong>{{ day }}</strong>
                <span class="mono" style="font-size: 0.78rem;">
                  {{ dayData(stu, day)?.n_clases ?? 0 }} cl. / {{ dayData(stu, day)?.ventanas ?? 0 }} v.
                </span>
              </div>
              @for (entry of dayData(stu, day)?.bloques_ocupados || []; track $index) {
                <div style="font-size: 0.8rem; padding: 0.2rem 0; border-top: 1px dashed var(--border);">
                  <span class="mono"><strong>{{ entryBlock(entry) }}</strong></span>
                  · {{ entrySection(entry) }} ({{ entryRoom(entry) }})
                </div>
              } @empty {
                <div style="font-size: 0.8rem; color: var(--text-muted);">Sin clases</div>
              }
            </div>
          }
        </div>
      </section>
    }

    <section class="card">
      <h2>Resumen por estudiante ({{ filteredStudents().length }})</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Estudiante</th>
              @for (day of days; track day) {
                <th>{{ day }}</th>
              }
              <th>Ventanas</th>
              <th>1 clase</th>
              <th>Exceso</th>
              <th>Acción</th>
            </tr>
          </thead>
          <tbody>
            @for (stu of filteredStudents(); track stu.id) {
              <tr [style.background]="selectedStudent()?.id === stu.id ? '#eff6ff' : ''">
                <td class="mono"><strong>{{ stu.id }}</strong></td>
                @for (day of days; track day) {
                  <td class="mono">{{ formatDaySummary(stu, day) }}</td>
                }
                <td><strong>{{ stu.ventanas_total }}</strong></td>
                <td>{{ stu.dias_con_una_clase }}</td>
                <td>{{ stu.exceso_sobre_tope }}</td>
                <td>
                  <button class="btn btn-secondary btn-sm" (click)="selectedStudentId.set(stu.id)">
                    Ver horario
                  </button>
                </td>
              </tr>
            } @empty {
              <tr>
                <td colspan="10">No se encontraron estudiantes con ese criterio.</td>
              </tr>
            }
          </tbody>
        </table>
      </div>
    </section>
  `,
})
export class StudentsPageComponent implements OnInit {
  private readonly api = inject(UctpApiService);
  private readonly route = inject(ActivatedRoute);

  readonly days = UCTM_DAYS;
  readonly blocks = UCTM_BLOCKS;

  jobs = signal<JobRecord[]>([]);
  report = signal<ReporteEstudiantes | null>(null);
  error = signal<string | null>(null);

  selectedJobId = signal<string>('');
  searchTerm = signal<string>('');
  selectedStudentId = signal<string>('');

  filteredStudents = computed(() => {
    const q = this.searchTerm().trim().toLowerCase();
    const list = this.report()?.estudiantes ?? [];
    if (!q) return list;
    return list.filter((s) => s.id.toLowerCase().includes(q));
  });

  selectedStudent = computed<StudentReport | null>(() => {
    const list = this.filteredStudents();
    const id = this.selectedStudentId();
    return list.find((s) => s.id === id) ?? list[0] ?? null;
  });

  ngOnInit(): void {
    const queryJob = this.route.snapshot.queryParamMap.get('jobId') || '';
    this.api.listJobs().subscribe((list) => {
      this.jobs.set(list);
      if (queryJob && list.some((j) => j.id === queryJob)) {
        this.selectedJobId.set(queryJob);
      } else {
        const preferred = list.find((j) => j.type === 'sa') ?? list[0];
        this.selectedJobId.set(preferred?.id ?? '');
      }
      if (this.selectedJobId()) {
        this.loadStudentReport();
      }
    });
  }

  onJobChange(jobId: string): void {
    this.selectedJobId.set(jobId);
    this.loadStudentReport();
  }

  searchAndLoad(): void {
    const matches = this.filteredStudents();
    if (matches.length) {
      this.selectedStudentId.set(matches[0].id);
    }
  }

  clearSearch(): void {
    this.searchTerm.set('');
    const list = this.report()?.estudiantes ?? [];
    if (list.length) {
      this.selectedStudentId.set(list[0].id);
    }
  }

  async loadStudentReport(): Promise<void> {
    this.error.set(null);
    try {
      const rep = await this.api.fetchStudentReportAsync(this.selectedJobId());
      this.report.set(rep);
      if (rep.estudiantes.length) {
        this.selectedStudentId.set(rep.estudiantes[0].id);
      }
    } catch (err: unknown) {
      this.error.set(
        err instanceof Error ? err.message : 'No se pudo cargar el reporte por estudiante'
      );
    }
  }

  dayData(stu: StudentReport, day: string): StudentDay | undefined {
    if (stu.dias?.[day]) return stu.dias[day];
    const upper = day.toUpperCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    const key = Object.keys(stu.dias || {}).find(
      (k) => k.toUpperCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '') === upper
    );
    return key ? stu.dias[key] : undefined;
  }

  entryBlock(entry: StudentBlockEntry): string {
    return entry.block_id || entry.bloque || '?';
  }

  entrySection(entry: StudentBlockEntry): string {
    return entry.section_id || entry.seccion || '?';
  }

  entryRoom(entry: StudentBlockEntry): string {
    return entry.room_id || entry.sala || '?';
  }

  findEntry(stu: StudentReport, day: string, blockId: string): StudentBlockEntry | undefined {
    return this.dayData(stu, day)?.bloques_ocupados.find((e) => this.entryBlock(e) === blockId);
  }

  formatDaySummary(stu: StudentReport, day: string): string {
    const entries = this.dayData(stu, day)?.bloques_ocupados ?? [];
    if (!entries.length) return '—';
    return entries.map((e) => this.entryBlock(e)).join('/');
  }

  downloadReport(rep: ReporteEstudiantes): void {
    this.api.triggerJsonDownload(`students_${this.selectedJobId()}.json`, rep);
  }
}
