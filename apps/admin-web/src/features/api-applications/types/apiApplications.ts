export type ApiApplicationRow = {
  id: string;
  display_name: string;
  client_id: string;
  allowed_scopes: string[];
  status: string;
  created_at: string | null;
};

export type RegisterApplicationResult = {
  id: string;
  tenant_id: string;
  client_id: string;
  client_secret: string;
  allowed_scopes: string[];
  message: string;
};
