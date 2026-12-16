import { Routes } from '@angular/router';
import { ComparePageComponent } from './features/compare/compare-page.component';
import { InstanceDetailPageComponent } from './features/instances/instance-detail-page.component';
import { InstancesPageComponent } from './features/instances/instances-page.component';
import { JobDetailPageComponent } from './features/jobs/job-detail-page.component';
import { JobsListPageComponent } from './features/jobs/jobs-list-page.component';
import { StudentsPageComponent } from './features/students/students-page.component';
import { ExperimentsPageComponent } from './features/experiments/experiments-page.component';

export const routes: Routes = [
  { path: '', redirectTo: 'instances', pathMatch: 'full' },
  { path: 'instances', component: InstancesPageComponent },
  { path: 'instances/:id', component: InstanceDetailPageComponent },
  { path: 'jobs', component: JobsListPageComponent },
  { path: 'jobs/:id', component: JobDetailPageComponent },
  { path: 'compare', component: ComparePageComponent },
  { path: 'students', component: StudentsPageComponent },
  { path: 'experiments', component: ExperimentsPageComponent },
  { path: '**', redirectTo: 'instances' },
];
