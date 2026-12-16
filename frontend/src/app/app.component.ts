import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { UctpApiService } from './core/services/uctp-api.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <header class="topbar">
      <div class="topbar-inner">
        <a routerLink="/instances" class="brand">
          <span class="brand-mark">UCTP-SA</span>
          <span class="brand-sub">Panel Web</span>
        </a>

        <nav class="nav">
          <a routerLink="/instances" routerLinkActive="active">Instancias</a>
          <a routerLink="/jobs" routerLinkActive="active">Historial</a>
          <a routerLink="/compare" routerLinkActive="active">Comparación</a>
          <a routerLink="/students" routerLinkActive="active">Estudiantes</a>
          <a routerLink="/experiments" routerLinkActive="active">Experimentos</a>
        </nav>

        <div class="mode-box">
          <input
            class="api-input mono"
            type="text"
            [ngModel]="apiUrlInput"
            (ngModelChange)="apiUrlInput = $event"
            (blur)="saveApiUrl()"
            (keyup.enter)="saveApiUrl()"
            title="URL base de Express API"
          />
          <span class="badge" [ngClass]="healthOk() ? 'badge-success' : 'badge-warning'">
            {{ healthMessage() }}
          </span>
        </div>
      </div>
    </header>

    <main class="container">
      <router-outlet />
    </main>
  `,
  styles: [
    `
      .topbar {
        background: #0f172a;
        color: #f8fafc;
        border-bottom: 1px solid #1e293b;
        position: sticky;
        top: 0;
        z-index: 20;
      }
      .topbar-inner {
        max-width: 1240px;
        margin: 0 auto;
        padding: 0.7rem 1.25rem;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
      }
      .brand {
        display: flex;
        align-items: baseline;
        gap: 0.5rem;
        color: #fff;
        text-decoration: none;
      }
      .brand-mark {
        font-weight: 800;
        font-size: 1.08rem;
        letter-spacing: 0.03em;
      }
      .brand-sub {
        font-size: 0.8rem;
        color: #94a3b8;
      }
      .nav {
        display: flex;
        gap: 0.35rem;
        flex-wrap: wrap;
      }
      .nav a {
        color: #cbd5e1;
        padding: 0.4rem 0.75rem;
        border-radius: 6px;
        font-size: 0.88rem;
        font-weight: 600;
        text-decoration: none;
      }
      .nav a:hover {
        background: #1e293b;
        color: #fff;
      }
      .nav a.active {
        background: #1d4ed8;
        color: #fff;
      }
      .mode-box {
        display: flex;
        align-items: center;
        gap: 0.6rem;
        flex-wrap: wrap;
      }
      .mode-toggle {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        font-size: 0.82rem;
        color: #e2e8f0;
        cursor: pointer;
      }
      .api-input {
        background: #1e293b;
        color: #f8fafc;
        border: 1px solid #334155;
        border-radius: 5px;
        padding: 0.25rem 0.5rem;
        font-size: 0.78rem;
        width: 210px;
      }
      .container {
        max-width: 1240px;
        margin: 0 auto;
        padding: 1.5rem 1.25rem 3rem;
      }
    `,
  ],
})
export class AppComponent implements OnInit {
  readonly api = inject(UctpApiService);

  apiUrlInput = this.api.apiBaseUrl();
  healthOk = signal(false);
  healthMessage = signal('Verificando conexión...');

  ngOnInit(): void {
    this.refreshHealth();
  }

  saveApiUrl(): void {
    this.api.setApiBaseUrl(this.apiUrlInput);
    this.refreshHealth();
  }

  refreshHealth(): void {
    this.api.checkHealth().subscribe((res) => {
      this.healthOk.set(res.ok);
      this.healthMessage.set(res.message);
    });
  }
}
