export interface LoadableState<TData> {
  data: TData | null;
  isLoading: boolean;
  errorMessage: string | null;
}
