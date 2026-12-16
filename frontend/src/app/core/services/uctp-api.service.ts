import { HttpClient } from '@angular/common/http';
import { Injectable, signal } from '@angular/core';
import { Observable, firstValueFrom, of } from 'rxjs';
import { catchError, map } from 'rxjs/operators';
import {
  ArtifactInfo,
  Comparacion,
  ComparePayload,
  CreateBaselineJobPayload,
  CreateInstancePayload,
  CreateSaJobPayload,
  InstanceRecord,
  JobRecord,
  ReporteEstudiantes,
  ReporteVerificador,
} from '../models/uctp.models';

@Injectable({
  providedIn: 'root',
})
export class UctpApiService {
  readonly apiBaseUrl = signal<string>(
    localStorage.getItem('uctp_api_url') || 'http://localhost:3000/api/v1'
  );

  constructor(private readonly http: HttpClient) {}

  setApiBaseUrl(url: string): void {
    const cleaned = url.trim().replace(/\/+$/, '');
    this.apiBaseUrl.set(cleaned);
    localStorage.setItem('uctp_api_url', cleaned);
  }

  checkHealth(): Observable<{ ok: boolean; message: string }> {
    return this.http.get(`${this.apiBaseUrl()}/health`).pipe(
      map(() => ({ ok: true, message: 'Conectado a Express API' })),
      catchError((err) =>
        of({
          ok: false,
          message: `Sin conexión con Express (${err?.status || 'network error'})`,
        })
      )
    );
  }

  listInstances(): Observable<InstanceRecord[]> {
    return this.http.get<InstanceRecord[]>(`${this.apiBaseUrl()}/instances`);
  }

  getInstance(id: string): Observable<InstanceRecord> {
    return this.http.get<InstanceRecord>(`${this.apiBaseUrl()}/instances/${id}`);
  }

  createInstance(payload: CreateInstancePayload): Observable<InstanceRecord> {
    return this.http.post<InstanceRecord>(`${this.apiBaseUrl()}/instances`, payload);
  }

  listJobs(): Observable<JobRecord[]> {
    return this.http.get<JobRecord[]>(`${this.apiBaseUrl()}/jobs`);
  }

  getJob(jobId: string): Observable<JobRecord> {
    return this.http.get<JobRecord>(`${this.apiBaseUrl()}/jobs/${jobId}`);
  }

  createBaselineJob(payload: CreateBaselineJobPayload): Observable<JobRecord> {
    return this.http.post<JobRecord>(`${this.apiBaseUrl()}/jobs/baseline`, payload);
  }

  createSaJob(payload: CreateSaJobPayload): Observable<JobRecord> {
    return this.http.post<JobRecord>(`${this.apiBaseUrl()}/jobs/sa`, payload);
  }

  cancelJob(jobId: string): Observable<JobRecord> {
    return this.http.delete<JobRecord>(`${this.apiBaseUrl()}/jobs/${jobId}`);
  }

  verifyJob(jobId: string): Observable<ReporteVerificador> {
    return this.http.post<ReporteVerificador>(`${this.apiBaseUrl()}/jobs/${jobId}/verify`, {});
  }

  compareJobs(payload: ComparePayload): Observable<Comparacion> {
    return this.http.post<Comparacion>(`${this.apiBaseUrl()}/compare`, payload);
  }

  async fetchStudentReportAsync(jobId: string): Promise<ReporteEstudiantes> {
    const artifacts = await firstValueFrom(
      this.http.get<ArtifactInfo[]>(`${this.apiBaseUrl()}/jobs/${jobId}/artifacts`)
    );
    const target =
      artifacts.find((a) => a.name.endsWith('_students.json'))?.name ??
      'sa_report_students.json';
    return firstValueFrom(
      this.http.get<ReporteEstudiantes>(
        `${this.apiBaseUrl()}/jobs/${jobId}/artifacts/${encodeURIComponent(target)}`
      )
    );
  }

  listArtifacts(jobId: string): Observable<ArtifactInfo[]> {
    return this.http.get<ArtifactInfo[]>(`${this.apiBaseUrl()}/jobs/${jobId}/artifacts`);
  }

  async downloadArtifact(jobId: string, name: string): Promise<void> {
    const blob = await firstValueFrom(
      this.http.get(`${this.apiBaseUrl()}/jobs/${jobId}/artifacts/${encodeURIComponent(name)}`, {
        responseType: 'blob',
      })
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click();
    URL.revokeObjectURL(url);
  }

  triggerJsonDownload(filename: string, data: unknown): void {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }
}
