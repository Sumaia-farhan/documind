import { API_BASE_URL } from "@/config/env";
import { ApiError, apiFetch, getAccessToken } from "@/lib/api-client";

/** Multipart upload with progress (fetch cannot report upload progress, XHR can). */
export function uploadWithProgress<T>(path: string, form: FormData, onProgress: (pct: number) => void): Promise<T> {
  const send = () =>
    new Promise<{ status: number; body: unknown }>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE_URL}${path}`);
      xhr.withCredentials = true;
      const token = getAccessToken();
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.setRequestHeader("Idempotency-Key", crypto.randomUUID());
      xhr.setRequestHeader("X-Requested-With", "documind");
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
      xhr.onload = () => {
        let body: unknown = null;
        try {
          body = JSON.parse(xhr.responseText);
        } catch {
          /* empty or non-JSON body */
        }
        resolve({ status: xhr.status, body });
      };
      xhr.onerror = () => reject(new ApiError(0, "NETWORK", "Upload failed. Check your connection."));
      xhr.send(form);
    });

  return send().then(async ({ status, body }) => {
    if (status === 401) {
      // Refresh the access token once through the normal client, then retry.
      await apiFetch("/users/me").catch(() => null);
      ({ status, body } = await send());
    }
    const b = body as { error?: { code: string; message: string } } | null;
    if (status < 200 || status >= 300) throw new ApiError(status, b?.error?.code ?? "UNKNOWN", b?.error?.message ?? "Upload failed");
    return body as T;
  });
}
