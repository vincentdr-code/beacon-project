// Global API exposed by the NPS widget loader (nps/app/static/widget.js).
interface BeaconNPSApi {
  show(options?: {
    intent?: string;
    meta?: Record<string, unknown>;
    userId?: string;
    force?: boolean;
  }): void;
  hide(): void;
  /** Remember what the user just experienced; later show() calls use it by default. */
  setContext(context: { intent?: string; meta?: Record<string, unknown> }): void;
}

interface Window {
  BeaconNPS?: BeaconNPSApi;
}
