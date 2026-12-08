type WebGazerInstance = {
  setGazeListener(listener: (data: unknown) => void): WebGazerInstance;
  setRegression(method: string): WebGazerInstance;
  setTracker(method: string): WebGazerInstance;
  showVideoPreview(value: boolean): WebGazerInstance;
  showFaceOverlay(value: boolean): WebGazerInstance;
  showFaceFeedbackBox(value: boolean): WebGazerInstance;
  showPredictionPoints(value: boolean): WebGazerInstance;
  saveDataAcrossSessions: boolean;
  begin(): Promise<void>;
  end(): Promise<void>;
  recordScreenPosition(x: number, y: number, type: string): void;
};

declare global {
  interface Window {
    webgazer?: WebGazerInstance;
  }
}

export {};
