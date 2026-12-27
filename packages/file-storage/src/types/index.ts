/**
 * File Storage types
 */

export type StorageProvider = 's3' | 'azure-blob' | 'gcs' | 'local';

export interface StorageConfig {
  provider: StorageProvider;
  bucket?: string;
  region?: string;
  credentials?: {
    accessKeyId?: string;
    secretAccessKey?: string;
  };
}

export type FileType = 'pdf' | 'image' | 'document' | 'other';

export interface FileValidation {
  maxSize?: number;
  allowedTypes?: string[];
  allowedExtensions?: string[];
}
