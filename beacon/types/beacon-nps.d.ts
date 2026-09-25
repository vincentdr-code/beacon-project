// Global API exposed by the NPS widget loader (nps/app/static/widget.js).
interface BeaconNPSApi {
  show(options?: {
    intent?: string;
    meta?: Record<string, unknown>;
    userId?: string;
    force?: boolean;
  }): void;
  hide(): void;
}

interface Window {
  BeaconNPS?: BeaconNPSApi;
}
