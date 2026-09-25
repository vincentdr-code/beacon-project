export interface ICPFilters {
  keywords: string[];
  location: string;
  employeeMin: number;
  employeeMax: number;
  companyType?: "subcontractor" | "general_contractor" | "any";
  industry?: string;
  titleKeywords?: string[];
}

export interface JobPosting {
  id: string;
  title: string;
  company: string;
  location: string;
  url: string;
}

export interface Contact {
  name: string;
  title: string;
  email?: string;
  phone?: string;
}

export interface ProspectResult {
  company: string;
  jobPosting: JobPosting;
  contacts: Contact[];
}

export interface ProspectResponse {
  results: ProspectResult[];
  error?: string | null;
  /** What Claude parsed from the query; used to give NPS responses market context. */
  filters?: { industry?: string; location?: string };
}
