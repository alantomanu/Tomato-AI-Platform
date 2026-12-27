/**
 * File Storage interfaces
 */

export interface FileStorageService {
  upload(file: FileUpload): Promise<UploadResult>;
  download(fileId: string): Promise<FileDownload>;
  delete(fileId: string): Promise<void>;
  getSignedUrl(fileId: string, expiresIn?: number): Promise<string>;
  getMetadata(fileId: string): Promise<FileMetadata>;
}

export interface FileUpload {
  fileName: string;
  contentType: string;
  content: Buffer | ReadableStream;
  metadata?: Record<string, string>;
}

export interface UploadResult {
  fileId: string;
  url: string;
  size: number;
  uploadedAt: Date;
}

export interface FileDownload {
  fileName: string;
  contentType: string;
  content: Buffer | ReadableStream;
  metadata: FileMetadata;
}

export interface FileMetadata {
  fileId: string;
  fileName: string;
  contentType: string;
  size: number;
  uploadedBy?: string;
  uploadedAt: Date;
  customMetadata?: Record<string, string>;
}
