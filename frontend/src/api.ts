import type { Meeting, Settings, Summary, Transcript } from "./types";

async function request<T>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* not JSON */
    }
    throw new Error(detail);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const api = {
  settings: () => request<Settings>("GET", "/api/settings"),
  list: () => request<Meeting[]>("GET", "/api/meetings"),
  get: (id: string) => request<Meeting>("GET", `/api/meetings/${id}`),
  rename: (id: string, title: string) => request<Meeting>("PATCH", `/api/meetings/${id}`, { title }),
  remove: (id: string) => request<void>("DELETE", `/api/meetings/${id}`),
  retry: (id: string) => request<Meeting>("POST", `/api/meetings/${id}/retry`),
  summarize: (id: string) => request<Meeting>("POST", `/api/meetings/${id}/summarize`),
  transcript: (id: string) => request<Transcript>("GET", `/api/meetings/${id}/transcript`),
  summary: (id: string) => request<Summary>("GET", `/api/meetings/${id}/summary`),
  mediaUrl: (id: string) => `/api/meetings/${id}/media`,
  fileUrl: (id: string, name: string) => `/api/meetings/${id}/files/${name}`,
};

/** Streams the raw file as the request body (ADR-006) with progress callbacks. */
export function uploadMeeting(file: File, onProgress: (fraction: number) => void): Promise<Meeting> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/meetings?filename=${encodeURIComponent(file.name)}`);
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve(JSON.parse(xhr.responseText));
      else {
        let detail = `Upload failed (${xhr.status})`;
        try {
          detail = JSON.parse(xhr.responseText).detail ?? detail;
        } catch {
          /* ignore */
        }
        reject(new Error(detail));
      }
    };
    xhr.onerror = () => reject(new Error("Upload failed: network error"));
    xhr.send(file);
  });
}
