import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { InstanceProfile, InstanceRecord } from '../../core/models/uctp.models';
import { UctpApiService } from '../../core/services/uctp-api.service';

@Component({
  selector: 'app-instances-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="page-header">
      <div>
        <h1>Instancias sintéticas</h1>
        <p>Genera instancias reproducibles por perfil y semilla, o selecciona una existente para ejecutar Línea Base y SA.</p>
      </div>
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }

    <section class="card">
      <h2>Crear nueva instancia</h2>
      <form (ngSubmit)="onCreate()" class="form-grid">
        <div class="field">
          <label for="profile">Perfil</label>
          <select id="profile" [(ngModel)]="profile" name="profile">
            <option value="low">low (bajo)</option>
            <option value="medium">medium (medio)</option>
            <option value="high">high (alto)</option>
            <option value="custom">custom (personalizado)</option>
          </select>
        </div>

        <div class="field">
          <label for="seed">Semilla</label>
          <input id="seed" type="number" [(ngModel)]="seed" name="seed" required />
        </div>

        <div class="field">
          <label for="grid">Malla horaria (grid)</label>
          <input id="grid" type="text" [(ngModel)]="grid" name="grid" required />
        </div>

        @if (profile === 'custom') {
          <div class="field">
            <label for="sections">Secciones</label>
            <input id="sections" type="number" min="1" [(ngModel)]="sections" name="sections" />
          </div>
          <div class="field">
            <label for="students">Estudiantes</label>
            <input id="students" type="number" min="1" [(ngModel)]="students" name="students" />
          </div>
          <div class="field">
            <label for="teachers">Docentes</label>
            <input id="teachers" type="number" min="1" [(ngModel)]="teachers" name="teachers" />
          </div>
          <div class="field">
            <label for="rooms">Salas</label>
            <input id="rooms" type="number" min="1" [(ngModel)]="rooms" name="rooms" />
          </div>
        }

        <div class="field" style="justify-content: flex-end;">
          <button class="btn btn-primary" type="submit" [disabled]="creating()">
            {{ creating() ? 'Generando...' : 'Generar instancia' }}
          </button>
        </div>
      </form>
    </section>

    <section class="card">
      <h2>Instancias disponibles ({{ instances().length }})</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Perfil</th>
              <th>Semilla</th>
              <th>Secciones</th>
              <th>Estudiantes</th>
              <th>Docentes</th>
              <th>Salas</th>
              <th>Creada</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            @for (inst of instances(); track inst.id) {
              <tr>
                <td class="mono">{{ inst.id }}</td>
                <td><span class="badge badge-info">{{ inst.profile }}</span></td>
                <td class="mono">{{ inst.seed }}</td>
                <td>{{ inst.sections_count }}</td>
                <td>{{ inst.students_count }}</td>
                <td>{{ inst.teachers_count }}</td>
                <td>{{ inst.rooms_count }}</td>
                <td>{{ inst.created_at | date:'short' }}</td>
                <td>
                  <a [routerLink]="['/instances', inst.id]" class="btn btn-secondary btn-sm">
                    Abrir y ejecutar
                  </a>
                </td>
              </tr>
            } @empty {
              <tr>
                <td colspan="9">No hay instancias registradas todavía.</td>
              </tr>
            }
          </tbody>
        </table>
      </div>
    </section>
  `,
})
export class InstancesPageComponent implements OnInit {
  private readonly api = inject(UctpApiService);
  private readonly router = inject(Router);

  instances = signal<InstanceRecord[]>([]);
  creating = signal(false);
  error = signal<string | null>(null);

  profile: InstanceProfile = 'low';
  seed = 2027;
  grid = 'config/grids/uctm-reference.json';
  sections = 12;
  students = 60;
  teachers = 8;
  rooms = 6;

  ngOnInit(): void {
    this.loadInstances();
  }

  loadInstances(): void {
    this.api.listInstances().subscribe({
      next: (list) => this.instances.set(list),
      error: (err) => this.error.set(err?.message || 'Error al cargar instancias'),
    });
  }

  onCreate(): void {
    this.error.set(null);
    this.creating.set(true);
    this.api
      .createInstance({
        profile: this.profile,
        seed: Number(this.seed),
        grid: this.grid,
        ...(this.profile === 'custom'
          ? {
              sections: Number(this.sections),
              students: Number(this.students),
              teachers: Number(this.teachers),
              rooms: Number(this.rooms),
            }
          : {}),
      })
      .subscribe({
        next: (created) => {
          this.creating.set(false);
          this.router.navigate(['/instances', created.id]);
        },
        error: (err) => {
          this.creating.set(false);
          this.error.set(err?.error?.message || err?.message || 'No se pudo generar la instancia');
        },
      });
  }
}
