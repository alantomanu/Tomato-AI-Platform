export interface RuntimeBootstrapConfig {
  backendApiBaseUrl: string;
  featureToggles: Record<string, boolean>;
  metadata: {
    applicationName: string;
    generatedAt: string;
  };
}
