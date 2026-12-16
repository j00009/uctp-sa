export type JobState =
  | 'queued'
  | 'running'
  | 'finished'
  | 'cancelled'
  | 'failed'
  | 'time_limit';

export type JobType = 'baseline' | 'sa' | 'verify' | 'compare';

export type InstanceProfile = 'low' | 'medium' | 'high' | 'custom';

export interface TimeBlock {
  id: string;
  start: string;
  end: string;
}

export interface Grid {
  days: string[];
  time_blocks: TimeBlock[];
}

export interface Instancia {
  schema_version: '1.0';
  generated_by: string;
  created_at: string;
  metadata: {
    instance_id: string;
    seed: number;
    generator_version: string;
    availability_fallback_used: boolean;
  };
  grid: Grid;
  students: { id: string }[];
  teachers: { id: string }[];
  rooms: { id: string; capacity: number }[];
  sections: { id: string; teacher_id: string; capacity: number; enrolled_count?: number | null }[];
  sessions: { id: string; section_id: string; session_number: number }[];
  enrollments: { student_id: string; section_id: string }[];
  teacher_availability: { teacher_id: string; day: string; block_id: string }[];
}

export interface EstadoProgreso {
  schema_version: '1.0';
  generated_by: string;
  created_at: string;
  state: 'queued' | 'running' | 'finished' | 'cancelled' | 'failed';
  iteration: number;
  total_iteraciones: number;
  costo_actual: number;
  mejor_costo: number;
  temperatura: number;
  segundos_transcurridos: number;
  updated_at: string;
}

export interface ReportWindows {
  total: number;
  daily_average_per_student: number;
  students_with_one_block_on_at_least_one_day: number;
}

export interface ReportDailyLoad {
  tope_diario: number;
  E: number;
  U: number;
  maximum_classes_per_student_day: number;
  maximum_classes_global: number;
  maximum_classes_by_student: Record<string, number>;
  histogram_student_day: Record<string, number>;
}

export interface ReporteVerificador {
  schema_version: '1.0';
  generated_by: string;
  created_at: string;
  report_version: '1.0';
  feasible: boolean;
  hard_conflicts: number;
  conflicts: Record<string, number>;
  windows: ReportWindows;
  daily_load?: ReportDailyLoad;
  issues: string[];
}

export interface StudentBlockEntry {
  block_id?: string;
  bloque?: string;
  section_id?: string;
  seccion?: string;
  room_id?: string;
  sala?: string;
  [key: string]: string | undefined;
}

export interface StudentDay {
  bloques_ocupados: StudentBlockEntry[];
  n_clases: number;
  ventanas: number;
}

export interface StudentReport {
  id: string;
  ventanas_total: number;
  dias_con_una_clase: number;
  exceso_sobre_tope: number;
  max_clases_dia: number;
  dias: Record<string, StudentDay>;
}

export interface ReporteEstudiantes {
  schema_version: '1.0';
  generated_by: string;
  created_at: string;
  estudiantes: StudentReport[];
}

export interface ComparisonSummarySide {
  hard_conflicts: number;
  windows_total: number;
  daily_average_per_student: number;
  U: number;
  E: number;
  maximum_classes_per_day: number;
}

export interface DistributionStats {
  mejoran: number;
  empeoran: number;
  iguales: number;
  delta_promedio: number;
  mediana: number;
  histograma: Record<string, number>;
}

export interface WorstStudentRow {
  id: string;
  ventanas_antes: number;
  ventanas_despues: number;
  costo_antes: number;
  costo_despues: number;
  delta_costo: number;
}

export interface Comparacion {
  schema_version: '1.0';
  generated_by: string;
  created_at: string;
  comparison_version: '1.0';
  baseline: ComparisonSummarySide;
  optimized: ComparisonSummarySide;
  comparison: {
    V: number;
    V_optimized: number;
    U: number;
    U_optimized: number;
    E: number;
    E_optimized: number;
    promedio_diario: number;
    reduccion_absoluta: number;
    porcentaje_reduccion: number;
    absolute_reduction: number;
    percentage_reduction: number;
    goal_at_least_10_percent: boolean;
    veredicto_10_por_ciento: boolean;
    all_solutions_feasible: boolean;
    students: number;
    students_improved: number;
    students_worsened: number;
    students_equal: number;
    estudiantes: {
      ventanas: DistributionStats;
      costo_individual: DistributionStats;
      '10_mas_perjudicados': WorstStudentRow[];
      mejoran: number;
      empeoran: number;
      iguales: number;
    };
    parametros: {
      w: number;
      p: number;
      tope_diario: number;
    };
    improvement_with_daily_overload: boolean;
    warning: string | null;
  };
}

export interface InstanceRecord {
  id: string;
  profile: InstanceProfile;
  seed: number;
  grid: string;
  created_at: string;
  sections_count: number;
  students_count: number;
  teachers_count: number;
  rooms_count: number;
  sessions_count: number;
  instance_sha256?: string;
  raw?: Instancia;
}

export interface ArtifactInfo {
  name: string;
  size_bytes?: number;
  content_type?: string;
}

export interface JobRecord {
  id: string;
  type: JobType;
  state: JobState;
  instance_id: string;
  initial_solution_id?: string;
  profile?: InstanceProfile;
  seed: number;
  params: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  finished_at?: string;
  exit_code?: number | null;
  error_message?: string | null;
  progress?: EstadoProgreso;
  verifier_report?: ReporteVerificador;
  student_report?: ReporteEstudiantes;
  artifacts?: ArtifactInfo[];
}

export interface CreateInstancePayload {
  profile: InstanceProfile;
  seed: number;
  grid: string;
  sections?: number;
  students?: number;
  teachers?: number;
  rooms?: number;
}

export interface CreateBaselineJobPayload {
  instance_id: string;
  seed: number;
}

export interface CreateSaJobPayload {
  instance_id: string;
  initial_solution_id?: string;
  seed: number;
  iterations: number;
  maximum_seconds: number;
  w: number;
  p: number;
  tope_diario: number;
  audit_every: number;
}

export interface ComparePayload {
  instance_id: string;
  baseline_job_id: string;
  optimized_job_id: string;
}

export const EXIT_CODE_MEANINGS: Record<number, string> = {
  0: 'Éxito',
  1: 'Error inesperado',
  2: 'Identidad o entrada inválida',
  3: 'Solución inicial infactible',
  4: 'Límite de tiempo alcanzado (solución válida guardada)',
  5: 'Cancelada (mejor solución válida guardada)',
};
